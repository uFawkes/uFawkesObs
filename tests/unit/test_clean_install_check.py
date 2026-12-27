"""Unit tests for scripts/clean-install-check.py (no stack needed)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "clean_install_check", ROOT / "scripts" / "clean-install-check.py"
)
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)

DS = {"prom": {"uid": "prom", "type": "prometheus"}}


def test_variables_are_replaced_and_query_ones_match_anything() -> None:
    dashboard = {
        "templating": {
            "list": [
                {"name": "ds", "type": "datasource", "query": "prometheus"},
                {"name": "job", "type": "query", "current": {"value": "$__all"}},
                {
                    "name": "svc",
                    "type": "query",
                    "allValue": ".*",
                    "current": {"value": "$__all"},
                },
                {"name": "team", "type": "custom", "current": {"value": "core"}},
            ]
        }
    }
    values = check.template_values(dashboard, DS)
    assert values == {"ds": "prom", "job": ".+", "svc": ".*", "team": "core"}
    expr = 'rate(x{job=~"$job",t="${team}"}[$__rate_interval])'
    assert check.substitute(expr, values) == 'rate(x{job=~".+",t="core"}[5m])'


def test_panels_inside_rows_are_found_and_queryless_ones_skipped() -> None:
    query = {"targets": [{"expr": "up"}]}
    dashboard = {
        "panels": [
            {"type": "row", "panels": [{"type": "stat", "title": "in row", **query}]},
            {"type": "text", "title": "words"},
            {"type": "alertlist", "title": "alerts", **query},
            {"type": "timeseries", "title": "top", **query},
        ]
    }
    assert [p["title"] for p in check.query_panels(dashboard)] == ["in row", "top"]


def test_result_with_no_values_is_empty_and_errors_are_reported() -> None:
    def frame(values: list) -> dict:
        return {"results": {"A": {"frames": [{"data": {"values": values}}]}}}

    assert check.read_result(frame([[1], [2]])) == (1, "")
    assert check.read_result(frame([[1, 2], [None, None]])) == (0, "")
    assert check.read_result(frame([])) == (0, "")
    assert check.read_result({"results": {"A": {"error": "bad query"}}}) == (
        0,
        "bad query",
    )


def test_only_listed_panels_may_be_empty() -> None:
    title, panel = next(iter(check.MAY_BE_EMPTY))
    assert check.may_be_empty(title, panel)
    assert check.may_be_empty(next(iter(check.OPTIONAL_DASHBOARDS)), "anything")
    assert not check.may_be_empty(title, "another panel")


def test_a_restarting_or_unhealthy_container_fails() -> None:
    good = {"Service": "a", "State": "running", "Health": "healthy"}
    assert check.bad_containers([good, {**good, "Health": ""}]) == []
    assert check.bad_containers([{**good, "Health": "unhealthy"}]) == [
        "a: running, unhealthy"
    ]
    assert check.bad_containers([{**good, "State": "restarting"}]) == [
        "a: restarting, healthy"
    ]


def test_only_firing_alerts_count() -> None:
    alerts = [
        {"state": "pending", "labels": {"alertname": "P"}},
        {"state": "firing", "labels": {"alertname": "F"}},
    ]
    assert check.firing(alerts) == ["F"]


def test_optional_and_excused_names_exist_in_the_repo() -> None:
    """A renamed dashboard or panel must not leave a stale excuse behind."""
    import json

    found = {}
    for path in [
        *(ROOT / "dashboards").rglob("*.json"),
        *(ROOT / "config").rglob("*.json"),
    ]:
        data = json.loads(path.read_text())
        found[data.get("title")] = {p.get("title") for p in check.query_panels(data)}
    assert set(check.OPTIONAL_DASHBOARDS) <= set(found)
    for title, panel in check.MAY_BE_EMPTY:
        assert panel in found[title]
