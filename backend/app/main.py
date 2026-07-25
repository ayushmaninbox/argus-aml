from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .data import load_data, sample_data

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


@app.get("/data/info")
def data_info() -> dict:
    """Return dataset statistics — shape, columns, label counts, sample preview."""
    df = load_data()
    sampled = sample_data(df)
    return {
        "full_dataset": {
            "rows": len(df),
            "columns": list(df.columns),
            "laundering_count": int(df["is_laundering"].sum()),
            "normal_count": int((df["is_laundering"] == 0).sum()),
            "date_range": {
                "start": str(df["timestamp"].min()),
                "end": str(df["timestamp"].max()),
            },
        },
        "sampled_dataset": {
            "rows": len(sampled),
            "laundering_count": int(sampled["is_laundering"].sum()),
            "normal_count": int((sampled["is_laundering"] == 0).sum()),
            "laundering_pct": round(sampled["is_laundering"].mean() * 100, 2),
        },
    }

