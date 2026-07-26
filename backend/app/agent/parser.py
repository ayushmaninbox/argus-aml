"""Intent Parser — Extracts intent, filters, entities, and pattern from natural language.

Uses Gemini 2.5 Flash via OpenRouter when API key is present, with a robust
regex/rule-based fallback parser for zero-setup offline capability.
"""

import json
import re
import logging
from typing import Any, Dict, Optional
import httpx

from ..config import settings
from ..models.schemas import AMLPattern, QueryFilters

logger = logging.getLogger("argus.agent.parser")

SYSTEM_PROMPT = """You are the intent parser for Argus AML, an anti-money laundering analyst workbench.
Your job is to parse a natural-language query about a transaction dataset into a structured JSON object.

The transaction dataset contains columns:
- timestamp: datetime
- from_bank, to_bank: bank codes
- from_account, to_account: account codes
- amount_paid: transaction amount
- payment_currency: e.g. "US Dollar", "Euro"
- payment_format: e.g. "ACH", "Wire", "Cash", "Cheque", "Credit Card", "Bitcoin"
- is_laundering: ground-truth label

Note: The dataset has no country or customer segment columns. Country/segment filters in the query should be mapped to relevant currencies, payment formats, or banks if possible.

You must classify the query into one of three intents:
1. `dataset_analysis`: Broad, exploratory query to analyze the entire dataset (e.g. "Analyse this dataset for suspicious activity", "Find all laundering flags", "summarize data").
2. `pattern_search`: Search for specific Typologies/Patterns (e.g. structuring, smurfing, layering, velocity) or custom thresholds (e.g. "structuring patterns in the last 30 days", "10+ transactions under $10k").
3. `entity_lookup`: Lookup a specific customer or account ID (e.g. "Is customer 4521 suspicious?", "Check account 8000EBD30").

Extract filters where applicable:
- date_from, date_to (ISO datetime strings)
- last_n_days (integer, e.g. "last 30 days" -> 30)
- min_amount, max_amount (numbers, e.g. "under $10,000" -> max_amount = 10000.0)
- currency (matching dataset values like "US Dollar", "Euro")
- payment_format (matching dataset values: "ACH", "Wire", "Cash", "Cheque", "Credit Card", "Bitcoin")
- bank (bank code string)
- account (account ID string)
- customer (customer ID string or reference like "4521")
- min_txn_count (integer, e.g. "10+ transactions" -> 10)

Extract the target AML pattern typologies:
- `structuring`: repeated sub-threshold transactions.
- `smurfing`: inbound payments from multiple senders.
- `layering`: pass-through layering through intermediaries.
- `rapid_cash_out`: inbound funds exiting as cash.
- `velocity`: transaction volume spikes.
- `anomaly`: unclassified/general anomalies.
- Or null if no specific pattern is queried.

Extract entities:
- customer: customer ID (e.g., "4521")
- account: account ID (e.g., "8000EBD30")
- bank: bank ID if any

You MUST return ONLY a valid JSON object matching the following schema. Do not wrap in markdown code blocks:
{
  "intent": "dataset_analysis | pattern_search | entity_lookup",
  "pattern": "structuring | smurfing | layering | rapid_cash_out | velocity | anomaly | null",
  "filters": {
    "date_from": "string or null",
    "date_to": "string or null",
    "last_n_days": "integer or null",
    "min_amount": "number or null",
    "max_amount": "number or null",
    "currency": "string or null",
    "payment_format": "string or null",
    "bank": "string or null",
    "account": "string or null",
    "customer": "string or null",
    "min_txn_count": "integer or null"
  },
  "entities": {
    "customer": "string or null",
    "account": "string or null",
    "bank": "string or null"
  }
}
"""


def parse_query_fallback(query: str) -> Dict[str, Any]:
    """Robust regex-based query parsing fallback."""
    q = query.lower().strip()
    intent = "dataset_analysis"
    pattern = None
    filters: Dict[str, Any] = {}
    entities: Dict[str, Any] = {
        "customer": None,
        "account": None,
        "bank": None,
    }

    # 1. Detect Entity Lookup
    # Matches: customer 4521, customer id 4521, customer #4521, account 8000EBD30, etc.
    cust_match = re.search(r"customer\s*(?:id|#)?\s*([a-z0-9#\-_]+)", q)
    acct_match = re.search(r"account\s*(?:id|#)?\s*([a-z0-9]+)", q)
    
    if cust_match:
        intent = "entity_lookup"
        val = cust_match.group(1).upper()
        entities["customer"] = val
        filters["customer"] = val
    elif acct_match:
        intent = "entity_lookup"
        val = acct_match.group(1).upper()
        entities["account"] = val
        filters["account"] = val
    elif "suspicious?" in q or "check" in q:
        # Check if a standalone number looks like a customer reference
        num_match = re.search(r"\b\d{4,}\b", q)
        hex_match = re.search(r"\b[0-9a-f]{8,}\b", q)
        if num_match:
            intent = "entity_lookup"
            entities["customer"] = num_match.group(0)
            filters["customer"] = num_match.group(0)
        elif hex_match:
            intent = "entity_lookup"
            entities["account"] = hex_match.group(0).upper()
            filters["account"] = hex_match.group(0).upper()

    # 2. Detect Patterns
    if "structuring" in q:
        intent = "pattern_search"
        pattern = "structuring"
    elif "smurfing" in q:
        intent = "pattern_search"
        pattern = "smurfing"
    elif "layering" in q:
        intent = "pattern_search"
        pattern = "layering"
    elif "cash-out" in q or "cash out" in q:
        intent = "pattern_search"
        pattern = "rapid_cash_out"
    elif "velocity" in q or "burst" in q:
        intent = "pattern_search"
        pattern = "velocity"
    elif "anomaly" in q or "anomalous" in q:
        intent = "pattern_search"
        pattern = "anomaly"

    # 3. Extract Filters
    # last N days
    days_match = re.search(r"(\d+)\s*days?", q)
    if days_match:
        filters["last_n_days"] = int(days_match.group(1))

    # min_txn_count (e.g. 10+ transactions)
    txn_match = re.search(r"(\d+)\s*\+\s*(?:transactions|txns|payments)", q)
    if txn_match:
        intent = "pattern_search"
        filters["min_txn_count"] = int(txn_match.group(1))

    # amount limits: under $10,000, under 10000, less than 10k
    under_match = re.search(r"(?:under|less than|below)\s*\$?\s*([\d,]+)\s*(k|thousand)?", q)
    if under_match:
        val_str = under_match.group(1).replace(",", "")
        amount = float(val_str)
        if under_match.group(2) == "k":
            amount *= 1000
        filters["max_amount"] = amount

    over_match = re.search(r"(?:over|greater than|above|more than)\s*\$?\s*([\d,]+)\s*(k|thousand)?", q)
    if over_match:
        val_str = over_match.group(1).replace(",", "")
        amount = float(val_str)
        if over_match.group(2) == "k":
            amount *= 1000
        filters["min_amount"] = amount

    # Currency extraction
    if "dollar" in q or "usd" in q:
        filters["currency"] = "US Dollar"
    elif "euro" in q or "eur" in q:
        filters["currency"] = "Euro"

    # Payment formats
    for fmt in ["ach", "wire", "cash", "cheque", "credit card", "bitcoin"]:
        if fmt in q:
            # Map exactly to dataset categories (capitalized)
            if fmt == "credit card":
                filters["payment_format"] = "Credit Card"
            else:
                filters["payment_format"] = fmt.capitalize()
            break

    return {
        "intent": intent,
        "pattern": pattern,
        "filters": filters,
        "entities": entities,
    }


def parse_query(query: str) -> Dict[str, Any]:
    """Parse intent, filters, entities, and pattern using OpenRouter/Gemini or fallback."""
    if not settings.openrouter_api_key:
        logger.info("No OpenRouter API key found. Using fallback regex parser.")
        return parse_query_fallback(query)

    try:
        headers = {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/google-deepmind/argus-aml",
            "X-Title": "Argus AML Workbench",
        }
        data = {
            "model": settings.openrouter_model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Query: {query}"},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.0,
        }

        # Make request via httpx
        with httpx.Client(timeout=15.0) as client:
            response = client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=data,
            )
            response.raise_for_status()
            res_json = response.json()
            content = res_json["choices"][0]["message"]["content"]
            
            # Clean possible markdown wrapping
            if content.startswith("```"):
                content = re.sub(r"^```[a-zA-Z]*\n", "", content)
                content = re.sub(r"\n```$", "", content)
            
            parsed = json.loads(content)
            logger.info(f"OpenRouter intent parse successful: {parsed}")
            return parsed

    except Exception as e:
        logger.warning(f"OpenRouter call failed ({e}). Falling back to regex parser.")
        return parse_query_fallback(query)
