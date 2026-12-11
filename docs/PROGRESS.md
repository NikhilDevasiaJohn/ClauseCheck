# ClauseCheck progress

## Current phase
Phase 1 (weeks 1-2): Baseline RAG, deployed on day one
Gate: a live URL answers policy questions with page citations.

## Done
- 2026-12-10: Conda env `clausecheck` (Python 3.13), GitHub remote, `protect-main` ruleset (PR required, no force push/delete).
- 2026-12-10: Repo skeleton — pyproject (hatchling, dynamic version), src layout, ruff, pytest smoke test, .gitignore. PR #1 merged.

- 2026-12-11: CI — GitHub Actions `lint-and-test` (ruff + pytest), read-only token, negative test done, required check on `main`. PR #2 squash-merged.

- 2026-12-11: FastAPI app (`clausecheck.api.main:app`) with `GET /health` returning status + version; TestClient test. PR #3 squash-merged.

## In progress
- Swap test dependency `httpx` → `httpx2` to clear Starlette deprecation warning; prove with `pytest -W error` (`chore/httpx2`).

## Next
- Dockerfile (python:3.13-slim, uvicorn on `$PORT`).
- First Cloud Run deploy ("deployed on day one").

## Where I stopped last time
- (filled in by /wrap)
