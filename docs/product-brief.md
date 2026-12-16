# Product brief — MergeLens v0.1

## Problem hypothesis
A release owner can see successful pipeline jobs without quickly knowing which checks correspond to a specific candidate SHA. We hypothesize that comparing candidate SHA, latest job attempt, result, freshness window and required policy in one traceable view reduces decision ambiguity.

## Target users
Platform engineers, release managers and engineering leads managing a release across CI stages.

## Outcome
A user can evaluate a candidate against an explicit policy, explain each block, compare a corrected candidate and save a reproducible evidence snapshot.

## Acceptance criteria
- A passing check from a different SHA cannot verify a required rule.
- Missing, failed, pending, invalid or over-age required evidence blocks.
- A later pending retry must not be concealed by an earlier successful job.
- Optional failed checks are visible without blocking.
- Every decision exposes a human-readable reason, source job if available and target commit.
- Passport snapshots are saved and exportable as JSON, with a documented integrity digest.
- The demo can be used without credentials.

## Discovery (not yet performed)
Interview three release owners: What evidence do you check before release? When did a green pipeline mislead you? How do retries, selective tests and expired results affect confidence? What existing GitLab capability already solves your problem? Observe real workflows with permission. Do not claim market demand or uniqueness until validated.

## Success measures to collect
Time to identify a missing/stale check; correct release decision in seeded scenarios; number of false blocks caused by valid reusable evidence; feedback on whether the passport is actionable.

## Initial roadmap
v0.1: deterministic validation, local demo and read-only import.
v0.2: authenticate, isolate tenants, support project-specific job mapping and safe snapshot retention.
v0.3: pagination, webhook idempotency, artifact digest validation and signed attestations.
v0.4: optional evidence-grounded AI explanation and a documented human-review workflow; never let a model authorize a release.
