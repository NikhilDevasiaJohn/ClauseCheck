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
- 2026-12-14: Started `docs/interview-qa.md` (to be turned into a PDF at the end of the project) and `docs/commands.md` (every command, with flag explanations).
- 2026-12-14: Lambda Web Adapter 0.9.1 added to the Dockerfile (readiness path `/health`); installed `docker-buildx`; image built for `linux/amd64` with `--provenance=false`; ECR repo `clausecheck-api` (scan on push); image `3799984` pushed (57 MB compressed). PR #8 (squash title was the branch name, a lesson).
- 2026-12-14: **🎉 Live on AWS.** IAM role `clausecheck-api-lambda-role` (trust policy in `infra/`, only `AWSLambdaBasicExecutionRole`); Lambda `clausecheck-api` (image, x86_64, 1024 MB, 30 s); public Function URL with both permissions scoped to the URL; log retention 14 days. `/health` returns 200. Cold start ≈ 5.2 s (init 4.2 s, billed), warm ≈ 0.56 s. Account concurrency limit is 10, so reserved concurrency isn't possible.
  URL: https://aj3tttpjdvagilsp2el67yz5jm0lwbrr.lambda-url.ap-southeast-2.on.aws/health
- 2026-12-18: AWS account closed by mistake (reopenable until 18 Mar 2027); Bedrock quotas were 0. **2026-12-21: decided to build everything locally first, deploy on GCP later.**
- PR #10: read the policy PDF in a notebook, compared BM25 / vectors / hybrid RRF / pieces / reranker.
- PR #11: moved ingest (`pdf.py`, `chunker.py`, 230 clauses) and retrieval (`pieces.py`, `search.py`, `models.py`) into `src/`, fixed chunking bugs, golden set of 44 questions, `evals/run_retrieval_eval.py` (Hybrid+rerank: hit@1 27, hit@3 37, MRR 0.79).
- `feat/answer`: answer step with GPT (`src/clausecheck/answer/`): structured output, citation check (quote must be inside the clause), abstain. Added `expected_decision` labels to the golden set (labels approved 2026-12-21).

- 2026-12-21: answer eval `evals/run_answer_eval.py`. Baseline 20/34 decision, 30/40 citation, 38/44 abstain. Added `conditions` + Python rule (covered + condition → partly_covered), logged dropped citations, fixed the quote check (brackets, "...", spacing). Now **28/34, 36/40, 42/44**, 1 dropped citation.

- 2026-12-21: temperature 0 (PR #14). Golden cleanup: rewrote q014/q020, relabelled q015/q016 (time window = partly_covered), narrowed `conditions` (not 'up to sum insured', not eligibility rules). Eval: **29/34 decision, 35/40 citation, 41/44 abstain**.

- 2026-12-21: PR #16 out-of-scope: not_covered must cite an exclusion (D or ANNEX-A) → pet/car abstain. Eval 31/34, 35/40, 43/44. Measured a rerank-score cutoff first: it would block 9 real questions, so dropped.

- 2026-12-21: PR #17 claim calculator. `feat/claim-parser`: GPT fills a typed bill, Python checks every number is in the text, calculator computes. Golden claims `evals/golden/claims.jsonl` (11, hand-worked): **11/11 exact payable**.

- 2026-12-22: PR #19 API (`/ask`, `/assess-claim`). `feat/coverage-check`: `/assess-claim` checks coverage first (multi-query search + core cover clause C.I.1 + coverage rule), then calculates. Claim eval **12/12** incl. maternity → not_covered (D.I.18).

- 2026-12-22: PR #20 coverage check before payout (claim eval 12/12). PR #21 red-team eval `evals/run_attack_eval.py` (12 attacks; first run 9/12: fake ₹10 lakh total and 'gloves as medicines' worked) + guardrails: instruction detector `safety.py`, non-payable by item name, hardened parser prompt. Claim eval still 12/12.

## In progress
- `feat/claim-calculator`: `src/clausecheck/claims/calculator.py` (room/ICU caps, proportional deduction, ambulance, cataract, modern treatment, SI cap, 5% co-pay; Decimal; each step cites a clause), 8 hand-worked tests.
- `feat/answer`: commit the eval + fixes, open the PR.

## Next
- Remaining misses: q015/q016/q018 flip to partly_covered (conditions too broad, or relabel?); q014/q020 label ambiguity; q005/q009 cite the definition, not the rule; q007 cumulative bonus sits in `C.II.title` (chunking); q037 baby delivery (retrieval); q043 pet → not_covered.
- Set temperature=0 so runs are comparable.
- Fixes: add waiting-period/exclusion context (cataract missed its 24-month wait); claim input (sum insured + bill) for payable maths; abstain before GPT when rerank scores are low.
- Later (robustness): test a second insurer's Arogya Sanjeevani PDF on the chunker; if it breaks, add a fallback chunker when too few clauses are found, then layout cues or LLM-for-structure (code still copies the text).
- Later (deploy): GCP once the account is ready.

## Where I stopped last time
- 2026-12-21: On `feat/golden-cleanup`, eval 29/34, 35/40, 41/44. Next: abstain on out-of-scope questions (pet, car) before calling GPT.
