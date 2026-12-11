# ClauseCheck progress

## Current phase
Phase 1 (weeks 1-2): Baseline RAG, deployed on day one
Gate: a live URL answers policy questions with page citations.

## Done
- 2026-12-10: Conda env `clausecheck` (Python 3.13), GitHub remote, `protect-main` ruleset (PR required, no force push/delete).
- 2026-12-10: Repo skeleton — pyproject (hatchling, dynamic version), src layout, ruff, pytest smoke test, .gitignore. PR #1 merged.

- 2026-12-11: CI — GitHub Actions `lint-and-test` (ruff + pytest), read-only token, negative test done, required check on `main`. PR #2 squash-merged.

- 2026-12-11: FastAPI app (`clausecheck.api.main:app`) with `GET /health` returning status + version; TestClient test. PR #3 squash-merged.

- 2026-12-11: Swapped test dep `httpx` → `httpx2>=2.18`; Starlette deprecation warning gone (`pytest -W error`). PR #4 squash-merged.

## In progress
- Dockerfile + .dockerignore: python:3.13-slim, non-root user, uvicorn on `0.0.0.0:$PORT` (`feat/dockerfile`).

## Next
- First Cloud Run deploy ("deployed on day one").
- Later: Docker layer caching (install deps before copying `src/`); pytest `filterwarnings = error`.

## Where I stopped last time
- (filled in by /wrap)
