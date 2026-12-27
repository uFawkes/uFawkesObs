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
| Panel, container and alert rules are right | `tests/unit/test_clean_install_check.py` passes | `make test-unit` |
| An excuse can't outlive its panel | The test fails if a listed dashboard or panel is gone | same file |
| Works on a clean Linux machine | The `Live Acceptance` run | this PR, then nightly |
| Works on a Mac | Same script after the README steps | by hand on macOS; **not done yet** |
| AC-OBS-01 | A green `Live Acceptance` run on the released tag | after the panel and alert gaps are closed |

## Known result

The first run fails, and it should: on `main` (4f14faa) 71 default panels are
empty and two AI alerts fire. The pull request lists them. This plan adds the
check, not the fixes.

## Follow-up

Add `Live Acceptance` to `live-checks.yml` in uFawkes.dev once it is on `main`.
