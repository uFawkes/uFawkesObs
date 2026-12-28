#!/usr/bin/env python3
"""Check a freshly installed stack the way a newcomer would see it (AC-OBS-01).

Run it after the README's Quick Start, on Linux or macOS:

    python3 scripts/clean-install-check.py                 # 30-minute soak
    python3 scripts/clean-install-check.py --soak-minutes 0  # look now

It fails if a container is not running and healthy, if a default dashboard
panel shows no data, or if an alert is firing once the soak ends. The disk
alert is right, not a failure, when this machine's disk is that full. It only
reads. Standard library only, so it needs nothing installed.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Dashboards for parts a default install does not start.
OPTIONAL_DASHBOARDS = {
    "DORA Overview": "needs the dora profile",
    "Host Metrics (OTLP agents)": "needs the agent in deploy/mac-agent/",
    "IoT Devices & MQTT": "needs an MQTT broker",
    "Woodpecker CI": "needs uFawkesPipe's Woodpecker server",
}

# Panels that a healthy new install may leave empty, and why.
MAY_BE_EMPTY = {
    ("Platform - Alertmanager Overview", "Notification Latency"): "no alert sent yet",
    ("Platform - Alertmanager Overview", "Nflog Query Duration"): "no alert sent yet",
    ("Platform - Loki Overview", "Query Latency"): "no log query yet",
    ("Platform - Loki Overview", "Query Rate by Route"): "no log query yet",
    ("Platform - Tempo Overview", "Query Frontend Duration"): "no trace query yet",
    ("Platform - Tempo Overview", "Trace Search Duration"): "no trace search yet",
    ("Service - Capacity", "WoW Growth Rate"): "needs two weeks of data",
    ("Platform - Global Health", "Critical Alerts"): "no critical alert firing",
    ("Platform - Prometheus Overview", "Failed Scrapes"): "every target is up",
    ("Service - Error Analysis", "4xx Error Rate"): "no client errors yet",
    (
        "Service - Error Analysis",
        "Top Endpoints with Client Errors (4xx)",
    ): "no client errors yet",
}

# Fires when the disk that holds ./data is over this full (ufawkesobs-self-monitoring.yml).
DISK_ALERT = "UFawkesObsTempoStorageHigh"
DISK_LIMIT = 0.8

# The shortest range a default dashboard opens with. Some services only log when
# they start, so a shorter look back misses them after the soak.
LOOK_BACK = "1h"

# Panels that list alerts run no query of their own.
QUERYLESS_TYPES = {"row", "text", "alertlist"}


def setting(name: str, default: str) -> str:
    """A shell variable wins over .env, as it does for compose."""
    if os.environ.get(name):
        return os.environ[name]
    env_file = ROOT / ".env"
    lines = env_file.read_text().splitlines() if env_file.exists() else []
    found = [
        line.split("=", 1)[1].strip() for line in lines if line.startswith(f"{name}=")
    ]
    return found[-1] if found and found[-1] else default


def template_values(dashboard: dict, datasources: dict) -> dict:
    values = {}
    for var in dashboard.get("templating", {}).get("list", []):
        current = (var.get("current") or {}).get("value")
        current = current[0] if isinstance(current, list) and current else current
        if var["type"] == "datasource":
            uids = [
                uid for uid, ds in datasources.items() if ds["type"] == var.get("query")
            ]
            values[var["name"]] = uids[0] if uids else ""
        elif var["type"] == "query" or current in ("$__all", "All", None, "", []):
            # What "All" becomes in Grafana. Without an allValue Grafana lists the
            # values it found, so a series that lacks the label must not match.
            values[var["name"]] = var.get("allValue") or ".+"
        else:
            values[var["name"]] = str(current)
    return values


def substitute(text: str, values: dict) -> str:
    text = re.sub(r"\$\{?__(rate_)?interval\}?", "5m", text)
    text = re.sub(r"\$\{?__range\}?", LOOK_BACK, text)
    for name, value in values.items():
        text = re.sub(
            rf"\$\{{{name}(:\w+)?\}}|\${name}\b", value.replace("\\", r"\\"), text
        )
    return text


def query_panels(dashboard: dict) -> list:
    panels = []
    for panel in dashboard.get("panels") or []:
        panels += query_panels(panel)
        if panel.get("targets") and panel.get("type") not in QUERYLESS_TYPES:
            panels.append(panel)
    return panels


def read_result(response: dict) -> tuple[int, str]:
    """Points with a value, and the first error if there was one."""
    rows, error = 0, response.get("message", "")
    for result in response.get("results", {}).values():
        error = error or result.get("error", "")
        for frame in result.get("frames") or []:
            columns = frame.get("data", {}).get("values") or []
            # The first column is the time. A NaN arrives as null and draws nothing.
            rows += sum(v is not None for column in columns[1:] for v in column)
    return rows, error


def may_be_empty(dashboard: str, panel: str) -> bool:
    return dashboard in OPTIONAL_DASHBOARDS or (dashboard, panel) in MAY_BE_EMPTY


def bad_containers(containers: list) -> list:
    return [
        f"{c['Service']}: {c['State']}, {c.get('Health') or 'no healthcheck'}"
        for c in containers
        if c["State"] != "running" or c.get("Health") not in ("", None, "healthy")
    ]


def firing(alerts: list) -> list:
    return sorted(a["labels"]["alertname"] for a in alerts if a["state"] == "firing")


def disk_used(path: Path) -> float:
    usage = shutil.disk_usage(path)
    return 1 - usage.free / usage.total


def false_alerts(names: list, used: float) -> list:
    """Leaves out the disk alert when the machine's own disk really is that full."""
    if DISK_ALERT not in names or used <= DISK_LIMIT:
        return names
    print(f"  {DISK_ALERT} is right: this disk is {used:.0%} full")
    return [name for name in names if name != DISK_ALERT]


def get_json(url: str, body: dict | None = None, auth: str = "") -> dict | list:
    headers = {"Content-Type": "application/json"}
    if auth:
        headers["Authorization"] = "Basic " + base64.b64encode(auth.encode()).decode()
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as err:
        # /api/ds/query answers 400 with the query's own error in the body.
        if body is None:
            raise
        return json.loads(err.read() or b"{}") or {"message": f"HTTP {err.code}"}


def compose_containers() -> list:
    out = subprocess.run(
        ["docker", "compose", "ps", "--all", "--format", "json"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if out.startswith("["):  # Compose before v2.21 prints one array
        return json.loads(out)
    return [json.loads(line) for line in out.splitlines()]


def empty_panels(grafana: str, auth: str) -> list:
    datasources = {
        d["uid"]: d for d in get_json(f"{grafana}/api/datasources", auth=auth)
    }
    dashboards = get_json(f"{grafana}/api/search?type=dash-db&limit=500", auth=auth)
    if not dashboards:
        return ["Grafana has no dashboards"]
    problems = []
    for item in sorted(dashboards, key=lambda d: d["title"]):
        title = item["title"]
        dashboard = get_json(f"{grafana}/api/dashboards/uid/{item['uid']}", auth=auth)[
            "dashboard"
        ]
        values = template_values(dashboard, datasources)
        panels = query_panels(dashboard)
        empty = []
        for panel in panels:
            queries = []
            for target in panel["targets"]:
                if target.get("hide"):
                    continue
                source = target.get("datasource") or panel.get("datasource") or {}
                uid = source.get("uid", "") if isinstance(source, dict) else source
                uid = substitute(uid, values)
                query = {
                    k: substitute(v, values) if isinstance(v, str) else v
                    for k, v in target.items()
                }
                query["datasource"] = {
                    "uid": uid,
                    "type": datasources.get(uid, {}).get("type"),
                }
                query.update(intervalMs=15000, maxDataPoints=200)
                queries.append(query)
            body = {"queries": queries, "from": f"now-{LOOK_BACK}", "to": "now"}
            rows, error = read_result(get_json(f"{grafana}/api/ds/query", body, auth))
            if not rows and not may_be_empty(title, panel["title"]):
                empty.append(
                    f"{title} / {panel['title']}" + (f" ({error})" if error else "")
                )
        note = OPTIONAL_DASHBOARDS.get(title)
        print(
            f"  {title}: "
            + (
                f"not checked, {note}"
                if note
                else f"{len(empty)} of {len(panels)} empty"
            )
        )
        problems += empty
    return problems


def report(name: str, problems: list) -> bool:
    print(f"{'FAIL' if problems else 'PASS'} {name}")
    for problem in problems:
        print(f"    {problem}")
    return not problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--soak-minutes", type=float, default=30)
    minutes = parser.parse_args().soak_minutes
    grafana = f"http://localhost:{setting('GRAFANA_PORT', '3000')}"
    prometheus = f"http://localhost:{setting('PROMETHEUS_PORT', '9090')}"
    user = setting("GRAFANA_ADMIN_USER", "admin")
    auth = f"{user}:{setting('GRAFANA_ADMIN_PASSWORD', '')}"

    if minutes:
        print(f"Waiting {minutes:g} minutes for the stack to settle ...", flush=True)
        time.sleep(minutes * 60)
    results = [
        report(
            "every container is running and healthy",
            bad_containers(compose_containers()),
        ),
        report("every default panel has data", empty_panels(grafana, auth)),
        report(
            "no false alert is firing",
            false_alerts(
                firing(get_json(f"{prometheus}/api/v1/alerts")["data"]["alerts"]),
                disk_used(ROOT),
            ),
        ),
    ]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
