import time
from typing import Any
import pandas as pd

from ..data.loader import load_sample, load_accounts
from ..tools.filters import apply_filters
from ..tools.eda import run_eda
from ..tools.features import build_features
from ..tools.detectors import run_rules, run_isolation_forest
from ..tools.risk import classify
from ..store.audit import record_run
from ..models.schemas import ExecutionPlan, PlanStep, RiskResult, Flag

def execute_plan(plan: ExecutionPlan) -> RiskResult:
    """Execute the plan's dynamic tool steps, calculate KPIs, and persist the run."""
    total_start = time.perf_counter()
    
    # 1. Load data
    df = load_sample()
    accounts = load_accounts()
    
    filtered_df = df
    feats = None
    eda_charts = {}
    rule_alerts = []
    ml_scores = None
    flags = []
    
    # Map tool names to execution steps
    for step in plan.steps:
        if step.action == "skipped":
            continue
            
        step_start = time.perf_counter()
        
        try:
            if step.tool == "filters":
                filtered_df, filter_summary = apply_filters(filtered_df, plan.filters, accounts)
                step.params = {**step.params, "summary": filter_summary}
                
            elif step.tool == "eda":
                eda_summary = run_eda(filtered_df)
                eda_charts = eda_summary.get("charts", {})
                
            elif step.tool == "rules":
                if feats is None:
                    # Feature engineering is done on-demand if rule-based or ML tools are run
                    feat_start = time.perf_counter()
                    feats = build_features(filtered_df)
                    # We can log feature engineering time to rule step or track separately
                    
                patterns = step.params.get("patterns")
                rule_alerts = run_rules(filtered_df, feats, patterns=patterns)
                
            elif step.tool == "isolation_forest":
                if feats is None:
                    feats = build_features(filtered_df)
                ml_scores = run_isolation_forest(feats)
                
            elif step.tool == "risk_classification":
                flags = classify(rule_alerts, ml_scores)
                
            step.duration_ms = int((time.perf_counter() - step_start) * 1000)
            
        except Exception as e:
            step.action = "skipped"
            step.reason = f"Execution failed: {e}"
            step.duration_ms = int((time.perf_counter() - step_start) * 1000)
            
    # Calculate KPIs
    scanned = len(filtered_df)
    total = len(df)
    flags_count = len(flags)
    total_duration = int((time.perf_counter() - total_start) * 1000)
    
    kpis = {
        "scanned_transactions": scanned,
        "total_transactions": total,
        "flags_raised": flags_count,
        "execution_duration_ms": total_duration,
    }
    
    # Persist the run and its flags in SQLite audit tables
    run_id = record_run(plan, flags)
    
    return RiskResult(
        run_id=run_id,
        plan=plan,
        flags=flags,
        kpis=kpis,
        charts=eda_charts,
    )
