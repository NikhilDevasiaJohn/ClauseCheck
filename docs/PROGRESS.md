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

- 2026-12-14: **Cloud switched GCP → AWS** (GCP access lost; AWS $100 credits / 183 days). ADR 0001 accepted: Lambda first, ECS Fargate later as a stretch, Bedrock. PR #6.
- 2026-12-14: AWS account safety: root MFA on. The IAM user `nikhil-admin` was deleted because the new free plan blocks IAM-user console login, so root is used in the console (never create root access keys). AWS CLI v2.43.7, profile `clausecheck`, `aws login` (temporary STS creds via `AccountFullAccessRole`, no keys). Region `ap-southeast-2` (the free plan's home region; other regions are denied). Budget `clausecheck-monthly` $15/mo. Declined the AWS MCP setup for the agent.
- 2026-12-14: Started `docs/interview-qa.md` (to be turned into a PDF at the end of the project).

## In progress
- (nothing)

## Next
- Check Bedrock model access in ap-southeast-2.
- First AWS deploy (`feat/first-deploy`): add Lambda Web Adapter to Dockerfile, push to ECR, Lambda from image + Function URL, reserved concurrency cap, `curl /health`, write `docs/runbook-deploy.md`.
- Later: Docker layer caching (install deps before copying `src/`); `docker build` step in CI; pytest `filterwarnings = error`; TestClient as a pytest fixture.
- Stretch (late in the project): the same image on ECS Fargate + ALB with Terraform, record the demo video, `terraform destroy`.

## Where I stopped last time
- 2026-12-11: PR #5 (Dockerfile) merged; on `main`, clean. Read the `/next` brief for the first Cloud Run deploy and discussed GCP costs (≈$0 now; ≈$10–30/mo at full build-out, mostly Cloud SQL). Haven't started the deploy yet.
- Open explain-backs: shell-form vs exec-form `CMD` with `$PORT`; why a `main.py` change re-installs FastAPI in Docker; what uninstalling `httpx` with tests still passing proves.
