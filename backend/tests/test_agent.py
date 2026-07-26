import pytest
from app.config import settings
from app.agent.parser import parse_intent
from app.agent.planner import build_plan
from app.agent.executor import execute_plan
from app.agent.synthesizer import synthesize_result
from app.models.schemas import AMLPattern, ExecutionPlan, PlanStep, QueryFilters

def test_parser_raises_value_error_if_key_missing(monkeypatch):
    """Ensure parser raises ValueError when the API key is not configured."""
    monkeypatch.setattr(settings, "openrouter_api_key", "")
    with pytest.raises(ValueError) as excinfo:
        parse_intent("Analyse this dataset for suspicious activity")
    assert "OPENROUTER_API_KEY is not configured" in str(excinfo.value)

def test_synthesizer_raises_value_error_if_key_missing(monkeypatch):
    """Ensure synthesizer raises ValueError when the API key is not configured."""
    monkeypatch.setattr(settings, "openrouter_api_key", "")
    plan = ExecutionPlan(query="q", intent="full_analysis")
    with pytest.raises(ValueError) as excinfo:
        synthesize_result("q", plan, [], {})
    assert "OPENROUTER_API_KEY is not configured" in str(excinfo.value)

def test_planner_full_analysis():
    """Ensure planner builds a full analysis plan correctly."""
    parsed = {
        "intent": "full_analysis",
        "pattern": None,
        "filters": {}
    }
    plan = build_plan("Analyse the dataset for suspicious activity", parsed)
    
    assert plan.intent == "full_analysis"
    assert plan.pattern is None
    
    steps = {s.tool: s for s in plan.steps}
    assert steps["filters"].action == "skipped"
    assert steps["eda"].action == "invoked"
    assert steps["rules"].action == "invoked"
    assert steps["isolation_forest"].action == "invoked"
    assert steps["risk_classification"].action == "invoked"

def test_planner_pattern_search():
    """Ensure planner builds a pattern search plan correctly."""
    parsed = {
        "intent": "pattern_search",
        "pattern": "structuring",
        "filters": {
            "last_n_days": 30
        }
    }
    plan = build_plan("Find structuring patterns in the last 30 days", parsed)
    
    assert plan.intent == "pattern_search"
    assert plan.pattern == AMLPattern.STRUCTURING
    assert plan.filters.last_n_days == 30
    
    steps = {s.tool: s for s in plan.steps}
    assert steps["filters"].action == "invoked"
    assert steps["eda"].action == "skipped"
    assert steps["rules"].action == "invoked"
    assert steps["rules"].params.get("patterns") == ["structuring"]
    assert steps["isolation_forest"].action == "skipped"
    assert steps["risk_classification"].action == "invoked"

def test_executor_runs_and_logs_audit(monkeypatch):
    """Ensure executor runs a planned subset of tools, logs to audit store, and computes KPIs."""
    parsed = {
        "intent": "pattern_search",
        "pattern": "velocity",
        "filters": {
            "min_amount": 50000.0
        }
    }
    plan = build_plan("Find velocity over 50k", parsed)
    
    result = execute_plan(plan)
    
    assert result.run_id is not None
    assert result.kpis["scanned_transactions"] > 0
    assert "total_transactions" in result.kpis
    assert "execution_duration_ms" in result.kpis
    assert len(result.plan.steps) == 5
