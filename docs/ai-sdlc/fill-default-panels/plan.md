# Plan: default panels show data on a clean install

**Traces to:** AC-OBS-01, #762 question 3 (decided 2026-12-27: fix them now)

On a clean install about 70 default panels were empty. They asked for
metrics that nothing in the stack produces.

## Changes

1. Service dashboards read the HTTP metrics apps really send
   (`app_metrics_http_server_duration_milliseconds`), and logs from Loki.
2. Loki, Tempo, Alloy, Alertmanager and collector panels use the names those
   versions export. A panel with no equivalent shows the nearest real signal,
   under a title that says so.

## Panels that changed meaning

| Dashboard | Was | Now |
|---|---|---|
| Alloy, Ingestion Health | Dropped spans, metrics, data | Refused by the collector |
| Loki | Compactor Backlog, Index Size | Pending Deletes, Chunks in Memory |
| Storage Capacity | Loki Storage Size | Loki Data Received |
| Tempo | Ingester Blocks | Ingester Flush Queue |
| Saturation | CPU Throttling, Work Queue Depth, Connection Pool Usage | Host Load per CPU, Export Queue Depth, Requests in Progress |
| Infrastructure, Stack Health, Collector | HTTP requests and duration | Items per second by signal, processing time |
| Service Debug | Log Volume by Instance | Log Volume by Service |

## Verification Strategy

| Criterion | Evidence | How |
|---|---|---|
| Default panels show data | `clean-install-check.py` on a fresh install from this branch | the `Live Acceptance` check of #838 |
| Not covered | Whether each new query is the best signal for its panel | review |
