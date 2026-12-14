# ClauseCheck plan

> Rewritten 2026-12-14 for AWS (see `docs/adr/0001-move-cloud-from-gcp-to-aws.md`).
> Budget: $100 AWS credits for 183 days (until about mid-June 2027).

## 1. Product
**ClauseCheck** is an explainable insurance coverage copilot.

- **Input:** a policy document (PDF) and a claim (description, amounts, dates).
- **Output:**
  - a decision: `covered` / `partly_covered` / `not_covered` / `needs_human_review`;
  - the payable amount, with the sub-limit, co-pay and deductible maths shown step by step;
  - clause-level citations (page number + clause ID) for every reason given.
- **Abstains** (`needs_human_review`) when the evidence is weak, conflicting or missing.

**Principle:** the LLM reads and reasons; **Python does the maths**. Amounts are never computed by the model.

## 2. Architecture (target)

```
                  ┌───────────── GitHub Actions (CI: ruff, pytest, evals; CD via OIDC) ─────────────┐
                  │                                                                                │
 Client ──HTTPS──► Lambda Function URL ──► FastAPI (Lambda container + Web Adapter)                 │
                                              │                                                    │
                                              ├── LangGraph agent ── Bedrock (LLM, Guardrails)     │
                                              │                                                    │
                                              └── Retrieval: RDS Postgres (pgvector + BM25/FTS)    │
                                                             └── Bedrock Rerank                    │
 Policy PDF ──► S3 ──event──► SQS ──► Ingest Lambda: parse → clause-aware chunk → embed → Postgres ◄┘
 Secrets: SSM Parameter Store · Logs/metrics: CloudWatch · Infra: Terraform · Region: ap-southeast-2
```

## 3. Data
- **Policies:** public sample health insurance policies, e.g. the IRDAI standard product wordings
  (Arogya Sanjeevani, Saral Suraksha Bima), plus 2–3 insurers' publicly posted policy PDFs.
  **No real customer data.** The repo is public.
- **Claims:** synthetic claims written by hand, covering covered, excluded, sub-limited,
  waiting-period and ambiguous cases.
- **Golden set (`evals/golden/`):**
  - Retrieval and Q&A: ~50 questions, each with the correct page and clause ID.
  - Claim decisions: ~30 claims, each with the expected decision, payable amount and the clauses
    that must be cited.
  - Unanswerable: ~15 questions or claims where the correct answer is to abstain.

## 4. Phases

### Phase 1: Baseline RAG, deployed on day one (weeks 1–2)
- [x] Repo, CI, protected `main`, FastAPI `/health`, Dockerfile
- [ ] AWS account safety: MFA, admin user, CLI profile, budget alert
- [ ] First deploy: ECR → Lambda (Web Adapter) → Function URL → `/health`
- [ ] Local Postgres + pgvector in Docker (docker compose)
- [ ] Page-aware PDF parsing (keep the page number on every chunk)
- [ ] Naive chunking + Bedrock embeddings → pgvector
- [ ] `POST /ask`: retrieve top-k → Bedrock LLM → answer with page citations
- [ ] Deploy `/ask` (RDS, or a temporary demo DB)

**Gate:** a live URL answers policy questions with page citations.

### Phase 2: Clause-aware ingestion + hybrid retrieval (weeks 3–4)
- Detect the clause structure (section/clause IDs such as `4.1.3`, exclusion codes) and chunk on clause
  boundaries; store clause ID, title, page and parent section as metadata.
- Hybrid search: pgvector + Postgres full-text (BM25-style), fused with Reciprocal Rank Fusion.
- Rerank the top candidates with Bedrock Rerank.
- Build the retrieval golden set; add a retrieval eval script.

**Gate:** recall@5 ≥ 0.85 and MRR ≥ 0.7 on the golden set; every citation has a clause ID.

### Phase 3: Claim assessment agent (weeks 5–6)
- LangGraph flow: parse the claim → retrieve coverage, exclusions, waiting periods and sub-limits →
  decide per line item → **compute the payable amount in Python** → assemble the cited explanation.
- Pydantic models for the claim, the decision, the calculation steps and the citations; validate the
  LLM's structured output.
- `POST /assess-claim` endpoint.

**Gate:** decision accuracy ≥ 80% on the golden claims; the payable amount is exactly right on ≥ 95%
of claims with a known amount.

### Phase 4: Abstention + safety (week 7)
- Evidence-strength signals (rerank scores, citation coverage, conflicting clauses) → threshold →
  `needs_human_review`, with a stated reason.
- Citation verification: each cited clause must actually contain the supporting text.
- Bedrock Guardrails; treat document text as data (defence against prompt injection in uploaded PDFs).

**Gate:** abstains on ≥ 90% of the unanswerable set; 0 citations that don't support their claim
(verified by the checker).

### Phase 5: Evals + observability (weeks 8–9)
- RAGAS: faithfulness, answer relevancy, context precision and recall.
- An eval job in CI on PRs that touch retrieval or agent code; fail the PR on regression beyond a tolerance.
- Tracing per request (retrieval → rerank → LLM steps), latency and **cost per query**, all logged
  to CloudWatch.

**Gate:** evals run in CI; faithfulness ≥ 0.90; p95 latency and cost per query reported.

### Phase 6: Production hardening + portfolio (weeks 10–12)
- Terraform for all AWS resources; GitHub OIDC → IAM role; deploy on merge to `main`.
- Async ingest: S3 upload → SQS → ingest Lambda, with a dead-letter queue.
- API key auth, a request size limit, reserved-concurrency cap.
- README with an architecture diagram, eval results table, cost breakdown, demo GIF, and ADRs.

**Gate:** `terraform apply` from an empty account reaches a working URL; `terraform destroy` tears it all down.

## 5. Eval targets (summary)

| Metric | Target | Phase |
|---|---|---|
| Retrieval recall@5 | ≥ 0.85 | 2 |
| Retrieval MRR | ≥ 0.70 | 2 |
| Claim decision accuracy | ≥ 80% | 3 |
| Payable amount exact match | ≥ 95% | 3 |
| Abstention recall (unanswerable) | ≥ 90% | 4 |
| Unsupported citations | 0 | 4 |
| RAGAS faithfulness | ≥ 0.90 | 5 |
| p95 latency (`/assess-claim`) | ≤ 15 s | 5 |
| Cost per claim assessed | reported, aim < $0.01 | 5 |

## 6. Budget rules
- AWS Budget alert at $15/month (50/80/100%).
- Scale to zero by default (Lambda, S3, SQS). RDS only when the deployed demo needs it; stop it when idle.
- Develop against local Docker Postgres; cache embeddings; small model by default.
- Lambda reserved concurrency cap; ECR lifecycle (keep 5 images); CloudWatch retention of 14 days.

## 7. Working agreement
- One task = 30–90 min, one branch, one PR, CI green, review, squash-merge.
- Nikhil writes all code; the mentor reviews (see `CLAUDE.md`).
- Decisions that change the architecture get an ADR in `docs/adr/`.
