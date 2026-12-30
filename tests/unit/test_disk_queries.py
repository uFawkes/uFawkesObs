"""Every query for the host's disk has to work on Docker Desktop, which has no "/"."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES = [
    "config/prometheus/rules/ufawkesobs-self-monitoring.yml",
    "config/grafana/dashboards/node-exporter.json",
    "dashboards/platform/ufawkesobs-health.json",
]


def test_disk_queries_read_the_mac_disk_too():
    for source in SOURCES:
        text = (ROOT / source).read_text().replace('\\"', '"')
        mounts = re.findall(r'node_filesystem_\w+\{[^}]*mountpoint(=~?"[^"]*")', text)
        assert mounts, f"{source}: no disk query found"
        assert set(mounts) == {'=~"/|/host_mnt/Users"'}, f"{source}: {set(mounts)}"
