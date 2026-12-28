"""A default install sends no AI metrics, so the AI absent alerts must not fire on it."""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "config/prometheus/rules/ai-rules.yml"


@pytest.mark.parametrize(
    ("alert", "metric"),
    [
        (
            "AILLMLatencyHighAbsent",
            "app_metrics_gen_ai_client_operation_duration_seconds_count",
        ),
        ("AITokenBudgetHighAbsent", "app_metrics_gen_ai_client_token_usage_sum"),
    ],
)
def test_ai_absent_alert_needs_recent_ai_metrics(alert: str, metric: str) -> None:
    rules = [r for g in yaml.safe_load(RULES.read_text())["groups"] for r in g["rules"]]
    expr = next(r["expr"] for r in rules if r.get("alert") == alert)
    assert expr.startswith("absent(")
    assert f"and on() (count(last_over_time({metric}[1d])) > 0)" in expr


def test_alloy_keeps_the_docker_stream_name() -> None:
    river = (ROOT / "config/alloy/config.river").read_text()
    assert "__meta_docker_container_log_stream" in river
    assert "relabel_rules = loki.relabel.docker_stream.rules" in river
