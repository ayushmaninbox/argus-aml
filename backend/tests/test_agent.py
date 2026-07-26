"""Unit and integration tests for the Intent Parser and Agent Orchestrator."""

import json
from unittest.mock import patch, MagicMock
import pytest
import httpx

from app.models.schemas import AMLPattern, RiskLevel, Escalation
from app.agent.parser import parse_query_fallback, parse_query
from app.agent.orchestrator import run_orchestrator


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    from app.store.db import init_db
    init_db()


def test_fallback_parser_structuring():
    """Test regex parsing on structuring query."""
    res = parse_query_fallback("Find structuring patterns in the last 30 days")
    assert res["intent"] == "pattern_search"
    assert res["pattern"] == "structuring"
    assert res["filters"]["last_n_days"] == 30


def test_fallback_parser_aggregation():
    """Test regex parsing on threshold aggregation query."""
    res = parse_query_fallback("Which customers made 10+ transactions under $10,000?")
    assert res["intent"] == "pattern_search"
    assert res["pattern"] is None
    assert res["filters"]["min_txn_count"] == 10
    assert res["filters"]["max_amount"] == 10000.0


def test_fallback_parser_entity_lookup():
    """Test regex parsing on entity lookup queries."""
    # Test customer ID matching
    res1 = parse_query_fallback("Is customer ID 4521 suspicious?")
    assert res1["intent"] == "entity_lookup"
    assert res1["entities"]["customer"] == "4521"
    assert res1["filters"]["customer"] == "4521"

    # Test account ID matching
    res2 = parse_query_fallback("Check account 8000EBD30")
    assert res2["intent"] == "entity_lookup"
    assert res2["entities"]["account"] == "8000EBD30"
    assert res2["filters"]["account"] == "8000EBD30"


@patch("httpx.Client.post")
def test_parse_query_with_mock_openrouter(mock_post):
    """Test parser uses OpenRouter when API key is set and call succeeds."""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "intent": "pattern_search",
                        "pattern": "layering",
                        "filters": {"currency": "US Dollar"},
                        "entities": {"customer": None, "account": None, "bank": None}
                    })
                }
            }
        ]
    }
    mock_post.return_value = mock_response

    # Force API key setting for testing
    with patch("app.agent.parser.settings.openrouter_api_key", "mock-key"):
        res = parse_query("Show me layering in USD")
        assert res["intent"] == "pattern_search"
        assert res["pattern"] == "layering"
        assert res["filters"]["currency"] == "US Dollar"


def test_orchestrator_integration_structuring():
    """Integration test running the orchestrator for structuring pattern search."""
    # We mock parse_query so it uses a quick response without calling OpenRouter
    with patch("app.agent.orchestrator.parse_query") as mock_parse:
        mock_parse.return_value = {
            "intent": "pattern_search",
            "pattern": "structuring",
            "filters": {"last_n_days": 30},
            "entities": {"customer": None, "account": None, "bank": None}
        }
        
        # Run orchestrator
        res = run_orchestrator("Find structuring patterns in the last 30 days")
        
        # Verify plan layout
        assert res.plan.intent == "pattern_search"
        assert res.plan.pattern == AMLPattern.STRUCTURING
        assert res.plan.filters.last_n_days == 30
        
        # Verify tool execution steps: EDA must be skipped, features & rules must be invoked, ML must be invoked
        steps = {step.tool: step.action for step in res.plan.steps}
        assert steps["run_eda"] == "skipped"
        assert steps["build_features"] == "invoked"
        assert steps["run_rules"] == "invoked"
        assert steps["run_isolation_forest"] == "invoked"
        assert steps["classify"] == "invoked"

        # Verify results have been computed
        assert res.run_id is not None
        assert isinstance(res.flags, list)
        assert res.summary != ""


def test_orchestrator_integration_aggregation():
    """Integration test running the orchestrator for a pure threshold aggregation query."""
    with patch("app.agent.orchestrator.parse_query") as mock_parse:
        mock_parse.return_value = {
            "intent": "pattern_search",
            "pattern": None,
            "filters": {"min_txn_count": 10, "max_amount": 10000.0},
            "entities": {"customer": None, "account": None, "bank": None}
        }
        
        res = run_orchestrator("Which customers made 10+ transactions under $10,000?")
        
        steps = {step.tool: step.action for step in res.plan.steps}
        assert steps["run_eda"] == "skipped"
        assert steps["build_features"] == "invoked"
        assert steps["run_rules"] == "invoked"
        # ML must be skipped for pure aggregation/threshold query
        assert steps["run_isolation_forest"] == "skipped"
        assert steps["classify"] == "invoked"


def test_orchestrator_integration_entity_lookup():
    """Integration test running the orchestrator for single-entity customer lookup."""
    with patch("app.agent.orchestrator.parse_query") as mock_parse:
        mock_parse.return_value = {
            "intent": "entity_lookup",
            "pattern": None,
            "filters": {"customer": "4521"},
            "entities": {"customer": "4521", "account": None, "bank": None}
        }
        
        res = run_orchestrator("Is customer 4521 suspicious?")
        
        steps = {step.tool: step.action for step in res.plan.steps}
        # Entity lookup skips EDA, feature building, rules, ML and classify
        assert steps["run_eda"] == "skipped"
        assert steps["build_features"] == "skipped"
        assert steps["run_rules"] == "skipped"
        assert steps["run_isolation_forest"] == "skipped"
        assert steps["classify"] == "skipped"
