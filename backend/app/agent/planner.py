from typing import Any
from ..models.schemas import ExecutionPlan, PlanStep, QueryFilters, AMLPattern

def build_plan(query: str, parsed: dict) -> ExecutionPlan:
    """Build a dynamic execution plan from the parsed intent and filters."""
    intent = parsed.get("intent", "full_analysis")
    pattern_str = parsed.get("pattern")
    pattern = AMLPattern(pattern_str) if pattern_str else None
    filters_dict = parsed.get("filters", {})
    
    # Cast filters
    filters = QueryFilters(**filters_dict)
    
    steps = []
    
    # 1. Filter Step
    has_filters = any(v is not None for v in filters_dict.values())
    if has_filters:
        steps.append(
            PlanStep(
                tool="filters",
                action="invoked",
                reason="Query contains specific criteria (dates, amounts, bank, customer, etc.)",
                params=filters_dict,
            )
        )
    else:
        steps.append(
            PlanStep(
                tool="filters",
                action="skipped",
                reason="No filters specified; running on full slice",
            )
        )
        
    # 2. EDA Step
    if intent == "full_analysis":
        steps.append(
            PlanStep(
                tool="eda",
                action="invoked",
                reason="Broad exploration query; profiling and transaction distributions are required",
            )
        )
    else:
        steps.append(
            PlanStep(
                tool="eda",
                action="skipped",
                reason="Targeted query; skipping broad statistical profiling to focus on specific analysis",
            )
        )
        
    # 3. Rule Detector Step
    # Run rules for broad analyses, pattern searches, or if a pattern is explicitly requested
    run_rules = (intent in ("full_analysis", "pattern_search") or pattern is not None)
    # But skip rules if it is a pure single entity lookup and we are just reading historic logs, 
    # unless they ask for dynamic risk assessment. 
    # If the user asks "Who made 10+ transactions...", it requires rules.
    # If they ask "Is customer 4521 suspicious?", we run rules to check them.
    if run_rules:
        steps.append(
            PlanStep(
                tool="rules",
                action="invoked",
                reason=f"Invoking deterministic rules to detect AML patterns ({pattern.value if pattern else 'all patterns'})",
                params={"patterns": [pattern.value] if pattern else None},
            )
        )
    else:
        steps.append(
            PlanStep(
                tool="rules",
                action="skipped",
                reason="Query does not request typology-based suspicious pattern searches",
            )
        )
        
    # 4. ML Anomaly Step (Isolation Forest)
    # ML is run for full analysis, or when seeking general anomalies.
    # It is skipped if a specific pattern check is requested that can be resolved via pure rules/aggregation.
    run_ml = (intent == "full_analysis" or (intent == "pattern_search" and pattern in (AMLPattern.ANOMALY, None)))
    if run_ml:
        steps.append(
            PlanStep(
                tool="isolation_forest",
                action="invoked",
                reason="Invoking Isolation Forest anomaly detection to catch un-named statistical outliers",
            )
        )
    else:
        steps.append(
            PlanStep(
                tool="isolation_forest",
                action="skipped",
                reason="Specific pattern search or lookup; ML anomaly score is not required",
            )
        )
        
    # 5. Risk Classification Step
    if run_rules or run_ml:
        steps.append(
            PlanStep(
                tool="risk_classification",
                action="invoked",
                reason="Merging rule alerts and ML anomaly scores to classify entities by risk level and assign escalation actions",
            )
        )
    else:
        steps.append(
            PlanStep(
                tool="risk_classification",
                action="skipped",
                reason="No active risk detection tools were run",
            )
        )
        
    return ExecutionPlan(
        query=query,
        intent=intent,
        pattern=pattern,
        filters=filters,
        steps=steps,
    )
