# Plan: prove a clean install

**Traces to:** AC-OBS-01, the 1.2.0 release (#762)

AC-OBS-01 asks for a clean install where every service is healthy, every
default dashboard panel shows data and no alert has fired after 30 minutes.
Until now that was checked by hand.

## Changes

1. `scripts/clean-install-check.py`: after an install, checks the containers,
   runs every panel's query through Grafana, and lists firing alerts. Standard
   library only, so the same command works on a Mac.
2. `.github/workflows/live-acceptance.yml`: does the README's Quick Start on a
   clean Linux runner, waits 30 minutes, runs the script. Nightly, on release,
   by hand, and on a pull request that changes either file.

Two short lists in the script name what may be empty, each with its reason:
dashboards for parts a default install doesn't start, and panels that only show
something when something is wrong. Everything else that is empty fails.

## Verification Strategy

| Criterion | Evidence | How |
|---|---|---|
| The disk alert is excused only on a disk that is really over 80% full | `test_disk_alert_is_a_problem_only_when_the_disk_has_room` | `make test-unit` |
| Panel, container and alert rules are right | `tests/unit/test_clean_install_check.py` passes | `make test-unit` |
| An excuse can't outlive its panel | The test fails if a listed dashboard or panel is gone | same file |
| Works on a clean Linux machine | The `Live Acceptance` run | this PR, then nightly |
| Works on a Mac | Same script after the README steps | by hand on macOS: v1.2.0 failed on 2026-12-28, see below; a passing run is still to do |
| The disk alert is right on Linux and on a Mac | `promtool test rules` with both hosts' mount points passes, and fails on v1.2.0's rule | `make validate-configs` |
| AC-OBS-01 | A green `Live Acceptance` run on the released tag | after the panel and alert gaps are closed |

## Known result

The first run fails, and it should: on `main` (4f14faa) 63 default panels are
empty and two AI alerts fire. #840 and #841 fix them. This plan adds the
check, not the fixes.

## The Mac run of v1.2.0 (2026-12-28)

The owner ran the README's steps on a Mac with Docker Desktop. Every container was healthy, and
two checks failed after 30 minutes:

- _Node Exporter / Disk Usage_ and _uFawkesObs Health / Tempo Host Filesystem Usage_ were empty.
- `UFawkesObsTempoStorageHigh` was firing.

One cause: all three read the disk at `/`, and Docker Desktop has none. The alert also fired when
the disk was missing, not only when it was full. They now read `/` or `/host_mnt/Users`, where
Docker Desktop shows the Mac's disk, and a missing disk no longer fires the alert.

On that Mac, node-exporter reported the disk 93.6% used, and macOS itself said 93%. The byte
counts were 256 times too large, so only the ratio can be used on a Mac. All three queries are
ratios. With the disk that full the alert is right, so the check compares it with the machine's
own disk and fails only when the alert is wrong.

Other Docker hosts for a Mac (Colima, OrbStack, Rancher Desktop) may use another path. There the
two panels stay empty.

## Follow-up

Add `Live Acceptance` to `live-checks.yml` in uFawkes.dev once it is on `main`.

## Stop `make up` on a port clash

The Mac agent (`deploy/mac-agent`) and the stack's collector both use 4317, 4318 and 8888.
With the agent running, the collector couldn't serve them while `wait-healthy.sh` still got an
answer on 8888. `make up`, `up-dora` and `up-full` now run `scripts/preflight.sh ports` before
compose. It names each held port and says how to stop the agent and start it again. It changes
no port, no compose file and nothing about the agent. The deploy workflow doesn't go through
`make`, so it doesn't run this check.

### Verification Strategy

| Criterion | Evidence | How |
|---|---|---|
| A held port stops `make up` before compose starts | `tests/unit/test_preflight_ports.py` holds a real port; `docker` is a stub | `make test-unit` |
| Re-running on a running stack still works | same file, stubbed running collector | `make test-unit` |
| The agent is named while the collector container is up | same file, stubbed `lsof` | `make test-unit` |
| With a real agent on a Mac | README steps with the agent loaded | not yet run |
| Not covered | A non-default `OTLP_BIND_ADDRESS` is not read: the check probes `127.0.0.1`, where the agent listens | - |
