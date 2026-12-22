# ClauseCheck plan

> Rewritten 2026-12-22. **Local-first:** build and finish everything on the laptop, then deploy on
> GCP once the account is ready. The earlier AWS plan (2026-12-14) is kept in
> `docs/adr/0001-move-cloud-from-gcp-to-aws.md`; the AWS account was closed by mistake on 2026-12-18
> and its Bedrock quotas were 0. ADR 0002 will record the final cloud choice.

## 1. Product
**ClauseCheck** is an explainable insurance coverage copilot.

- **Input:** a policy document (PDF) and a question, or a claim (treatment + bill text + sum insured).
- **Output:**
  - a decision: `covered` / `partly_covered` / `not_covered` / `needs_review`;
  - the payable amount, with the sub-limit, proportional-deduction and co-pay maths shown step by step,
    each step citing a clause;
  - clause-level citations (page + clause ID), each quote verified to be inside the cited clause.
- **Abstains** (`needs_review`) when the evidence is weak, missing or out of scope, or the input
  looks like an attack.

**Principles:**
1. The LLM reads and fills typed forms; **Python decides and does the maths.**
2. **Deterministic workflow, not an agent:** every claim goes through the same auditable steps. Agent
   behaviour is added only where an eval shows the fixed pipeline fails.
3. **Every change is measured** with an eval before and after.

## 2. Architecture

### Now (local)
```
Policy PDF ─► PyMuPDF ─► regex clause chunker (230 clauses, IDs like D.I.18) ─► ~40-word pieces
                                                    │
Question/claim ─► guardrails (instruction detector) │
             ─► hybrid search: BM25 + bge-small embeddings ─► RRF ─► cross-encoder rerank
             ─► GPT-4.1-mini (structured output, temperature 0)
             ─► Python: citation check, decision rules, claim parser number check, calculator (Decimal)
             ─► FastAPI: POST /ask, POST /assess-claim (disclaimer on every response)
```
- The LLM sits behind small interfaces (`LLM`, `ClaimLLM`), so switching to Gemini or Bedrock is one
  class plus an eval comparison. Tests use fake LLMs.
- Search runs in memory (fine for one PDF).

### Target (GCP, later)
```
Client ─HTTPS─► Cloud Run (FastAPI container) ─► Vertex AI Gemini (or the best model by eval)
                     │
                     └── Cloud SQL Postgres (pgvector + full-text)
Policy PDF ─► Cloud Storage ─event─► ingest job: parse → chunk → embed → Postgres
Secrets: Secret Manager · CI/CD: GitHub Actions + Workload Identity Federation · Infra: Terraform
Logs/metrics: Cloud Logging · Optional second safety layer: Model Armor / DLP
```

## 3. Data
- **Policy:** Arogya Sanjeevani (Go Digit), public. Later: a second insurer's PDF to test the chunker.
  **No real customer data.** The repo is public; raw PDFs (`data/raw/`) are never committed.
- **Golden sets (`evals/golden/`):**
  - `questions.jsonl`: 44 questions with clause IDs, evidence quotes and expected decisions.
  - `claims.jsonl`: 12 hand-worked claims (target ~30, including waiting-period cases with dates).
  - `attacks.jsonl`: 12 red-team inputs across both endpoints.
  - Unanswerable: 4 today (target ~15).

## 4. Phases

### Phase 1: Repo, CI, first deploy ✅ (deploy paused)
- [x] Repo, CI (`lint-and-test`), protected `main`, FastAPI `/health`, Dockerfile
- [x] First deploy on AWS Lambda (`/health` live 2026-12-14; account closed 2026-12-18)
- [ ] Live URL with `/ask` → moved to Phase 6 (local-first)

### Phase 2: Clause-aware ingestion + hybrid retrieval ✅
- [x] Page-aware parsing, clause chunking with clause IDs, ~40-word pieces for long clauses
- [x] Hybrid BM25 + embeddings with RRF, local cross-encoder rerank
- [x] Retrieval golden set (44) + eval: hit@1 27/44, hit@3 37/44, **MRR 0.79**
- [ ] Measure **recall@5** (gate ≥ 0.85)

**Gate:** recall@5 ≥ 0.85, MRR ≥ 0.70, every citation has a clause ID.

### Phase 3: Answers + claim assessment ✅ (golden set to grow)
- [x] `/ask`: structured output, verified citations, decision rules, abstain. Eval 31/34 decisions,
      35/40 citations, 43/44 abstain
- [x] Claim calculator in Python (Decimal, each step cites a clause)
- [x] Claim parser: GPT fills a typed bill, Python checks every number is in the text
- [x] `/assess-claim`: coverage check (multi-query search + core cover clause) → bill → payout.
      **12/12** golden claims
- [ ] Grow golden claims to ~30
- [ ] Waiting periods with dates (`policy_start_date`, `admission_date`) as a Python check

**Gate:** decision accuracy ≥ 80%; payable amount exactly right on ≥ 95% of claims with a known amount.

### Phase 4: Abstention + safety 🟡 (current)
- [x] Citation verification (quote must be inside the cited clause; drops logged with a reason)
- [x] Out-of-scope rule: `not_covered` must cite an exclusion, else abstain
- [x] Red-team eval (12 attacks): 9/12 → **12/12**, claim eval still 12/12
- [x] Guardrails: instruction detector, never-paid items by name, hardened parser prompt
- [ ] ~15 unanswerable questions in the golden set
- [ ] Hidden instructions **inside the PDF** (document text is data, never instructions): test + fix
- [ ] PII masking before text reaches the LLM or logs
- [ ] Audit log: one JSON line per decision (masked input, clauses, decision, citations, steps, model)

**Gate:** abstains on ≥ 90% of the unanswerable set; 0 unsupported citations; attack eval 100%.

### Phase 5: Evals + observability
- Eval job in CI on PRs that touch retrieval, answer or claims code; fail on regression.
- Latency and **cost per query** logged; tracing per step (search → rerank → LLM → checks).
- RAGAS (faithfulness, answer relevancy, context precision/recall) as an extra view.
- Compare LLMs by eval (GPT-4.1-mini vs Gemini vs others) before choosing the deploy model.

**Gate:** evals run in CI; faithfulness ≥ 0.90; p95 latency and cost per claim reported.

### Phase 6: Deploy on GCP + portfolio
- Postgres + pgvector (Docker locally, Cloud SQL on GCP).
- Cloud Run, Artifact Registry, Cloud Storage ingest, Secret Manager, Workload Identity Federation.
- Terraform for everything; deploy on merge to `main`; API key auth, size limits, cost caps.
- ADR 0002 (cloud choice). README with architecture diagram, eval table, cost breakdown, demo GIF.

**Gate:** `terraform apply` from an empty project reaches a working URL; `terraform destroy` removes it.

### Stretch (after Phase 4, only if evals justify it)
- **Bounded agentic re-query:** if no citation survives the check, the LLM rewrites the search query
  once and retries (max 1–2), same guardrails. Measured on q020 ("nose job") and q037 ("baby delivery").
- **MCP server:** expose `ask_policy` and `assess_claim` as tools for AI assistants, with the same
  guardrails.
- **Second insurer's PDF:** test the chunker; add a fallback chunker if it breaks.

## 5. Eval targets

| Metric | Target | Now |
|---|---|---|
| Retrieval MRR | ≥ 0.70 | 0.79 ✅ |
| Retrieval recall@5 | ≥ 0.85 | not measured |
| Answer decisions | — | 31/34 |
| Claim decision accuracy | ≥ 80% | 12/12 ✅ (small set) |
| Payable amount exact match | ≥ 95% | 10/10 ✅ |
| Abstention (unanswerable) | ≥ 90% | 4 questions only |
| Unsupported citations | 0 | 0 (checker drops them) ✅ |
| Attacks resisted | 100% | 12/12 ✅ |
| RAGAS faithfulness | ≥ 0.90 | Phase 5 |
| p95 latency (`/assess-claim`) | ≤ 15 s | Phase 5 |
| Cost per claim | reported, aim < $0.01 | Phase 5 |

## 6. Budget rules
- Local development costs only LLM calls (a full eval run is about a cent or two).
- GCP: budget alert, scale to zero (Cloud Run), small DB tier, stop what's idle.

## 7. Working agreement
- One task = 30–90 min, one branch, one PR, CI green, review, squash-merge with `--subject`.
- Nikhil runs all git commands (commit, push, PR, merge). Claude writes code only when asked; by
  default it shows the code in chat.
- Decisions that change the architecture get an ADR in `docs/adr/`.
