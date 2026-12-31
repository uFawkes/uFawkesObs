"""Regression tests for the Acceptance Full health guard workflow."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml


def _load_workflow(path: Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)
    if True in workflow:
        workflow["on"] = workflow.pop(True)
    return workflow


def test_acceptance_full_health_guard_triggers_on_acceptance_full_and_schedule(
    project_root: Path,
) -> None:
    workflow_path = (
        project_root / ".github" / "workflows" / "acceptance-full-health-guard.yml"
    )
    workflow = _load_workflow(workflow_path)

    run = workflow["on"]["workflow_run"]
    assert "Acceptance Full (Post-Merge)" in run["workflows"]
    assert "completed" in run["types"]
    assert "main" in run["branches"]
    assert workflow["on"]["schedule"], "health guard must run on a schedule, too"


def test_acceptance_full_health_guard_can_open_issue_alerts(
    project_root: Path,
) -> None:
    workflow_path = (
        project_root / ".github" / "workflows" / "acceptance-full-health-guard.yml"
    )
    workflow = _load_workflow(workflow_path)

    assert workflow["permissions"]["issues"] == "write"
    # The script step, found by what it runs rather than its position: the job also
    # carries job-start and job-finish stamp steps.
    step = next(
        st
        for st in workflow["jobs"]["acceptance-full-health"]["steps"]
        if "script" in (st.get("with") or {})
    )
    script = step["with"]["script"]
    assert "Acceptance Full (Post-Merge) health guard" in script
    assert "consecutiveFailureThreshold = 2" in script
    assert "alertAfterHours = 24" in script
    assert "github.rest.issues.create" in script
    assert "github.rest.issues.createComment" in script


# Runs the workflow's own github-script against a fake GitHub, with two failed
# runs on main so that it alerts. Prints every write it made to the issue.
_HARNESS = """
const { script, tracking } = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const calls = [];
const record = (name) => async (args) => {
  calls.push({ name, args });
  return { data: { number: 1 } };
};
const run = (n) => ({
  id: n, run_number: n, event: 'push', head_branch: 'main', conclusion: 'failure',
  created_at: '2026-01-01T00:00:00Z', html_url: 'https://example.test/' + n,
});
const github = {
  request: async () => ({ data: { workflow_runs: [run(2), run(1)] } }),
  rest: {
    search: { issuesAndPullRequests: async () => ({ data: { items: tracking } }) },
    issues: {
      create: record('create'), update: record('update'),
      createComment: record('createComment'), addLabels: record('addLabels'),
    },
  },
};
const core = { notice() {}, setFailed() {} };
const context = { repo: { owner: 'o', repo: 'r' } };
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
new AsyncFunction('github', 'context', 'core', script)(github, context, core)
  .then(() => process.stdout.write(JSON.stringify(calls)))
  .catch((error) => { console.error(error); process.exit(1); });
"""


def _alert(project_root: Path, tracking_labels: list[str] | None) -> list[dict]:
    """Raise one alert. `tracking_labels` is None when no tracking issue exists."""
    workflow = _load_workflow(
        project_root / ".github" / "workflows" / "acceptance-full-health-guard.yml"
    )
    script = next(
        st["with"]["script"]
        for st in workflow["jobs"]["acceptance-full-health"]["steps"]
        if "script" in (st.get("with") or {})
    )
    tracking = []
    if tracking_labels is not None:
        tracking = [
            {
                "number": 295,
                "title": "Acceptance Full (Post-Merge) health guard",
                "state": "closed",
                "body": "",
                "labels": [{"name": name} for name in tracking_labels],
            }
        ]
    node = shutil.which("node")
    assert node, "node is needed to run the workflow script"
    done = subprocess.run(
        [node, "-e", _HARNESS],
        input=json.dumps({"script": script, "tracking": tracking}),
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_new_health_guard_issue_has_a_routing_label(project_root: Path) -> None:
    created = next(c for c in _alert(project_root, None) if c["name"] == "create")
    assert created["args"]["labels"] == [
        "bug",
        "github_actions",
        "goal",
        "claude-code",
    ]


def test_reopened_health_guard_issue_gets_a_routing_label(project_root: Path) -> None:
    calls = _alert(project_root, ["bug", "github_actions"])
    added = next(c for c in calls if c["name"] == "addLabels")
    assert added["args"]["issue_number"] == 295
    assert added["args"]["labels"] == ["goal", "claude-code"]


@pytest.mark.parametrize(
    "routing", ["goal", "model:mimo-v2.6-flash", "model:nemotron-3-ultra"]
)
def test_an_already_routed_health_guard_issue_keeps_its_route(
    project_root: Path, routing: str
) -> None:
    # A second routing label would fail AC-SUITE-02 just as none does.
    calls = _alert(project_root, ["bug", routing])
    assert [c for c in calls if c["name"] == "addLabels"] == []
