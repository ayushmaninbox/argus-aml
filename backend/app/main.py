from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .store.db import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()  # create audit tables if missing (SQLite: also creates the file)
    yield


app = FastAPI(
    title="Argus AML API",
    version="0.2.0",
    description=(
        "Agentic anti-money-laundering analysis. A natural-language query is "
        "parsed into intent + filters, planned into a dynamic tool sequence, "
        "and executed against transaction data — returning explainable, "
        "risk-classified flags with escalation recommendations."
    ),
    lifespan=lifespan,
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


from pydantic import BaseModel
from .models.schemas import RiskResult


class QueryRequest(BaseModel):
    query: str


@app.get("/dataset/info")
def dataset_info() -> dict:
    """Dataset summary. First call builds the parquet caches (slow once)."""
    from .data.loader import dataset_info as info

    return info()


@app.post("/query", response_model=RiskResult)
def query(req: QueryRequest) -> RiskResult:
    """Run the dynamic agentic plan for a natural-language query."""
    from fastapi import HTTPException
    from .agent.orchestrator import run_orchestrator

    try:
        return run_orchestrator(req.query)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent runtime error: {e}")

