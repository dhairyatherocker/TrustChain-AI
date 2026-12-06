# TrustChain AI
### Self-auditing AI decision engine · SNH-AI-05

TrustChain turns a simulated decision into an inspectable evidence graph, a reproducible reasoning path, a confidence breakdown, a policy verdict and a tamper-evident record. Later outcomes feed an attribution and calibration loop. **Research prototype; never use this to decide actual loans.**

## Run on Windows (recommended)

1. Install Python 3.11 or 3.12 from python.org and enable its PATH option.
2. Extract the ZIP, open the `TrustChain_AI` folder, and double-click `start_windows.bat`.
3. Leave the terminal open. Visit **http://127.0.0.1:8000** in your browser. API documentation: http://127.0.0.1:8000/docs.

Manual setup (PowerShell, inside the extracted folder):

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

macOS/Linux:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

Docker alternative: `docker compose up --build` (Docker must already be installed). Dependency installation requires internet; once installed, the application and all demo features run offline. No API key, Node/npm build or separate frontend server is needed. Docker and Windows startup are supplied but were not executed in the build environment.

## Three commands worth remembering

```bash
python -m pytest -q          # automated tests
python -m scripts.run_demo  # terminal demonstration and sample trace
python -m scripts.evaluate  # fresh 6 x 100 experiment, writes docs/evaluation.json
```

The server starts with an empty audit ledger, a deterministic logistic model trained locally on 1,500 of 2,000 generated historical examples (500 reserved for validation) and prior source reliabilities. Click a case to create the first trace. SQLite data persists across restarts; use the Learning Lab reset for a clean demo. The evaluation command uses an isolated in-memory database and does not modify the live ledger.

## Walkthrough

- **Decision explorer:** clean approval, conflicting income and missing verification, hard policy override, stale report, broker error, missing document; custom synthetic JSON input; exact model contributions; policy outcomes; confidence factors; provenance; reveal outcomes.
- **Evidence graph:** claim/source/document/policy/decision/outcome nodes, conflict edges, click to inspect node metadata.
- **Audit ledger:** persistent SHA-256 linked traces, JSON export, verification against a stored head/count, safe tamper demonstration on a copy.
- **Learning lab:** run six rounds, compare a naive baseline, plot calibration and source trust, inspect measured metrics and reset.

## Architecture

```mermaid
flowchart TD
  UI[Browser dashboard] --> API[FastAPI REST API]
  API --> DB[(SQLite repository)]
  API --> E[Normalize evidence and resolve conflicts]
  E --> G[NetworkX evidence graph]
  E --> M[Logistic regression and YAML policies]
  M --> C[Four-factor confidence and verdict]
  G --> T[Machine-readable trace]
  C --> T
  T --> H[SHA-256 linked audit ledger]
  H --> DB
  API --> O[Outcome and verified claims]
  O --> A[Ablation and error attribution]
  A --> L[Beta source updates and Platt calibration]
  L --> DB
  DB --> E
```

| Folder/file | Purpose |
|---|---|
| `app/schemas.py` | Pydantic validation of synthetic application, evidence and outcome |
| `app/data.py` | Deterministic latent data, injected faults, hero cases |
| `app/model.py` | Standardized logistic regression, exact log-odds contributions, Platt refit |
| `app/engine.py` | Claim normalization, five conflict types, resolution, missing slots, policy, confidence, graph |
| `app/audit.py` | Canonical JSON hashing and verification |
| `app/feedback.py` | Leave-one-out, alternative conflict resolution, taxonomy and metrics |
| `app/repository.py` | SQLite persistence, transactional state, feedback, holdout experiment |
| `app/main.py` | REST endpoints and static web delivery |
| `config/` | Sources, policies, required evidence |
| `static/` | Responsive local HTML/CSS/JS dashboard, no CDN |
| `tests/` | Automated regression and end-to-end tests |
| `scripts/` | Reproducible demo and evaluation |
| `docs/` | Technical report, pitch, viva questions, measured results, sample trace |

### Design decisions vs supplied blueprint

The original blueprint is retained in the project as `docs/architecture_blueprint.pdf`. This implementation consolidates the many proposed files into cohesive modules, uses native SQLite rather than SQLAlchemy, and serves a browser dashboard directly from FastAPI rather than Streamlit. Structured JSON evidence is canonicalized and hashed; real document uploads, OCR, free-text LLM extraction, public datasets, deployment, PDF trace export and automatic model retraining are not included. The initial probability map is identity, then Platt calibration refits on the most recent 300 feedback examples. Missing-slot and conflict-weight changes are suggested for human review rather than automatically applied. The model and original YAML rules are not automatically changed. The learning loop uses verified values, not repayment labels alone, to update source trust. The entire project is intentionally a single-process local sandbox, not production lending software. See the report for evidence and limitations.

## REST API

Open `/docs` for executable OpenAPI requests. Routes include `/api/health`, `/api/applications`, `/api/applications/{id}/evidence`, `/api/decisions/{app_id}`, `/api/decisions/{id}/trace`, `/graph`, `/explain`, `/api/outcomes`, `/api/feedback/process`, `/api/sources`, `/api/metrics/calibration`, `/api/metrics/learning`, `/api/audit/log`, `/api/audit/verify`, `/api/audit/tamper-demo`, `/api/simulate/run`, `/api/demo/{case}` and `/api/admin/reset`.

Example: `POST /api/demo/conflict` with `{}` returns a sealed trace and a separate simulated outcome payload. POST the outcome to `/api/outcomes` only after inspecting the trace. Then POST `/api/feedback/process`. Decision IDs are random; synthetic examples and probabilities are seed-reproducible. Timestamps and hashes are intentionally not identical across runs.

## Important limitations

This is a synthetic-only research demo, not a validated credit decision product. Do not enter real personal information. The rule thresholds are illustrative and not legal/regulatory requirements. Authentication, encryption, access controls, external signatures/anchoring, fairness evaluation, real data connectors and multi-worker coordination are needed for production. A local administrator able to replace both all traces and the stored audit head can rewrite the chain. Confidence is an evidence-quality-adjusted heuristic, **not** a calibrated probability of the policy verdict being correct. Actual probabilities and confidence are separate. Results vary with random seeds; test targets are not guaranteed. See `docs/TECHNICAL_REPORT.md`.
