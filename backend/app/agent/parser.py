import json
import httpx
from ..config import settings
from ..models.schemas import AMLPattern

SYSTEM_PROMPT = """You are the intent parser for Argus AML, an anti-money laundering agent.
Your task is to parse a natural-language query about transaction data into structured filters and metadata.

Output ONLY a JSON object matching this schema:
{
  "intent": "full_analysis" | "pattern_search" | "entity_lookup" | "threshold_search",
  "pattern": "structuring" | "smurfing" | "layering" | "rapid_cash_out" | "velocity" | "anomaly" | null,
  "filters": {
    "date_from": string (ISO 8601, e.g. "2022-09-01T00:00:00") or null,
    "date_to": string (ISO 8601) or null,
    "last_n_days": integer or null,
    "min_amount": float or null,
    "max_amount": float or null,
    "currency": string or null,
    "payment_format": string or null,
    "bank": string or null,
    "account": string or null,
    "customer": string or null
  }
}

Guidelines:
1. Intents:
   - "full_analysis": broad exploration, e.g., "Analyse the dataset for suspicious activity".
   - "pattern_search": search for a specific typology, e.g., "Find structuring patterns".
   - "entity_lookup": target specific accounts or customers, e.g., "Is customer 4521 suspicious?" or "Check account 1234".
   - "threshold_search": looking for specific limits, e.g., "Who made payments over 100k?".
2. Patterns:
   - "structuring" for queries about "structuring", "under 10,000", "under 10k", "just under".
   - "smurfing" for smurfing, money mules, fanning-in.
   - "layering" for pass-through, hops, layering.
   - "rapid_cash_out" for rapid cash-out, quick cash, cash within 24h.
   - "velocity" for transactions count in a day, burst of activity.
3. Filters:
   - Normalize currency name to match standard categories if referenced (e.g. "US Dollar", "Euro", "Yen", "Rupee", "Bitcoin").
   - Normalize payment formats (e.g., "ACH", "Bitcoin", "Cash", "Cheque", "Credit Card", "Reinvestment", "Wire").
   - Extract raw account or customer numbers (e.g. "4521" -> customer: "4521" or account: "1234" -> account: "1234").
"""

def parse_intent(query: str) -> dict:
    """Parse intent, pattern, and filters from query using OpenRouter."""
    if not settings.openrouter_api_key.strip():
        raise ValueError(
            "OPENROUTER_API_KEY is not configured. "
            "Please provide a valid OpenRouter API key to run agent analysis."
        )

    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/ayushmaninbox/argus-aml",
        "X-Title": "Argus AML Agent",
    }

    payload = {
        "model": settings.openrouter_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Query: \"{query}\""},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.0,
    }

    try:
        response = httpx.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=15.0,
        )
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        return parsed
    except Exception as e:
        raise ValueError(f"Failed to parse query intent via OpenRouter: {e}") from e
