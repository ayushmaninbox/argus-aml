"""Risk Classification Tool — fuse rule signals + ML score into risk levels
and escalation actions.

Fusion: rules dominate (they are auditable and typology-specific); the ML
anomaly score corroborates or, alone, surfaces un-named anomalies at reduced
weight. Deterministic: same signals + scores -> same flags.
"""

import math

import pandas as pd

from ..models.schemas import AMLPattern, Escalation, Flag, RiskLevel
from .explain import explain_flag

# ML-only candidates need to be clearly anomalous before they surface
ML_ONLY_FLOOR = 0.85
ML_ONLY_SCALE = 0.6  # un-named anomalies cap lower than typology hits

HIGH_CUTOFF = 0.75
MEDIUM_CUTOFF = 0.45

ESCALATION_BY_LEVEL = {
    RiskLevel.HIGH: Escalation.REPORT,
    RiskLevel.MEDIUM: Escalation.REVIEW,
    RiskLevel.LOW: Escalation.MONITOR,
}


def calculate_risk_score(
    flag_type: str, 
    amount_involved: float = 0.0, 
    prior_flags_count: int = 0,
    ml_anomaly_score: float = 0.0
) -> float:
    """
    Calculates a dynamic risk score (0.00 to 1.00) based on typology severity,
    financial magnitude, and historical repeat-offender behavior.
    """
    # Pattern ids use underscores ("rapid_cash_out"); normalize so multi-word
    # typologies match. Without this, rapid_cash_out fell through to the
    # generic-anomaly baseline and was systematically under-scored.
    flag_lower = str(flag_type).lower().replace("_", " ")

    # 1. BASE SEVERITY BY TYPOLOGY (Start with realistic, nuanced baselines)
    if any(w in flag_lower for w in ["layering", "rapid cash out", "velocity"]):
        score = 0.70  # Serious warning signs start at upper Medium Risk (0.70 < 0.75 High Cutoff)
    elif any(w in flag_lower for w in ["structuring", "smurfing"]):
        score = 0.50  # Evasion patterns start at standard Medium Risk
    else:
        score = 0.35  # Generic anomalies start at Low Risk

    # 2. FINANCIAL MAGNITUDE BOOST — continuous (log-scaled), not stepped.
    # Stepped bands made hundreds of accounts share an identical score, so the
    # analyst queue had no meaningful order and everything saturated at 1.00.
    # A $5M layering case must outrank a $60k one.
    if amount_involved > 0:
        score += min(0.30, 0.075 * math.log10(1 + amount_involved / 1_000))

    # 3. REPEAT OFFENDER BOOST (Your screenshot shows "14 prior audit flags on record"!)
    # Persistent offenders shouldn't get the benefit of the doubt
    if prior_flags_count >= 10:
        score += 0.15
    elif prior_flags_count >= 3:
        score += 0.08
        
    # 4. MACHINE LEARNING ANOMALY BOOST — continuous, so a 0.99 outlier
    # outranks a 0.71 one instead of both getting the same flat bump.
    score += 0.12 * max(0.0, min(1.0, ml_anomaly_score))

    # Cap the final score between 0.00 and 1.00. 3dp keeps ordering meaningful
    # (2dp collapsed hundreds of accounts into identical ties).
    return round(min(max(score, 0.00), 1.00), 3)


def _level(score: float) -> RiskLevel:
    if score >= HIGH_CUTOFF:
        return RiskLevel.HIGH
    if score >= MEDIUM_CUTOFF:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


def classify(
    rule_signals: list[dict],
    ml_scores: pd.Series | None = None,
    top_n: int = 50,
) -> list[Flag]:
    """Combine signals into per-account flags, strongest first."""
    ml = ml_scores if ml_scores is not None else pd.Series(dtype=float)

    # strongest rule signal per (account, pattern)
    best: dict[tuple[str, str], dict] = {}
    for sig in rule_signals:
        key = (sig["account"], sig["pattern"])
        if key not in best or sig["strength"] > best[key]["strength"]:
            best[key] = sig

    flags: list[Flag] = []
    rule_accounts = set()
    for (account, pattern), sig in best.items():
        rule_accounts.add(account)
        ml_part = float(ml.get(account, 0.0))
        
        # --- SMART EVIDENCE EXTRACTION ---
        ev = sig.get("evidence", {})
        
        # Extract highest dollar amount involved from evidence dictionary
        amount_involved = 0.0
        for k, v in ev.items():
            if any(term in str(k).lower() for term in ["total", "amount", "sum", "volume", "max"]):
                try:
                    amount_involved = max(amount_involved, float(v))
                except (ValueError, TypeError):
                    pass
                    
        # Extract prior flags history from evidence if available
        prior_flags = 0
        for k, v in ev.items():
            if any(term in str(k).lower() for term in ["prior", "flags", "history", "audit"]):
                try:
                    prior_flags = max(prior_flags, int(v))
                except (ValueError, TypeError):
                    pass
        
        # --- CALL THE DYNAMIC RISK SCORER ---
        score = calculate_risk_score(
            flag_type=pattern,
            amount_involved=amount_involved,
            prior_flags_count=prior_flags,
            ml_anomaly_score=ml_part
        )
        
        level = _level(score)
        evidence = {**ev, "ml_anomaly_score": round(ml_part, 3)}
        flags.append(
            Flag(
                entity_type="account",
                entity_id=account,
                pattern=AMLPattern(pattern),
                risk_level=level,
                score=score,
                reason=explain_flag(pattern, account, evidence),
                escalation=ESCALATION_BY_LEVEL[level],
                evidence=evidence,
            )
        )

    # ML-only anomalies: no rule fired, but behaviour is far off-population
    if not ml.empty:
        for account, ml_score in ml[ml >= ML_ONLY_FLOOR].items():
            if account in rule_accounts:
                continue
            score = round(float(ml_score) * ML_ONLY_SCALE, 3)
            level = _level(score)
            evidence = {"ml_anomaly_score": round(float(ml_score), 3)}
            flags.append(
                Flag(
                    entity_type="account",
                    entity_id=str(account),
                    pattern=AMLPattern.ANOMALY,
                    risk_level=level,
                    score=score,
                    reason=explain_flag("anomaly", str(account), evidence),
                    escalation=ESCALATION_BY_LEVEL[level],
                    evidence=evidence,
                )
            )

    flags.sort(key=lambda f: f.score, reverse=True)
    return flags[:top_n]