# MergeLens

**Release evidence shouldn't just be green. It should match the commit.**

MergeLens is an independent, open-source MVP for pre-release evidence freshness and policy decisions. GitLab CI job results are assessed against a candidate commit and explicit rules. Failed, missing, stale, pending and invalid mandatory checks block the decision. The UI explains why and records a portable release passport.

This repository is not affiliated with GitLab. All demo evidence is synthetic. It does not certify safety or authorize deployment.

![MergeLens demo dashboard](docs/dashboard.png)

## Quick start (local)

Requirements: Python 3.12+, Node 22+ and npm. SQLite is the default, so you do not need PostgreSQL or Docker to try the application.

```bash
# At the repository root
cd frontend
npm ci
npm run build
cd ../backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. API docs: **http://127.0.0.1:8000/docs**. For Windows PowerShell use `.venv\Scripts\Activate.ps1`.

### Local development

Start the API as above, and in another terminal run `cd frontend && npm run dev`. The Vite dev server proxies `/api` to port 8000. Open localhost:5173.

### Docker + PostgreSQL

```bash
docker compose up --build
```

Open http://127.0.0.1:8000. This binds the unauthenticated local instance to loopback only. The database uses a local-only demo password. Never use this configuration as an internet-facing deployment.

## Try the demo

1. Load **Evidence drift**. Four checks verify; security evidence belongs to the previous commit, and migration evidence is missing. Two required checks block release.
2. Inspect a check to compare the entire target and evidence commit IDs.
3. Click **Evaluate release**; the backend stores a snapshot in the database. Export the JSON passport and inspect evaluation history.
4. Choose **Release ready** to load a separate fixture where all six checks verify. Evaluate again.
5. Choose **Failed integration** to see a newer failed attempt block an older green result.
6. Open **Release policy**, change a job name or freshness window, and re-evaluate. Invalid or duplicate policies are rejected.

The digest is SHA-256 of canonical JSON excluding the digest field itself. It is **not a signature** and cannot establish original provenance or resist an attacker who recomputes it. Verify a downloaded passport:

```bash
cd backend
python verify_passport.py /path/to/mergelens-passport-e72fc91.json
```

## Optional live GitLab.com import

Tested with mocked GitLab API responses, not a live GitLab account. This feature is disabled by default. Enable only on a trusted local instance; never expose a token-backed app to the public.

```bash
cd backend
export ENABLE_GITLAB_IMPORT=true
# Optional: for a private repo, restrict to exactly one project.
export GITLAB_PROJECT="your-namespace/your-project"
# Set GITLAB_TOKEN in your shell/secret manager with the minimum read API permission.
# Do not paste it into the UI or commit it.
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Then open GitLab integration, enter the project path or numeric ID and branch, and import. MergeLens reads the branch SHA and up to five most recent branch pipelines, then loads job results (up to 99 per pipeline; if the limit is reached import refuses rather than silently truncating jobs). Adjust rules to the exact names in your CI config; default demo rules probably will not match your repository.

GitLab REST API references: [Branches](https://docs.gitlab.com/api/branches/), [Pipelines](https://docs.gitlab.com/api/pipelines/), [Jobs](https://docs.gitlab.com/api/jobs/). GitLab already provides [release evidence](https://docs.gitlab.com/user/project/releases/release_evidence/); the proposed differentiation is pre-release freshness and exact-commit policy review.

## Architecture

```mermaid
flowchart LR
  U[React / TypeScript UI] -->|JSON API| A[FastAPI]
  G[GitLab.com REST API] -->|Optional read-only import| A
  D[Synthetic fixtures] --> A
  A --> E[Deterministic policy engine]
  E --> P[Release passport + SHA-256]
  P --> S[(SQLite or PostgreSQL)]
  P --> U
```

- React + TypeScript + Vite, Lucide icons and responsive CSS
- FastAPI / Pydantic validation and SQLAlchemy
- SQLite local mode; PostgreSQL via Docker Compose
- GitLab CI build and backend-test jobs

## API

| Method | Route | Purpose |
|---|---|---|
| GET | /api/health | API health |
| GET | /api/scenarios | Fixture descriptions |
| GET | /api/scenarios/{name} | Fixture + preview |
| POST | /api/evaluate | Validate, evaluate and save snapshot |
| GET | /api/history | 30 most recent snapshots |
| GET | /api/history/{id} | Fetch saved passport |
| GET | /api/meta | Import availability |
| POST | /api/import/gitlab | Bounded read-only GitLab import (opt-in) |

## Test

```bash
cd backend
python -m unittest discover -s tests -v
cd ../frontend
npm ci
npm run build
```

Optional browser smoke test: install Playwright and a Chromium browser, start the app, then run `python tests/browser_smoke.py` from the repository root.

Tests cover exact-commit matching, stale age, missing evidence, latest retry, failed checks, optional rules, malformed policy, digest verification, API persistence, and mocked GitLab integration. See [engineering decisions](docs/architecture.md), [product brief](docs/product-brief.md), [security notes](docs/security.md) and [public launch guide](docs/launch.md).

## Limitations

- Not yet authenticated or multi-tenant. History is shared by all clients of an instance.
- The import uses a bounded recent pipeline window, not a complete audit history. Job-name/status checks do not verify artifact contents, dependencies, scan coverage, deployment environments, or every possible pipeline topology.
- Historical results are snapshots, not assertions about the current state of the branch. Re-import when the branch changes.
- Evidence submitted to the API is caller-supplied. A SHA-256 digest is not a cryptographic attestation.
- No automated merge/deployment gates, webhook ingestion, production observability, migration framework, or LLM explanation layer in v0.1.
- PostgreSQL and Docker Compose configuration supplied; validate those together in your own Docker environment.
- This MVP was created with AI assistance. Review every technical decision, run the tests, validate with real users and iterate before presenting it as personal engineering work.

## License

MIT — see LICENSE.
