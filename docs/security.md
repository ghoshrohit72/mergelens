# Security and operational considerations

This is a trusted-local-user MVP. Do **not** deploy the API directly to the public internet. It has no login, authorization, user isolation, rate limits, CSRF protections, or retention controls. Anyone with API access can submit evidence and view recent snapshots.

Live import is off by default. When enabled, the server only requests GitLab.com over HTTPS, disallows redirects, limits project input, caps pipeline/jobs imported and requires an exact allowlisted project for token use. A token should have the minimum read-only API scope, be provided through an environment or secret manager and be revoked after use. Do not configure a private token on a shared demo.

GitLab job status alone is not proof that an artifact was scanned or tested. Caller-provided evidence can be fabricated. The hash provides an internal consistency check and is not tamper-proof. Production use requires provenance and attestation verification.

Never use internal employer code, files, secrets, or client data in this public project. Use only independently generated fixtures or repositories you are authorized to access.
