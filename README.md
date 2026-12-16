# MergeLens

**Release evidence shouldn't just be green. It should match the commit.**

MergeLens is an independent, open-source MVP for pre-release evidence freshness and policy decisions. GitHub Actions and GitLab CI job results are assessed against a candidate commit and explicit rules. Failed, missing, stale, pending and invalid mandatory checks block the decision. The UI explains why and records a portable release passport.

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

## Optional live GitHub.com import

GitHub import is opt-in and read-only. It supports public repositories without credentials, or a single configured private repository on a trusted local instance. No ChatGPT connection is required to run the application.

From the repository root, start the backend with GitHub import enabled:

```bash
cd backend
source .venv/bin/activate
export ENABLE_GITHUB_IMPORT=true
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In the app, select **Repository integration → GitHub Actions**. To try this repository:

| Field | Value |
|---|---|
| Repository | https://github.com/ghoshrohit72/mergelens |
| Branch | main |
| Workflow filename or ID | ci.yml |

Click **Import evidence**, inspect the exact commit and job results, review the starter required policy, then select **Evaluate release** to save the passport. The default GitHub policy requires `Backend Tests` and `Frontend Build` within 24 hours, matching this repository's workflow. For a different workflow, edit the rules to the exact displayed CI job names in **Release policy**. A missing required job must remain blocking; no policy is inferred from jobs that merely happen to succeed.

The equivalent API request is:

```bash
curl -X POST http://127.0.0.1:8000/api/import/github \
  -H 'Content-Type: application/json' \
  -d '{"project":"ghoshrohit72/mergelens","branch":"main","workflow":"ci.yml"}'
```

For private repository use, set `MERGELENS_GITHUB_REPOSITORY=owner/repo` and `MERGELENS_GITHUB_TOKEN` in a trusted server environment, using a fine-grained token for that repository with **Contents: read** and **Actions: read**. Never paste the token into the UI or commit it. An allowlist, if set, restricts public imports too. The Docker Compose instance also accepts these opt-in environment variables; keep it bound to localhost.

**Import semantics:** MergeLens reads the selected branch head, then up to five recent **push** runs of the selected workflow. It uses only the newest run per SHA and the pinned latest retry attempt of that run. Successful jobs from a previous attempt of the same SHA cannot fill missing checks; a partial rerun may therefore conservatively block. The importer caps each attempt at 100 jobs and refuses incomplete pages, duplicate job names, inconsistent commit/run IDs or a changed branch/run during import. Non-push events (including PR merge refs and workflow_dispatch) are intentionally outside this MVP. Job completion time drives freshness; a successful pipeline older than the configured window is stale. Results are snapshots, so re-import after a push or retry. Re-import restores the starter policy; review it again. There are no deployment or merge side effects.

GitHub documentation: [Branches](https://docs.github.com/en/rest/branches/branches), [Workflow runs](https://docs.github.com/en/rest/actions/workflow-runs), [Workflow jobs](https://docs.github.com/en/rest/actions/workflow-jobs), [API rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api).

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

Then open Repository integration → GitLab CI, enter the project path or numeric ID and branch, and import. MergeLens reads the branch SHA and up to five most recent branch pipelines, then loads job results (up to 99 per pipeline; if the limit is reached import refuses rather than silently truncating jobs). Adjust rules to the exact names in your CI config; default demo rules probably will not match your repository.

GitLab REST API references: [Branches](https://docs.gitlab.com/api/branches/), [Pipelines](https://docs.gitlab.com/api/pipelines/), [Jobs](https://docs.gitlab.com/api/jobs/). GitLab already provides [release evidence](https://docs.gitlab.com/user/project/releases/release_evidence/); the proposed differentiation is pre-release freshness and exact-commit policy review.

## Architecture

```mermaid
flowchart LR
  U[React / TypeScript UI] -->|JSON API| A[FastAPI]
  G[GitLab.com REST API] -->|Optional read-only import| A
  H[GitHub.com Actions REST API] -->|Optional read-only import| A
  D[Synthetic fixtures] --> A
  A --> E[Deterministic policy engine]
  E --> P[Release passport + SHA-256]
  P --> S[(SQLite or PostgreSQL)]
  P --> U
```

- React + TypeScript + Vite, Lucide icons and responsive CSS
- FastAPI / Pydantic validation and SQLAlchemy
- SQLite local mode; PostgreSQL via Docker Compose
- GitHub Actions and GitLab CI build and backend-test jobs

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
| POST | /api/import/github | Bounded read-only GitHub workflow import (opt-in) |

## Test

```bash
cd backend
python -m unittest discover -s tests -v
cd ../frontend
npm ci
npm run build
```

Optional browser smoke test: install Playwright and a Chromium browser, start the app, then run `python tests/browser_smoke.py` from the repository root. With GitHub import enabled, `python tests/github_browser_smoke.py` also exercises a real public repository import through the UI (requires GitHub API connectivity and consumes public API quota; use a disposable local database).

Tests cover exact-commit matching, stale age, missing evidence, latest retry, failed checks, optional rules, malformed policy, digest verification, API persistence, and mocked GitLab and GitHub integrations (including latest retries, rate-limit errors and provenance checks). See [engineering decisions](docs/architecture.md), [product brief](docs/product-brief.md), [security notes](docs/security.md) and [public launch guide](docs/launch.md).

## Limitations

- Not yet authenticated or multi-tenant. History is shared by all clients of an instance.
- Both providers use a bounded recent CI window, not a complete audit history. Job-name/status checks do not verify artifact contents, dependencies, scan coverage, deployment environments, or every possible pipeline topology.
- Historical results are snapshots, not assertions about the current state of the branch. Re-import when the branch changes.
- Evidence submitted to the API is caller-supplied. A SHA-256 digest is not a cryptographic attestation.
- No automated merge/deployment gates, webhook ingestion, production observability, migration framework, or LLM explanation layer in v0.1.
- PostgreSQL and Docker Compose configuration supplied; validate those together in your own Docker environment.
- This MVP was created with AI assistance. Review every technical decision, run the tests, validate with real users and iterate before presenting it as personal engineering work.

GitHub import does not evaluate arbitrary checks from multiple workflows, verify job artifacts or automate deployment; the starter rules must be reviewed against the team's actual release requirements.

## License

MIT — see LICENSE.
