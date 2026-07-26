import httpx
from ..config import settings
from ..models.schemas import ExecutionPlan

SYSTEM_PROMPT = """You are the Lead AML Analyst at Argus AML.
Your task is to synthesize a professional, concise executive summary of an anti-money laundering analysis run.

You will be given:
1. The user's query.
2. The execution plan of tools.
3. Key performance indicators (KPIs) of the run.
4. The list of flagged accounts/entities, including risk scores, rules triggered, and explanation details.

Write a natural, cohesive summary of the findings. Keep it professional, structured, and under 3 paragraphs. Highlight high-risk alerts and summarize recommended escalation actions (monitor, review, report). Use markdown formatting for readability.
"""

def synthesize_result(query: str, plan: ExecutionPlan, flags: list, kpis: dict) -> str:
    """Synthesize findings and recommendations using OpenRouter."""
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

    # Format findings context for the prompt
    formatted_flags = []
    for f in flags[:10]:  # Include top 10 flags to avoid hitting token limits
        formatted_flags.append(
            f"- Account {f.entity_id}: Risk Level={f.risk_level.value.upper()} "
            f"(Score={f.score:.3f}), Typology={f.pattern.value}, Reason: {f.reason}"
        )
        
    context = (
        f"Query: \"{query}\"\n\n"
        f"Execution Plan: {plan.model_dump_json()}\n\n"
        f"KPIs:\n"
        f"- Scanned Transactions: {kpis.get('scanned_transactions')}\n"
        f"- Total Flags Raised: {kpis.get('flags_raised')}\n"
        f"- Execution Time: {kpis.get('execution_duration_ms')}ms\n\n"
        f"Top Flags:\n" + "\n".join(formatted_flags)
    )

    payload = {
        "model": settings.openrouter_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Here is the context of the run:\n{context}"},
        ],
        "temperature": 0.3,
    }

    try:
        response = httpx.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=20.0,
        )
        response.raise_for_status()
        data = response.json()
        summary = data["choices"][0]["message"]["content"]
        return summary
    except Exception as e:
        raise ValueError(f"Failed to synthesize result via OpenRouter: {e}") from e
