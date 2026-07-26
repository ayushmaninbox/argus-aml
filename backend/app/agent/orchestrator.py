from .parser import parse_intent
from .planner import build_plan
from .executor import execute_plan
from .synthesizer import synthesize_result
from ..models.schemas import RiskResult

def run_query(query: str) -> RiskResult:
    """Run the complete agentic AML loop for a natural language query."""
    # 1. Intent & Filter parsing via LLM
    parsed = parse_intent(query)
    
    # 2. Dynamic Execution Planning
    plan = build_plan(query, parsed)
    
    # 3. Execution (Data loading, filtering, rules/ML, SQLite audit logging)
    result = execute_plan(plan)
    
    # 4. Result synthesis via LLM
    summary = synthesize_result(query, result.plan, result.flags, result.kpis)
    result.summary = summary
    
    return result

run_orchestrator = run_query


if __name__ == "__main__":
    # Standard local test runner if executed directly
    import sys
    
    test_query = "Find structuring patterns in the last 30 days"
    if len(sys.argv) > 1:
        test_query = " ".join(sys.argv[1:])
        
    print(f"Running agent for query: '{test_query}'...")
    try:
        res = run_query(test_query)
        print("\n=== RUN COMPLETE ===")
        print(f"Run ID: {res.run_id}")
        print(f"Intent: {res.plan.intent}")
        print(f"Filters: {res.plan.filters.model_dump(exclude_none=True)}")
        print("\nSteps:")
        for step in res.plan.steps:
            print(f"- {step.tool}: {step.action} ({step.duration_ms or 0}ms) -- {step.reason}")
        print(f"\nKPIs: {res.kpis}")
        print(f"Flags raised: {len(res.flags)}")
        print(f"\nSummary:\n{res.summary}")
    except Exception as e:
        print(f"\nError: {e}")
