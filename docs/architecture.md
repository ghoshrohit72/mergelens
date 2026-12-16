# Architecture decisions

## ADR-001: Deterministic policy before AI
Accepted. Hard blocking rules are evaluated in pure Python, allowing deterministic tests. Generative explanations are deferred. A model should never change the verdict or invent evidence.

## ADR-002: Candidate SHA as identity
Accepted. A rule matches an exact CI job name, then prefers jobs from the exact candidate SHA. Highest job ID on that SHA is treated as latest attempt; non-success and expired evidence blocks. Jobs from other commits are stale, not transferable. This is deliberately conservative and may false-block legitimate reuse across unchanged components; an eventual extension needs explicit, verifiable provenance relationships.

## ADR-003: Portable passport, not signature
Accepted. Canonical JSON includes inputs, policy, decision, evaluation timestamp and reasons. SHA-256 supports integrity checks against a trusted digest only. Production provenance requires signed attestations, protected storage and independent verification.

## ADR-004: Storage
Accepted. SQLAlchemy Core enables SQLite for frictionless local development and PostgreSQL for a multi-process service. The v0.1 database table is created at startup; schema migrations and retention are follow-up work.

## ADR-005: Deployment and integration
Accepted. A multi-stage Dockerfile serves the compiled React app from FastAPI for same-origin API access. Fixed-host GitLab.com and GitHub.com bounded reads avoid arbitrary URL fetching. Token-backed requests must be limited to a configured project. Public internet deployment requires authentication, authorization, secure rate limits, quotas, TLS, token isolation and operational monitoring.

## System boundary
MergeLens evaluates submitted CI evidence. No deployment side effects. It must not be represented as a security scanner, signing service or compliance certification. Import lacks complete audit coverage by design.

## Data model
Evaluation input: project, ref, target commit, evidence source, rules, evidence.
Rule: job name, display label, required flag, age window.
Evidence: job attempt ID, result, commit SHA, collected timestamp, pipeline and optional source URL.
Passport: immutable-by-convention serialized snapshot, decision, counts, per-rule explanations, integrity digest.
Storage: ID, evaluated time, passport JSON.

## ADR-006: GitHub Actions provider
Accepted. The selected branch head and selected push workflow form the GitHub evaluation boundary. Import up to five recent runs, keep the newest run for each SHA and fetch the observed latest retry attempt explicitly. Refuse incomplete job pages, inconsistent SHA/run provenance, ambiguous job names, or observed branch/run movement. GitHub workflow IDs and attempt numbers supplement the existing pipeline/job evidence fields. The initial required policy is explicit (Backend Tests and Frontend Build), not derived from successful jobs; users must adapt it for other workflows. Re-import resets the starter policy and evaluates a fresh snapshot. No model decides the release.
