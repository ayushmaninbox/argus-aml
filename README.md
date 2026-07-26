# Argus AML — AI-Powered Suspicious Activity Detection

An agentic system for Anti-Money Laundering (AML) compliance. Instead of running
a fixed pipeline, **Argus** parses a natural-language query, works out what the
user actually wants, and dynamically builds an execution plan — invoking only the
tools needed to answer that specific question.

---

## Problem Statement

### AI-Powered Suspicious Activity Detection

**Business Summary:**

Financial institutions globally are mandated by regulatory bodies (FinCEN, FATF,
local authorities) to implement robust Anti-Money Laundering (AML) compliance
programs. However, traditional rule-based systems generate excessive false
positives, overwhelming compliance teams and increasing operational costs.
Meanwhile, sophisticated money laundering techniques—including structuring,
smurfing, and layering evade conventional detection methods.

The challenge is to build an intelligent, autonomous agent that can learn from
transaction patterns, identify suspicious behaviours, and provide explainable risk
assessments with actionable escalation recommendations. Such an agent would reduce
false positives, improve detection accuracy, and enable compliance teams to focus
on genuine threats rather than manual rule tuning.

**Objective:**

Participants are required to design and implement an AI-powered agent that:

- Performs automated exploratory data analysis (EDA) on transaction and customer data to understand baseline behavior
- Detects anomalous transaction patterns indicative of money laundering (example – structuring/smurfing)
- Applies anomaly detection (e.g., any ML-based approach, rule based or Hybrid)
- Generates a risk score or flag per transaction/customer
- Provides a explanation for why a transaction is flagged as suspicious
- Recommends a basic escalation action (monitor / flag for review / report)

**Requirements:**

Participants must build an agent-driven system and showcase an implementation with
regards to the objective:

The agent must accept a user instruction or query (e.g., "Analyse this dataset for
suspicious activity" or "Flag high-risk customers") and autonomously orchestrate
calls to internal components/tools to complete the task.

**Minimum Functional Requirements**

The agent must not follow a fixed sequential pipeline. Instead, it must parse the
user's natural language query, extract intent, filters, entities, and pattern
types, and dynamically construct an execution plan — invoking only the tools
necessary to answer that specific query. The examples below illustrate the expected
adaptive behaviour:

| User Query | Expected Agent Behaviour |
|------------|--------------------------|
| "Find structuring patterns in the last 30 days" | Apply time filter first; invoke only structuring-focused feature engineering and anomaly detection; skip full EDA |
| "Which customers made 10+ transactions under $10,000?" | Run aggregation and threshold rule directly; ML anomaly detection is not required |
| "Is customer ID 4521 suspicious?" | Perform single-entity lookup; explain existing flags or compute risk on-demand for that customer only |

With that in mind, the agent must be capable of the following — invoked selectively
based on query intent:

- Extract intent, filters (date range, segment, country, transaction type), and target AML pattern
- Build a dynamic execution plan that decides which tools to call, in what order, and on which subset; not every query needs every tool
- Load the dataset and apply only the preprocessing relevant to the query
- Run EDA selectively when broad exploration is needed; skip it for targeted or single-entity queries
- Create AML features on demand, such as transaction frequency, rolling sums, amount deviation, velocity, and rapid cash-out patterns
- Run anomaly or suspicious-pattern detection using ML, statistical, or rule-based methods on the filtered data
- Classify results as low, medium, or high-risk using context-appropriate thresholds
- Generate a human-readable explanation for each flag, tied to the query
- Recommend the next action: monitor, review, or report
- Return results in a structured format that is easy for a judge to inspect, including what the agent decided and why

**Expected Agent Architecture**

The solution should clearly show an agentic flow where the agent coordinates the
following capabilities:

- **EDA Tool:** Performs exploratory data analysis, profiling, and visualization
- **Feature Engineering Tool:** Creates model-ready or rule-ready AML features
- **Anomaly Detection Tool:** Scores suspicious transactions or customers using ML, statistical methods, rules, or a hybrid approach
- **Risk Classification Tool:** Converts scores/signals into risk categories based on model output and/or business logic
- **Explanation Component / Rule Layer:** Generates concise natural language reasons for flags

**Recommended Output from the Agent**

- A query-aware execution summary showing the user request, the filters/entities detected, and the tools the agent decided to invoke
- Top suspicious transactions or customers returned by the selected analysis path
- Risk level for each flagged item
- Explanation for each flag, tied to the original query intent and detected AML pattern
- Suggested escalation action such as monitor / review / report
- Supporting charts, tables, or metrics for reviewer confidence

---

## Dataset

**IBM Transactions for Anti-Money Laundering (AML)**
🔗 https://www.kaggle.com/datasets/ealtman2019/ibm-transactions-for-anti-money-laundering-aml

A large, synthetic-but-realistic dataset of financial transactions between accounts,
with ground-truth laundering labels, timestamps, currencies, and payment formats.

> **Note on filters:** the dataset has no country/segment columns, so those filter
> types from the problem statement are mapped to what the data actually contains —
> banks, currencies, and payment formats.

### File & Size

| File | Rows | Laundering rows | Base rate |
|------|-----:|---------:|-----------:|
| `HI-Small_Trans.csv` (~326 MB) | 3,466,769 | 3,377 | 0.097 % |

### Schema (raw → normalised)

The loader (`backend/app/data/loader.py`) reads the CSV and applies the following
column mapping, type casts, and cleaning:

| Raw CSV column | Normalised name | Dtype | Notes |
|---|---|---|---|
| `Timestamp` | `timestamp` | `datetime64[ns]` | Parsed from `YYYY/MM/DD HH:MM` |
| `From Bank` | `from_bank` | `str` | Numeric bank code, kept as string |
| `Account` | `from_account` | `str` | First `Account` column |
| `To Bank` | `to_bank` | `str` | Numeric bank code, kept as string |
| `Account.1` | `to_account` | `str` | Pandas auto-renamed duplicate |
| `Amount Received` | `amount_received` | `float64` | |
| `Receiving Currency` | `receiving_currency` | `category` | 15 distinct currencies |
| `Amount Paid` | `amount_paid` | `float64` | |
| `Payment Currency` | `payment_currency` | `category` | 15 distinct currencies |
| `Payment Format` | `payment_format` | `category` | Reinvestment, Cheque, Credit Card, ACH, Cash, Wire, Bitcoin |
| `Is Laundering` | `is_laundering` | `int8` | Ground-truth label: 0 or 1 |

**Cleaning steps:** rows with both `amount_received` and `amount_paid` null are
dropped; the result is sorted chronologically and cached in memory (read once per
process).

### Sampling strategy

The full 3.47 M-row dataset is too large for real-time interactive analysis.
`sample_data()` produces a deterministic stratified sample:

- **All 3,377 laundering rows** are kept (100 % recall on ground truth).
- **33,770 normal rows** are sampled (10× the laundering count).
- Total sample: **~37,147 rows** with a ~9.1 % laundering base rate.
- Random seed: `42` — same input always produces the same output.

The ratio is configurable via `normal_ratio` (default `10`) and `seed` (default
`42`). To reproduce:

```python
from app.data import load_data, sample_data
df = load_data()           # reads + caches the full CSV
sampled = sample_data(df)  # 37 K deterministic sample
```

---

## Getting Started

### Prerequisites

| Tool | Version | Notes |
|------|---------|-------|
| Python | 3.12+ | `brew install python@3.12` on macOS |
| Node.js | 20.9+ | for the Next.js 16 frontend |
| npm | 10+ | ships with Node |

### 1. Clone the repository

```bash
git clone https://github.com/ayushmaninbox/argus-aml.git
cd argus-aml
```

### 2. Get the dataset

The dataset is automatically downloaded on first access via **`kagglehub`** directly from the [IBM AML dataset on Kaggle](https://www.kaggle.com/datasets/ealtman2019/ibm-transactions-for-anti-money-laundering-aml). 

No manual download or file placement is required! The downloaded dataset files are cached locally on your machine at `~/.cache/kagglehub`. If you ever need to override the dataset paths to point to your own local files, you can define `DATA_PATH_OVERRIDE` and `ACCOUNTS_PATH_OVERRIDE` in `backend/.env`.

### 3. Backend (FastAPI)

```bash
cd backend

# create a virtual environment and install dependencies
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt

# configure environment
cp .env.example .env        # then edit: add your OPENROUTER_API_KEY

# run the API (port 8000)
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Verify: `curl http://localhost:8000/health` →
`{"status":"ok","service":"argus-aml", ... "dataset_present":true}`

### 4. Frontend (Next.js)

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000** — the status pill in the header turns green
("API online") once the backend is running.

### Environment variables

| Variable | Where | Required | Default | Purpose |
|----------|-------|----------|---------|---------|
| `OPENROUTER_API_KEY` | `backend/.env` | for agent endpoints | — | LLM calls (intent parsing + synthesis) |
| `OPENROUTER_MODEL` | `backend/.env` | no | `google/gemini-2.5-flash` | LLM model id |
| `DATABASE_URL` | `backend/.env` | no | `sqlite:///backend/argus.db` | Audit store; point at Postgres in production — no code change |
| `DATA_PATH` | `backend/.env` | no | `backend/data/HI-Small_Trans.csv` | Dataset location |
| `NEXT_PUBLIC_API_URL` | `frontend/.env.local` | no | `http://localhost:8000` | Backend URL used by the UI |

`backend/.env.local` is also read and overrides `backend/.env` — both are gitignored.

### Troubleshooting

- **Status pill stays red / "API offline"** — the backend isn't running, or
  something else is occupying port 8000 (`lsof -i :8000` to check). Either stop
  the other process or run uvicorn on another port and set
  `NEXT_PUBLIC_API_URL=http://localhost:<port>` in `frontend/.env.local`.
- **`dataset_present: false` in `/health`** — the CSV isn't at
  `backend/data/HI-Small_Trans.csv`; fix the location or set `DATA_PATH`.

---

## Status

- ✅ Phase 0 — repo, analyst-workbench UI (Next.js), FastAPI skeleton with `/health`
- ✅ Phase 1 — data layer: loader + behaviour-preserving sampler (parquet-cached),
  pydantic schemas, SQLAlchemy audit store, `/dataset/info`, tests
- ✅ Phase 2 — tool layer (1:1 with the required agent architecture):
  `filters` · `eda` · `features` (20 account-level AML features) ·
  `detectors` (structuring/smurfing/layering/rapid-cash-out/velocity rules +
  Isolation Forest) · `risk` (fusion → low/med/high + monitor/review/report) ·
  `explain` (typology-tied plain-English reasons). 16 tests passing; full
  pipeline runs on the 2.46M-row sample in ~9s
- 🚧 Next — agent orchestrator (intent → dynamic plan → execution trace), UI wiring

## Tech Stack

- **Backend:** Python 3.12 · FastAPI · pandas · scikit-learn · SQLAlchemy
- **Frontend:** Next.js 16 · React 19 · Tailwind CSS v4
- **Detection:** Hybrid (deterministic AML typology rules + Isolation Forest)
- **Agent reasoning:** Gemini 2.5 Flash via OpenRouter (routes & explains; never decides flags)