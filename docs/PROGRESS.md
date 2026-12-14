# ClauseCheck progress

## Current phase
Phase 1 (weeks 1-2): Baseline RAG, deployed on day one
Gate: a live URL answers policy questions with page citations.

## Done
- 2026-12-10: Conda env `clausecheck` (Python 3.13), GitHub remote, `protect-main` ruleset (PR required, no force push/delete).
- 2026-12-10: Repo skeleton: pyproject (hatchling, dynamic version), src layout, ruff, pytest smoke test, .gitignore. PR #1.
- 2026-12-11: CI: GitHub Actions `lint-and-test` (ruff + pytest), read-only token, negative test done, required check on `main`. PR #2.
- 2026-12-11: FastAPI app (`clausecheck.api.main:app`) with `GET /health` returning status + version; TestClient test. PR #3.
- 2026-12-11: Swapped test dep `httpx` → `httpx2>=2.18`; Starlette deprecation warning gone (`pytest -W error`). PR #4.
- 2026-12-11: Dockerfile + .dockerignore: python:3.13-slim, non-root `appuser`, uvicorn on `0.0.0.0:$PORT` (shell-form CMD with exec). Verified on PORT 8080 and 9000, `whoami` = appuser, image 234 MB. PR #5.

## In progress
- (nothing)

## Next
- 2026-12-14: **Cloud switched GCP → AWS** (GCP access lost; AWS $100 credits / 183 days). See `docs/adr/0001-move-cloud-from-gcp-to-aws.md`. Confirm D1 (Lambda + Web Adapter) and D2 (Bedrock).
- AWS account safety setup: MFA on root, IAM admin user/SSO for daily use, AWS CLI v2 profile, AWS Budgets alert ($15/mo), region ap-south-1. Check Bedrock model access early.
- First AWS deploy (`feat/first-deploy`): add Lambda Web Adapter to Dockerfile, push to ECR, Lambda from image + Function URL, reserved concurrency cap, `curl /health`, write `docs/runbook-deploy.md`.
- Later: Docker layer caching (install deps before copying `src/`); `docker build` step in CI; pytest `filterwarnings = error`; TestClient as a pytest fixture.
- Paste the full plan into `docs/PLAN.md`.

## Where I stopped last time
- 2026-12-11: PR #5 (Dockerfile) merged; on `main`, clean. Read the `/next` brief for the first Cloud Run deploy and discussed GCP costs (≈$0 now; ≈$10–30/mo at full build-out, mostly Cloud SQL). Haven't started the deploy yet.
- Open explain-backs: shell-form vs exec-form `CMD` with `$PORT`; why a `main.py` change re-installs FastAPI in Docker; what uninstalling `httpx` with tests still passing proves.
