from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings

app = FastAPI(
    title="Argus AML API",
    version="0.1.0",
    description=(
        "Agentic anti-money-laundering analysis. A natural-language query is "
        "parsed into intent + filters, planned into a dynamic tool sequence, "
        "and executed against transaction data — returning explainable, "
        "risk-classified flags with escalation recommendations."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    """Liveness check — the frontend's status pill polls this."""
    return {
        "status": "ok",
        "service": "argus-aml",
        "version": app.version,
        "dataset_present": settings.data_path.exists(),
    }
