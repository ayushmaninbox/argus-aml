"""Agent Orchestrator — Planner, Executor, and Synthesizer.

Coordinates intent parsing, dynamic tool planning, execution on sampled data,
and summary synthesis using Gemini/OpenRouter with local fallback.
"""

import time
import json
import logging
from typing import Any, Dict, List
import httpx

from ..config import settings
from ..models.schemas import (
    AMLPattern,
    Escalation,
    ExecutionPlan,
    Flag,
    PlanStep,
    QueryFilters,
    RiskLevel,
    RiskResult,
)
from ..data.loader import load_sample, load_accounts
from ..store.audit import record_run, flags_for_entity
from ..tools.filters import apply_filters, resolve_customer_accounts
from ..tools.eda import run_eda
from ..tools.features import build_features
from ..tools.detectors import run_rules, run_isolation_forest
from ..tools.risk import classify
from .parser import parse_query

logger = logging.getLogger("argus.agent.orchestrator")

SYNTHESIZER_PROMPT = """You are the Argus AML Senior Compliance Officer.
Review the following query and the corresponding detection engine execution trace, then write a concise, professional compliance summary.

In your summary:
1. State the analyst's query and the intent/filters parsed.
2. Outline the findings: mention how many entities were scanned, how many flags were raised, and highlight any High or Medium risk actors.
3. Reference specific typologies detected (e.g. structuring, smurfing, layering).
4. Recommend next steps (e.g., filing a SAR/STR, monitoring, or further manual audit).

Keep it professional, objective, and under 3 paragraphs. Do not mention "Gemini", "LLM", or "OpenRouter" in the output.

Query: {query}
Execution Plan: {plan_json}
Flags Raised: {flags_json}
EDA Summary: {eda_json}
"""


def _synthesize_fallback(query: str, plan: ExecutionPlan, flags: List[Flag], eda_summary: Dict[str, Any]) -> str:
    """Generate a clean analyst summary locally if OpenRouter is unavailable."""
    summary_parts = []
    
    # 1. Query & Intent
    intent_str = plan.intent.replace("_", " ")
    summary_parts.append(
        f"Argus AML performed a dynamic '{intent_str}' query for: '{query}'."
    )
    
    # 2. Scanned / Results
    flags_count = len(flags)
    high_risk_count = sum(1 for f in flags if f.risk_level == RiskLevel.HIGH)
    med_risk_count = sum(1 for f in flags if f.risk_level == RiskLevel.MEDIUM)
    
    scanned_str = ""
    if eda_summary and "rows" in eda_summary:
        scanned_str = f" Scanned {eda_summary['rows']:,} transaction records across {eda_summary.get('accounts', 0):,} accounts."
        
    summary_parts.append(
        f"A total of {flags_count} flag(s) were raised during the run ({high_risk_count} High Risk, {med_risk_count} Medium Risk).{scanned_str}"
    )
    
    # 3. Typology focus & recommendations
    if flags:
        top_flag = flags[0]
        summary_parts.append(
            f"The primary focus is Account {top_flag.entity_id}, flagged for {top_flag.pattern.value.upper()} "
            f"(Score: {top_flag.score}) with recommendation: {top_flag.escalation.value.upper()}. "
            f"Reason: {top_flag.reason}"
        )
    else:
        summary_parts.append(
            "No anomalous behavior or typologies matching rules or unsupervised thresholds were flagged during this period. "
            "Continuous automated monitoring remains active."
        )
        
    return "\n\n".join(summary_parts)


def synthesize_summary(query: str, plan: ExecutionPlan, flags: List[Flag], eda_summary: Dict[str, Any]) -> str:
    """Synthesize analyst summary using Gemini via OpenRouter or fallback."""
    if not settings.openrouter_api_key:
        return _synthesize_fallback(query, plan, flags, eda_summary)
        
    try:
        flags_data = [f.model_dump() for f in flags[:10]]  # limit payload
        plan_data = plan.model_dump()
        
        headers = {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/google-deepmind/argus-aml",
            "X-Title": "Argus AML Workbench",
        }
        data = {
            "model": settings.openrouter_model,
            "messages": [
                {"role": "user", "content": SYNTHESIZER_PROMPT.format(
                    query=query,
                    plan_json=json.dumps(plan_data),
                    flags_json=json.dumps(flags_data),
                    eda_json=json.dumps(eda_summary or {}),
                )}
            ],
            "temperature": 0.2,
        }
        
        with httpx.Client(timeout=15.0) as client:
            response = client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=data,
            )
            response.raise_for_status()
            res_json = response.json()
            return res_json["choices"][0]["message"]["content"].strip()
            
    except Exception as e:
        logger.warning(f"Synthesis failed ({e}). Using local fallback.")
        return _synthesize_fallback(query, plan, flags, eda_summary)


def run_orchestrator(query_text: str) -> RiskResult:
    """Executes the natural-language query end-to-end on the sampled dataset."""
    logger.info(f"Processing query: {query_text}")
    
    # 1. Intent Parsing
    parsed = parse_query(query_text)
    intent = parsed.get("intent", "dataset_analysis")
    pattern_val = parsed.get("pattern")
    pattern = AMLPattern(pattern_val) if pattern_val else None
    
    raw_filters = parsed.get("filters", {})
    # Build QueryFilters pydantic model safely
    filters = QueryFilters(**{k: v for k, v in raw_filters.items() if v is not None})
    
    # Load dataset sample & accounts index
    df = load_sample()
    accounts_df = load_accounts()
    
    # Pre-determine which tools are invoked or skipped
    invocations = {
        "apply_filters": False,
        "run_eda": False,
        "build_features": False,
        "run_rules": False,
        "run_isolation_forest": False,
        "classify": False,
    }
    reasons = {}
    
    # Check if there's any filters active
    has_filters = any(getattr(filters, f) is not None for f in QueryFilters.model_fields)
    
    # apply_filters
    if has_filters or intent == "entity_lookup":
        invocations["apply_filters"] = True
        reasons["apply_filters"] = "query specifies filters or target entity"
    else:
        reasons["apply_filters"] = "no query filters specified"
        
    # run_eda
    if intent == "dataset_analysis":
        invocations["run_eda"] = True
        reasons["run_eda"] = "broad query requires baseline exploratory profiling"
    else:
        reasons["run_eda"] = "targeted query — broad exploration skipped"
        
    # build_features & rules & ML & classify
    if intent in ("dataset_analysis", "pattern_search"):
        invocations["build_features"] = True
        reasons["build_features"] = "computes behavior metrics for rules and ML"
        
        invocations["run_rules"] = True
        if pattern:
            reasons["run_rules"] = f"scans for specific typology: {pattern.value}"
        else:
            reasons["run_rules"] = "scans for all named suspicious rules/typologies"
            
        # Skip ML anomaly model if it is a pure aggregation/threshold query
        # e.g., filters min_txn_count or max_amount is present, but no named pattern typology is targeted
        is_pure_aggregation = (filters.min_txn_count is not None or filters.max_amount is not None) and pattern is None
        if is_pure_aggregation:
            reasons["run_isolation_forest"] = "aggregation/threshold query — ML anomaly detection not required"
        else:
            invocations["run_isolation_forest"] = True
            reasons["run_isolation_forest"] = "runs unsupervised anomaly scoring to detect un-named typologies"
            
        invocations["classify"] = True
        reasons["classify"] = "combines rule signals and ML anomaly scores into risk levels"
    else:
        # Entity lookup skips the full detection pipeline, gets existing flags or computes on-demand
        reasons["build_features"] = "entity lookup — standard feature building skipped"
        reasons["run_rules"] = "entity lookup — rule engine skipped"
        reasons["run_isolation_forest"] = "entity lookup — ML anomaly scoring skipped"
        reasons["classify"] = "entity lookup — risk fusion skipped"
        
    # 2. Execution Phase
    steps: List[PlanStep] = []
    
    current_df = df
    eda_summary = {}
    feats = None
    signals = []
    ml_scores = None
    flags: List[Flag] = []
    
    # Helper to track time & run tool
    def run_step(name: str, fn, *args, **kwargs) -> Any:
        params_summary = kwargs.pop("params_summary", {})
        start_t = time.perf_counter()
        res = fn(*args, **kwargs)
        dur = int((time.perf_counter() - start_t) * 1000)
        steps.append(
            PlanStep(
                tool=name,
                action="invoked",
                reason=reasons[name],
                duration_ms=dur,
                params=params_summary,
            )
        )
        return res
        
    def skip_step(name: str):
        steps.append(
            PlanStep(
                tool=name,
                action="skipped",
                reason=reasons[name],
            )
        )

    # Step 1: Filter
    if invocations["apply_filters"]:
        current_df, summary = run_step(
            "apply_filters",
            apply_filters,
            current_df,
            filters,
            accounts_df,
            params_summary=filters.model_dump(exclude_none=True),
        )
    else:
        skip_step("apply_filters")
        
    # Step 2: EDA
    if invocations["run_eda"]:
        eda_summary = run_step(
            "run_eda",
            run_eda,
            current_df,
        )
    else:
        skip_step("run_eda")
        
    # Step 3: Build Features
    if invocations["build_features"]:
        feats = run_step(
            "build_features",
            build_features,
            current_df,
        )
    else:
        skip_step("build_features")
        
    # Step 4: Run Rules
    if invocations["run_rules"] and feats is not None:
        rule_list = [pattern.value] if pattern else None
        signals = run_step(
            "run_rules",
            run_rules,
            current_df,
            feats,
            patterns=rule_list,
            params_summary={"patterns": rule_list} if rule_list else {},
        )
    else:
        skip_step("run_rules")
        
    # Step 5: Run Isolation Forest (ML)
    if invocations["run_isolation_forest"] and feats is not None:
        ml_scores = run_step(
            "run_isolation_forest",
            run_isolation_forest,
            feats,
        )
    else:
        skip_step("run_isolation_forest")
        
    # Step 6: Classify
    if invocations["classify"]:
        flags = run_step(
            "classify",
            classify,
            signals,
            ml_scores,
        )
    else:
        skip_step("classify")
        
    # Entity Lookup Execution Path
    if intent == "entity_lookup":
        # Resolve all accounts linked to this target customer/account
        target_accounts = []
        cust_ref = filters.customer or filters.account
        if cust_ref:
            target_accounts = resolve_customer_accounts(cust_ref, accounts_df)
            if not target_accounts and filters.account:
                target_accounts = [filters.account]
                
        # Gather historical audit flags
        db_flags = []
        for acct in target_accounts:
            db_flags.extend(flags_for_entity(acct))
            
        # Map DB model flags to Flag schemas
        for db_flag in db_flags:
            flags.append(
                Flag(
                    entity_type=db_flag.entity_type,
                    entity_id=db_flag.entity_id,
                    pattern=AMLPattern(db_flag.pattern),
                    risk_level=RiskLevel(db_flag.risk_level),
                    score=db_flag.score,
                    reason=db_flag.reason,
                    escalation=Escalation(db_flag.escalation),
                    evidence={"rule_version": db_flag.rule_version},
                )
            )
            
        # Also run on-demand detection on customer's transactions to find any un-recorded flags
        if target_accounts and not current_df.empty:
            # We already ran apply_filters, so current_df has only transactions for these accounts
            on_demand_feats = build_features(current_df)
            on_demand_rules = run_rules(current_df, on_demand_feats)
            on_demand_flags = classify(on_demand_rules)
            
            # De-duplicate: only add on-demand flags if not already present by pattern
            existing_patterns = {f.pattern for f in flags}
            for odf in on_demand_flags:
                if odf.pattern not in existing_patterns:
                    flags.append(odf)
                    
        # Sort combined lookup flags by score
        flags.sort(key=lambda f: f.score, reverse=True)
        
    # Construct final plan trace
    plan = ExecutionPlan(
        query=query_text,
        intent=intent,
        pattern=pattern,
        filters=filters,
        steps=steps,
    )
    
    # Persist the run in the database
    run_id = record_run(plan, flags)
    
    # 3. Synthesis Phase
    summary_text = synthesize_summary(query_text, plan, flags, eda_summary)
    
    # 4. KPI compilation
    kpis = {
        "scanned_rows": int(len(current_df)),
        "flags_raised": len(flags),
        "high_risk_flags": sum(1 for f in flags if f.risk_level == RiskLevel.HIGH),
        "duration_ms": sum(step.duration_ms for step in steps if step.duration_ms is not None),
    }
    
    return RiskResult(
        run_id=run_id,
        plan=plan,
        flags=flags,
        kpis=kpis,
        charts=eda_summary.get("charts", {}),
        summary=summary_text,
    )
