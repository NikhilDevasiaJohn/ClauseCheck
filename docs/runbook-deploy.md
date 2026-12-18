# Deploy runbook: ClauseCheck API on AWS Lambda

Ordered checklist to deploy (or rebuild from scratch) the API. Commands only; every flag is explained
in `docs/commands.md`.

- **Account:** 851170079949 · **Region:** ap-southeast-2 (Sydney, the free plan's home region)
- **Function:** `clausecheck-api` · **ECR repo:** `clausecheck-api` · **Role:** `clausecheck-api-lambda-role`
- **Live URL:** https://aj3tttpjdvagilsp2el67yz5jm0lwbrr.lambda-url.ap-southeast-2.on.aws/health

---

## Prerequisites

- AWS CLI v2 installed and logged in: `aws login --profile clausecheck` (temporary creds, no keys)
- Docker with buildx: `docker buildx version` (Ubuntu: `sudo apt install docker-buildx`)
- Run from the repo root, in every new terminal:

```bash
export AWS_PROFILE=clausecheck
export AWS_PAGER=""
export ACCOUNT=851170079949
export REGION=ap-southeast-2
export REPO=$ACCOUNT.dkr.ecr.$REGION.amazonaws.com/clausecheck-api
aws sts get-caller-identity          # must show Account 851170079949
```

---

## One-time setup (only when the resources don't exist yet)

### 1. ECR repository
```bash
aws ecr create-repository --repository-name clausecheck-api \
  --image-scanning-configuration scanOnPush=true
```

### 2. IAM execution role
```bash
aws iam create-role --role-name clausecheck-api-lambda-role \
  --assume-role-policy-document file://infra/lambda-trust-policy.json
aws iam attach-role-policy --role-name clausecheck-api-lambda-role \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws iam list-attached-role-policies --role-name clausecheck-api-lambda-role
```
The trust policy file must start with `{` on line 1 (IAM rejects leading whitespace).

### 3. Build and push the first image
Do steps 1–3 of **Every deploy** below.

### 4. Create the function
```bash
aws lambda create-function \
  --function-name clausecheck-api \
  --package-type Image \
  --code ImageUri=$REPO:$TAG \
  --role arn:aws:iam::$ACCOUNT:role/clausecheck-api-lambda-role \
  --architectures x86_64 \
  --memory-size 1024 \
  --timeout 30
aws lambda wait function-active-v2 --function-name clausecheck-api
```
If it fails with "role cannot be assumed", wait about 10 s (IAM propagation) and retry.

### 5. Public Function URL (both permissions are required, or you get a 403)
```bash
aws lambda create-function-url-config --function-name clausecheck-api --auth-type NONE
aws lambda add-permission --function-name clausecheck-api \
  --statement-id FunctionURLAllowPublicAccess \
  --action lambda:InvokeFunctionUrl --principal "*" --function-url-auth-type NONE
aws lambda add-permission --function-name clausecheck-api \
  --statement-id FunctionURLInvokeAllowPublicAccess \
  --action lambda:InvokeFunction --principal "*" --invoked-via-function-url
```

### 6. Log retention (the log group exists after the first request)
```bash
aws logs put-retention-policy --log-group-name /aws/lambda/clausecheck-api --retention-in-days 14
```

---

## Every deploy

### 1. Commit first, then take the tag from git
```bash
git status                            # must be clean
export TAG=$(git rev-parse --short HEAD)
```

### 2. Build for Lambda and test locally
```bash
docker buildx build --platform linux/amd64 --provenance=false -t clausecheck-api:local --load .
docker run --rm -p 8080:8080 clausecheck-api:local
# second terminal:
curl localhost:8080/health            # {"status":"ok","version":"..."}
```

### 3. Push to ECR
```bash
aws ecr get-login-password | docker login --username AWS --password-stdin $ACCOUNT.dkr.ecr.$REGION.amazonaws.com
docker tag clausecheck-api:local $REPO:$TAG
docker push $REPO:$TAG
aws ecr describe-images --repository-name clausecheck-api --query "imageDetails[].imageTags"
```

### 4. Point the function at the new image
```bash
aws lambda update-function-code --function-name clausecheck-api --image-uri $REPO:$TAG
```

### 5. Wait until the update finishes
```bash
aws lambda wait function-updated-v2 --function-name clausecheck-api
aws lambda get-function --function-name clausecheck-api \
  --query "Configuration.[State,LastUpdateStatus]"      # Active, Successful
```

### 6. Smoke test the live URL
```bash
time curl https://aj3tttpjdvagilsp2el67yz5jm0lwbrr.lambda-url.ap-southeast-2.on.aws/health
aws logs tail /aws/lambda/clausecheck-api --since 10m
```

---

## Known limits and notes

- **Concurrency:** the account limit is 10 concurrent executions, and AWS keeps 10 unreserved, so
  reserved concurrency can't be set. The account limit is the cost ceiling for now. If the limit is
  raised, run `aws lambda put-function-concurrency --function-name clausecheck-api --reserved-concurrent-executions 3`.
- **Cold start:** about 5 s (init ≈ 4.2 s, billed). Warm ≈ 0.6 s from India, mostly network time to Sydney.
- **Memory:** 1024 MB configured, about 83 MB used. Keep it high for now (more memory = more CPU =
  faster cold start); tune later.
- **Public URL:** `AuthType NONE` is only acceptable while the API has no paid endpoints. Add auth and
  throttling **before** any endpoint calls Bedrock.
- **Image tags are mutable** in ECR today. Switch to IMMUTABLE when this moves to Terraform.
- **Don't paste raw logs publicly:** they contain caller IP addresses.

## Tear down (stop all costs)

```bash
aws lambda delete-function --function-name clausecheck-api
aws ecr delete-repository --repository-name clausecheck-api --force
aws iam detach-role-policy --role-name clausecheck-api-lambda-role \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws iam delete-role --role-name clausecheck-api-lambda-role
aws logs delete-log-group --log-group-name /aws/lambda/clausecheck-api
```
