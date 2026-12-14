# ADR 0001: Move ClauseCheck from GCP to AWS

- **Status:** Accepted (2026-12-14). D1 = Lambda first, ECS Fargate later as a short-lived stretch. D2 = Bedrock. Region = ap-southeast-2 (see Update below).
- **Date:** 2026-12-14

## Context
GCP access was lost before the first deploy. Nothing had been deployed yet, so no cloud resources
need migrating. An AWS account is now available with **$100 of credits for 183 days** (about $16/month).
That budget is the main constraint: anything that runs 24/7 has to justify its cost.

What carries over unchanged: Python 3.13, FastAPI, Pydantic, LangGraph, pytest, ruff, the src
layout, GitHub Actions CI, the Dockerfile (uvicorn on `0.0.0.0:$PORT`, non-root), Postgres +
pgvector + BM25, Terraform, and RAGAS evals.

## Service mapping

| Need | Was (GCP) | Now (AWS) | Why this choice |
|---|---|---|---|
| Run the API container | Cloud Run | **Lambda (container image) + Lambda Web Adapter + Function URL** | Scales to zero like Cloud Run, very cheap at low traffic, reuses the existing Dockerfile almost unchanged. See D1. |
| Image registry | Artifact Registry | **ECR** | Standard AWS registry. Keep a lifecycle policy so old images get deleted. |
| Ingest jobs | Cloud Run jobs | **Lambda** (same image, different handler) triggered by SQS | No always-on worker. Move to ECS Fargate tasks only if a job needs > 15 min. |
| Policy PDFs | Cloud Storage | **S3** | |
| Queue / events | Pub/Sub | **SQS** (+ S3 event notifications) | |
| Secrets | Secret Manager | **SSM Parameter Store (SecureString)** | Free for standard parameters. Secrets Manager costs about $0.40/secret/month. |
| Database | Cloud SQL Postgres + pgvector | **RDS for PostgreSQL + pgvector** (smallest burstable instance) | Biggest fixed cost. Local Docker Postgres for development; create RDS only when the deployed demo needs it, and stop it when idle. |
| LLM | Gemini (Vertex AI) | **Amazon Bedrock**. See D2. | |
| Embeddings | gemini-embedding-001 | **Bedrock embeddings** (e.g. Amazon Titan Text Embeddings v2 or Cohere Embed) | Choose with a small retrieval eval, not by guessing. |
| Reranking | Vertex Ranking API | **Bedrock Rerank** (e.g. Cohere Rerank or Amazon Rerank) | Same role in the pipeline. |
| Safety filter | Model Armor | **Bedrock Guardrails** | |
| Eval analytics | BigQuery | **Postgres table** for now; S3 + Athena later if needed | Avoids a new service while the volume is tiny. |
| Logs / metrics | Cloud Logging | **CloudWatch Logs** | Set a short log retention, e.g. 14 days. |
| CI → cloud auth | Workload Identity Federation | **GitHub OIDC → IAM role** (`sts:AssumeRoleWithWebIdentity`) | Same idea: no long-lived keys in GitHub. |
| Infra as code | Terraform (google provider) | **Terraform (aws provider)** | |
| Region | asia-south1 | **ap-southeast-2 (Sydney)** | The free plan only allows the account's home region, which is Sydney. Mumbai would be the choice for Indian production users (latency, data residency); the data here is public and synthetic, so that doesn't matter. Use cross-region inference if a Bedrock model isn't offered in Sydney. |

## Update (2026-12-14): decisions accepted
- **Region:** the free plan blocks regional services outside the account's home region,
  `ap-southeast-2`, so everything runs in Sydney.
- **D1:** Lambda first, for a fast, scale-to-zero live URL. Later, a **stretch task**: deploy the same
  image on **ECS Fargate + ALB** with Terraform, record the demo, then `terraform destroy`. The
  deployment only needs to run for weeks, not months, so a short ECS run (about $1/day) is affordable,
  and it teaches VPC, security groups, load balancing and rolling deploys.
- **D2:** Bedrock.
- **Goal:** a reproducible deploy (Terraform + runbook) and a demo video in the GitHub README.

## Decisions (original options considered)

**D1: compute for the API.** Recommended: **Lambda + Lambda Web Adapter.**
- Alternatives:
  - App Runner: closest to Cloud Run, but always bills for provisioned memory, even when idle.
  - ECS Fargate behind an ALB: the ALB alone costs about $16+/month, the entire budget.
- Trade-offs:
  - Cold starts of about 1–3 s for a Python container.
  - 15-minute maximum per request.
  - Function URL response size limits.
  - All are acceptable for a portfolio demo.

**D2: LLM provider.** Recommended: **Amazon Bedrock** (everything stays in one account, IAM-based auth,
no extra API keys, and costs come out of the credits).
- Use a small, fast model for most calls and a stronger model only where evals show it's needed.
- Alternative: keep Gemini through a Gemini API key, which needs a key in SSM and sits outside AWS
  credits and IAM.

## Budget guardrails (do these before deploying anything)
1. **AWS Budgets:** create a monthly cost budget (e.g. $15) with email alerts at 50%, 80% and 100%.
2. Lambda **reserved concurrency** set low (e.g. 2–5) on the public function, so a flood can't scale costs.
3. ECR lifecycle policy (keep the last 5 images) and CloudWatch log retention of 14 days.
4. RDS only when needed; stop it when you aren't demoing. Note: AWS restarts a stopped RDS instance
   automatically after 7 days.
5. On a free-plan account, check which services the plan allows, and whether the account closes or
   needs an upgrade when the credits or the 183 days run out.

## Consequences
- The Dockerfile needs one addition: the Lambda Web Adapter extension. The app code and `$PORT`
  handling stay the same.
- The GCP-specific learning (Cloud Run, WIF, Vertex) maps one-to-one onto AWS concepts (Lambda/ECR,
  GitHub OIDC, Bedrock), so the learning carries over.
- Interview story: "I designed it cloud-agnostic (container + Postgres + Terraform), so switching
  clouds was a config and infra change, not a rewrite."
