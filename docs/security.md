# Security and operational considerations

This is a trusted-local-user MVP. Do **not** deploy the API directly to the public internet. It has no login, authorization, user isolation, rate limits, CSRF protections, or retention controls. Anyone with API access can submit evidence and view recent snapshots.

Live import is off by default. When enabled, the server only requests the fixed GitLab.com or api.github.com host over HTTPS, disallows redirects, limits project input, caps pipeline/jobs imported and requires an exact allowlisted project/repository for token use. A token should have the minimum read-only API scope, be provided through an environment or secret manager and be revoked after use. Do not configure a private token on a shared demo.

CI job status alone is not proof that an artifact was scanned or tested. Caller-provided evidence can be fabricated. The hash provides an internal consistency check and is not tamper-proof. Production use requires provenance and attestation verification.

Never use internal employer code, files, secrets, or client data in this public project. Use only independently generated fixtures or repositories you are authorized to access.

GitHub import pins a selected push workflow and the observed latest attempt. It rejects inconsistent SHA/run identities, incomplete job pages, ambiguous job names and observed branch/run movement. Keep token-backed instances on a trusted local network; fine-grained GitHub credentials need Actions and Contents read permissions only for the selected repository. API responses and logs do not expose authentication headers. The UI links to verified HTTPS GitHub.com or GitLab.com job URLs. Explicit policy, not all-successful-jobs inference, guards against missing evidence. A partial rerun may deliberately block because earlier attempt results are not reused.
