# ClauseCheck progress

## Current phase
Phase 1 (weeks 1-2): Baseline RAG, deployed on day one
Gate: a live URL answers policy questions with page citations.

## Done
- 2026-12-10: Conda env `clausecheck` (Python 3.13), GitHub remote, `protect-main` ruleset (PR required, no force push/delete).
- 2026-12-10: Repo skeleton — pyproject (hatchling, dynamic version), src layout, ruff, pytest smoke test, .gitignore. PR #1 merged.

## In progress
- CI: GitHub Actions running ruff + pytest on every PR (`feat/ci`).

## Next
- Make CI a required status check in the `protect-main` ruleset.
- FastAPI app with `/health`, Dockerfile, first Cloud Run deploy ("deployed on day one").

## Where I stopped last time
- (filled in by /wrap)
