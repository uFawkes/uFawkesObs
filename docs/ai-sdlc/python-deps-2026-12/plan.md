# Plan: take the December Python updates in one change

Dependabot opened one pull request per pin (#811, #814, #816, #822 to #832).
Each edits a `requirements*.txt` file only. CI and the images install from the
`*.lock` files, so merging those would change nothing that runs. The
OpenTelemetry API and SDK must also move together: the API bump on its own
does not resolve.

## Changes

- Apply the pins from those pull requests to the five source files.
- Update the five lock files to match. Only the bumped packages and the ones
  that must follow them change; every other pin stays.
- The locks were behind their source files, so some installed versions move
  further than the pull request titles say. In the DORA ingestion image
  FastAPI goes 0.141.1 to 0.168.3 and Uvicorn 0.53.0 to 0.58.0. In the
  telemetry generator OpenTelemetry goes 1.45.0 to 1.46.2.

## Verification Strategy

- Each new lock installs into a clean environment and `uv pip check` passes.
- `pytest tests/unit` passes.
- The ingestion service starts on the new lock, accepts a valid deployment
  event and reports it on `/metrics`.
- Integration, acceptance, security and image scan jobs pass in CI.

## Fix after merge: the generator did not start

OpenTelemetry 1.46 removed `LoggingHandler` from `opentelemetry.sdk._logs`, so
the telemetry generator failed on import and the post-merge acceptance run went
red. The handler now lives in `opentelemetry-instrumentation-logging`; the app
imports it from there and that package is pinned beside the other
instrumentation.

Verification: the app starts on the lock under Python 3.11 and answers, and
"Acceptance Full (Post-Merge)", which pull requests do not run, is started on
the fix branch by hand.

## FastAPI 0.168.4 in DORA ingestion (#832)

The pin moves in the source file and in the lock, so the image gets it. The
lock also gains `opentelemetry-api`, which FastAPI needs and the December
relock left out, so pip was choosing its version at build time.

Verification: the lock installs with `--no-deps` and `uv pip check` passes, the
service starts and takes an event, and `pytest tests/unit` passes.
