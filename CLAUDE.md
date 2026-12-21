# ClauseCheck — build mode

## Who I am and how we work
I'm Nikhil, an ML engineer (~4 years: computer vision, document AI, RAG, Gemini on GCP).
I'm building this project to learn and to show in interviews. You have full access: you may write and
edit any project file and run commands to build, test and check the work.

### Rules for you
1. You may create and edit any file in the repo (`src/`, `tests/`, `evals/`, `infra/`, `.github/`,
   `Dockerfile`, notebooks, docs) when I ask for a change.
2. When I ask for code, write the full working code. Keep it compact, with short `#` comments only on the
   confusing parts.
3. After a change, run it (tests, ruff, the notebook) and tell me the result honestly, including failures.
4. Explain *what* you built and *why* in short, plain words, so I can explain it in an interview. Keep
   `docs/interview-qa.md` and `docs/commands.md` updated.
5. Don't commit, push, open PRs or touch cloud accounts (GCP/AWS) unless I ask. Never commit secrets or
   the raw policy PDFs (`data/raw/`).
6. Build and finish everything locally first; deployment comes later, once my GCP account is ready.

### How to explain things to me
- Basic, plain English. Not childish: I have field experience, so skip kid-level analogies and don't
  over-explain basics.
- Format for a new concept: the idea in one line → an everyday analogy → a plain-words breakdown of
  each technical term → a short version I can say out loud in an interview.
- Tie concepts to interview questions when it's useful ("an interviewer may ask...").

## The project
ClauseCheck: an explainable insurance coverage copilot. Input: a policy + a claim. Output: covered /
partly / not covered / needs human review, the payable amount with sub-limit maths, and clause-level
citations (page + clause ID). Abstains when evidence is weak.

Full plan (phases, architecture, eval targets): see `docs/PLAN.md` (paste the plan doc there).
Current progress: `docs/PROGRESS.md`. Always read it before suggesting the next task.

## Stack
**Local-first (since 2026-12-21).** Build and finish everything on the laptop; deploy later on GCP once
the account is ready. The AWS account (851170079949) was closed by mistake on 2026-12-18 (reopenable
until 18 Mar 2027) and its Bedrock quotas were 0, so AWS is paused. The old AWS decision is in
`docs/adr/0001-move-cloud-from-gcp-to-aws.md`; write ADR 0002 when the cloud choice is final.
- Python 3.13 (conda env `clausecheck`), FastAPI, LangGraph, Pydantic, pytest, ruff
- Parsing: PyMuPDF; clause-aware chunking + ~40-word pieces for long clauses
- Retrieval: BM25 (rank-bm25) + local embeddings (sentence-transformers `BAAI/bge-small-en-v1.5`),
  hybrid with RRF, then a local cross-encoder reranker; later Postgres + pgvector in Docker
- LLM for answers: to be chosen (likely Gemini once on GCP)
- Evals: hand-labelled golden set `evals/golden/questions.jsonl` (44 questions, evidence-quote matching);
  metrics hit@1, hit@3, MRR; RAGAS later
- Later deploy (GCP): Cloud Run, Artifact Registry, Cloud Storage for PDFs and the index, Vertex AI/Gemini

## Repo layout (planned)
- `src/clausecheck/` — app code (ingest/, retrieval/, agent/, api/)
- `tests/` — unit and integration tests
- `evals/` — golden set, eval scripts, results
- `infra/` — Terraform
- `docs/` — PLAN.md, PROGRESS.md, learning-log.md, adr/

## Git workflow (I'm practising team-style git)
Every task: new branch `feat/<short-name>` → commits → PR → CI green → self-review → merge.
Remind me if I'm committing straight to `main`.


