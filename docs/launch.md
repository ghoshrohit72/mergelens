# Launch guide for Rohit

The prototype is AI-assisted. Before presenting it, understand and modify the code, run it yourself, make design decisions and validate it with real users. Do not say you built or tested something you did not personally do.

## Publish to GitLab (when you are ready)
1. Sign in with your personal account at gitlab.com. Create a blank project named mergelens; confirm the name and MIT licensing, and choose Public if comfortable. Do not initialize a README if importing this source.
2. Extract the repository zip. From its root:

```bash
git init -b main
git add .
git diff --cached --stat
git diff --cached
git commit -m "feat: initial release evidence evaluation MVP"
git remote add origin https://gitlab.com/YOUR_USERNAME/mergelens.git
git push -u origin main
```

Inspect staged files carefully. Ensure no .env, secret, database, node_modules, vendor data, or internal company files. GitLab CI will run provided build/test jobs, subject to runner configuration and quotas. Check actual results. No GitLab account, repository or CI run has been created by this prototype.

3. Create issues for auth, provenance, browser tests in CI, migration framework and user research. Add a release tag only after validating the build and test results.
4. For a public interactive demo, start with synthetic data only. Harden and deploy after reviewing the security notes, or publish a sandboxed demo recording rather than exposing the current API.
5. Record your own 4–5 minute video. Demonstrate the evidence drift scenario; inspect a stale commit; save and export the passport; demonstrate the corrected scenario; then explain deterministic evaluation, tests, limitations and next steps.
6. Ask three developers/release owners to try it and document anonymized feedback. Iterate based on feedback.

## GitLab outreach draft (send only after publishing)

Hi Abhinaba,

Your post about taking a solution from concept to market resonated with me. I'm a Senior Consultant at Deloitte, previously at Oracle, with experience across frontend architecture, APIs, technical planning and containerized delivery.

I'm interested in frontend/full-stack opportunities where I can work on developer tooling. I am developing MergeLens, a project that evaluates release evidence against a candidate commit and checks policy freshness. I used AI assistance and independently reviewed and iterated on the implementation.

Repository: [actual link]
Video walkthrough: [actual link]
Demo: [actual link, if deployed]

I'd appreciate your feedback and the opportunity to discuss relevant roles on your team.

Regards,
Rohit

## Interview preparation
Be ready to explain latest-job ordering, SHA matching, timestamp freshness, the meaning of the digest, optional rules, API design, why AI is not a decision maker, and how you would harden/import real artifacts at scale. Do not claim the repository is unique unless research supports it.
