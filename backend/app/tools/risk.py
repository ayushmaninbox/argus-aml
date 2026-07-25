"""Risk Classification Tool — fuse rule signals + ML score into risk levels
and escalation actions.

Fusion: rules dominate (they are auditable and typology-specific); the ML
anomaly score corroborates or, alone, surfaces un-named anomalies at reduced
weight. Deterministic: same signals + scores → same flags.
"""

import pandas as pd

from ..models.schemas import AMLPattern, Escalation, Flag, RiskLevel
from .explain import explain_flag

RULE_WEIGHT = 0.7
ML_WEIGHT = 0.3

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
        score = min(1.0, RULE_WEIGHT * sig["strength"] + ML_WEIGHT * ml_part)
        level = _level(score)
        evidence = {**sig["evidence"], "ml_anomaly_score": round(ml_part, 3)}
        flags.append(
            Flag(
                entity_type="account",
                entity_id=account,
                pattern=AMLPattern(pattern),
                risk_level=level,
                score=round(score, 3),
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
