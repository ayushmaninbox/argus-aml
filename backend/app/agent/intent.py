"""Intent parsing: natural-language query → structured IntentSpec.

The LLM extracts WHAT the user wants (intent, pattern, filters, entities).
Everything downstream — which tools run, what gets flagged — is deterministic
code keyed off this spec.
"""

import json
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from ..models.schemas import AMLPattern, QueryFilters
from .llm import chat

Intent = Literal[
    "full_analysis",   # broad "find suspicious activity" sweeps
    "pattern_search",  # a named AML typology is the target
    "aggregation",     # count/threshold question answerable by aggregation
    "entity_lookup",   # one specific customer/account
    "eda_only",        # profile/describe the data, no detection asked
]


class IntentSpec(BaseModel):
    intent: Intent
    pattern: AMLPattern | None = None
    filters: QueryFilters = Field(default_factory=QueryFilters)
    top_n: int = 50


SYSTEM_PROMPT = """You are the query parser for Argus, an anti-money-laundering analysis agent.
Turn the user's question about a bank transaction dataset into strict JSON:

{
  "intent": "full_analysis" | "pattern_search" | "aggregation" | "entity_lookup" | "eda_only",
  "pattern": null | "structuring" | "smurfing" | "layering" | "rapid_cash_out" | "velocity" | "anomaly",
  "filters": {
    "last_n_days": null | int,          // "last 30 days" -> 30 (relative windows)
    "date_from": null | "YYYY-MM-DD",   // explicit dates only
    "date_to": null | "YYYY-MM-DD",
    "min_amount": null | number,
    "max_amount": null | number,        // "under $10,000" -> 10000
    "currency": null | string,          // e.g. "US Dollar", "Euro", "Bitcoin"
    "payment_format": null | string,    // one of: ACH, Bitcoin, Cash, Cheque, Credit Card, Reinvestment, Wire
    "bank": null | string,
    "account": null | string,           // a specific account id if given
    "customer": null | string,          // customer/entity reference, e.g. "4521"
    "min_txn_count": null | int         // "10+ transactions" -> 10
  },
  "top_n": 50
}

Intent rules:
- Broad sweeps ("analyse for suspicious activity", "flag high-risk customers") -> "full_analysis".
- A named typology (structuring, smurfing, layering, cash-out, velocity/burst) -> "pattern_search" + pattern.
- Counting/threshold questions ("which customers made 10+ transactions under $10,000?") -> "aggregation" (set min_txn_count / max_amount). No pattern.
- One specific customer or account ("is customer 4521 suspicious?") -> "entity_lookup" (set filters.customer or filters.account).
- "Profile / describe / explore the data" with no detection ask -> "eda_only".
Respond with the JSON object only."""


def parse_intent(query: str) -> IntentSpec:
    raw = chat(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": query},
        ],
        temperature=0.0,
        json_mode=True,
    )
    try:
        return IntentSpec.model_validate(json.loads(raw))
    except (json.JSONDecodeError, ValidationError):
        # one corrective retry with the error shown to the model
        raw2 = chat(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": query},
                {"role": "assistant", "content": raw},
                {
                    "role": "user",
                    "content": "That was not valid JSON for the schema. "
                    "Reply with ONLY the corrected JSON object.",
                },
            ],
            temperature=0.0,
            json_mode=True,
        )
        return IntentSpec.model_validate(json.loads(raw2))
