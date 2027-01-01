# Commands I used to build ClauseCheck

Every command used in the project, grouped by tool. Each has a note on **why** it's used and **what
each part does**. Kept up to date as the project grows. The deploy order lives in `runbook-deploy.md`.

---

## 1. Python environment (conda + pip)

```bash
conda create -n clausecheck python=3.13
```
Creates an isolated Python environment so this project's packages don't clash with other projects.
- `-n clausecheck`: the environment's name.
- `python=3.13`: the Python version to install in it.

```bash
conda activate clausecheck
```
Switches the terminal to that environment, so `python`, `pip`, `pytest` and `ruff` come from it.

```bash
pip install -e ".[dev]"
```
Installs this project and its dependencies.
- `-e`: editable. Code changes are picked up without reinstalling.
- `.`: install the project in the current folder (it reads `pyproject.toml`).
- `[dev]`: also install the `dev` extras (pytest, ruff, httpx2). The quotes stop the shell from
  treating `[ ]` as a pattern.

---

## 2. Code quality and tests (ruff, pytest)

```bash
ruff check .
```
Lint: finds bugs and bad patterns (unused imports, undefined names, import order). `.` = whole project.

```bash
ruff check . --fix
```
Same, and automatically fixes what's safe to fix (e.g. import order, I001).

```bash
ruff format .
```
Rewrites files into one consistent style (spacing, quotes, line breaks).

```bash
ruff format --check .
```
Only *checks* formatting and doesn't change files. Exits with an error if anything needs formatting.
CI uses this.

```bash
pytest
```
Runs all tests in `tests/` (configured in `pyproject.toml`).

```bash
pytest -W error
```
Runs the tests and treats every **warning** as a failure. I used it to prove that the httpx →
httpx2 swap removed the deprecation warning.

```bash
ruff check . && ruff format --check . && pytest
```
Runs **all three CI checks** locally. `&&` = run the next one only if the previous passed. If all
pass here, CI passes. Run it before every push.

```bash
pip install -e ".[ml]"
```
Installs the optional `ml` extra from `pyproject.toml` (sentence-transformers + PyTorch, ~2 GB), needed
for embeddings and the reranker. Kept out of the base install so CI and tests stay small and fast.

```bash
python evals/run_retrieval_eval.py --misses
```
Scores clause search on the golden set (`evals/golden/questions.jsonl`): hit@1, hit@3 and MRR for
BM25, vector, hybrid and hybrid + reranker. `--misses` also lists the questions not found in the top 3.
Needs the policy PDF in `data/raw/` and the `ml` extra.

---

## 3. Running the API locally (uvicorn, curl)

```bash
uvicorn clausecheck.api.main:app --reload
```
Starts the web server.
- `clausecheck.api.main`: the Python module (the file `src/clausecheck/api/main.py`).
- `:app`: the variable inside it that holds the FastAPI app.
- `--reload`: restarts automatically when code changes (development only, never in production).

```bash
curl localhost:8000/health
```
Sends an HTTP GET request to the health endpoint and prints the response.

---

## 4. Git (version control)

```bash
git status
```
Shows the current branch and which files are changed, staged, or untracked. Run it often.

```bash
git switch main
git pull
```
Go to `main` and download the latest merged changes from GitHub. Always do this before starting a
new task.

```bash
git switch -c feat/first-deploy
```
Creates a new branch and switches to it. `-c` = create. Branch names: `feat/...`, `docs/...`,
`chore/...`.

```bash
git add <files>
git add CLAUDE.md docs/
```
Stages changes: chooses what goes into the next commit.

```bash
git commit -m "feat: add Lambda Web Adapter"
```
Saves the staged changes as a commit. `-m` = the message. Prefixes: `feat:` new feature, `fix:` bug,
`docs:` documentation, `chore:` tooling/dependencies, `ci:` pipeline.

```bash
git push -u origin feat/first-deploy
```
Uploads the branch to GitHub.
- `origin`: the name of the GitHub remote.
- `-u`: remembers the link, so later just `git push` works.
- **Pushing does NOT change `main`.** Only merging a PR does.

```bash
git log --oneline -5
```
Shows the last 5 commits, one line each.

```bash
git diff
```
Shows the exact lines changed but not yet staged.

```bash
git stash
git stash pop
```
`stash` temporarily puts uncommitted changes aside (e.g. to switch branches). `pop` brings them back.

---

## 5. GitHub CLI (gh)

```bash
gh pr create --base main --head docs/aws-decisions --fill
```
Opens a pull request from the terminal.
- `--base main`: the branch to merge **into**.
- `--head <branch>`: the branch with your changes.
- `--fill`: use the commit message as the PR title and description.

```bash
gh pr list --state all --limit 3
```
Lists recent PRs (open, merged, closed). Use it to check that the PR really exists before switching
back to `main`.

Merging: in the browser, wait for the green `lint-and-test` check, review **Files changed**, then
**Squash and merge** (turns the branch into one clean commit on `main`).

Merging from the terminal instead:
```bash
gh pr checks
```
Shows the CI checks for the current branch's PR. Wait until `lint-and-test` says **pass**.

```bash
gh pr diff
```
Shows the PR's changes in the terminal, for a quick self-review before merging.

```bash
gh pr merge --squash --delete-branch
```
Merges the current branch's PR.
- `--squash`: turns all the branch's commits into one commit on `main`.
- `--delete-branch`: deletes the branch on GitHub **and** locally, then switches you to `main`.

```bash
gh pr merge --auto --squash --delete-branch --subject "feat: what changed (#N)"
```
The safe version to use when pasting several commands at once.
- `--auto`: GitHub waits until the required CI check passes, then merges by itself. Without it, merging
  right after `gh pr create` fails with "base branch policy prohibits the merge" (CI hasn't run yet).
- `--subject`: the title of the squash commit on `main`. Without it, GitHub may use the branch name
  (it happened with PR #8 and #12).
- Check later with `gh pr view <N> --json state -q .state` → `MERGED`, then `git pull`.

```bash
git checkout main && git pull
```
Gets the merged commit onto your local `main` (`--delete-branch` usually switches already; running it
again is harmless).

---

## 6. Docker

```bash
docker build -t clausecheck .
```
Builds an image from the `Dockerfile`.
- `-t clausecheck`: the tag (name) for the image.
- `.`: the build context, i.e. the folder Docker can copy files from (minus `.dockerignore`).

```bash
sudo apt install docker-buildx
docker buildx version
```
Installs the `buildx` plugin. Ubuntu's `docker.io` package doesn't include it, and without it
`docker buildx ...` fails with `unknown flag: --platform`.

```bash
docker buildx build --platform linux/amd64 --provenance=false -t clausecheck-api:local --load .
```
The build used for **AWS Lambda**.
- `buildx`: Docker's newer builder.
- `--platform linux/amd64`: build for x86 Linux (what the Lambda function will run).
- `--provenance=false`: don't attach build-metadata attestations. Lambda rejects images that have them.
- `-t clausecheck-api:local`: name `clausecheck-api`, tag `local`.
- `--load`: put the result into local Docker so `docker run` can use it.

```bash
docker run --rm -p 8080:8080 clausecheck-api:local
```
Starts a container from the image.
- `--rm`: delete the container when it stops (no leftovers).
- `-p 8080:8080`: map laptop port 8080 → container port 8080.

```bash
docker run --rm -e PORT=9000 -p 9000:9000 clausecheck
```
Same, but changes the port with an environment variable. This proved the app respects `$PORT`
(Cloud Run and Lambda set the port this way).
- `-e PORT=9000`: set an environment variable inside the container.

```bash
docker ps
docker stop <container-id>
```
`ps` lists running containers. `stop` stops one (it sends SIGTERM, which is why `exec` matters in `CMD`).

```bash
docker exec <container-id> whoami
```
Runs a command inside a running container. `whoami` printed `appuser`, proving it doesn't run as root.

```bash
docker run --rm --entrypoint ls clausecheck-api:local -l /opt/extensions
```
Looks inside an image without starting the app.
- `--entrypoint ls`: run `ls` instead of the image's normal start command.
- `-l /opt/extensions`: arguments for `ls`. Used to confirm the Lambda Web Adapter is in the image.

```bash
docker images
```
Lists local images and their sizes (ours was 234 MB).

---

## 7. AWS CLI

```bash
aws --version
```
Checks that the AWS CLI is installed (v2.43.7).

```bash
aws login --profile clausecheck
```
Signs the CLI in through the browser (root + MFA) and gets **temporary** credentials. No access keys
are stored on the laptop.
- `--profile clausecheck`: save this login under the name `clausecheck` (keeps accounts separate).

```bash
aws sts get-caller-identity --profile clausecheck
```
"Who am I?" for AWS. Shows the account ID and the identity (`assumed-role/AccountFullAccessRole`).
Free, and safe to run any time.

```bash
aws configure set region ap-southeast-2 --profile clausecheck
aws configure get region --profile clausecheck
```
Set / read the default region for the profile. The free plan only allows the home region, Sydney.

```bash
export AWS_PROFILE=clausecheck
```
Use this profile for every `aws` command in this terminal, so you don't need `--profile` each time.
It lasts only until the terminal closes.

```bash
aws budgets describe-budgets --account-id 851170079949 --profile clausecheck \
  --query "Budgets[].[BudgetName,BudgetLimit.Amount]"
```
Lists budgets to confirm the $15 alert exists.
- `--query`: a JMESPath filter that keeps only the fields we care about.

---

## 8. ECR (pushing the image to AWS)

```bash
aws ecr create-repository --repository-name clausecheck-api \
  --image-scanning-configuration scanOnPush=true
```
Creates a private image registry (repository) in AWS. One-time step.
- `--repository-name`: the repository name.
- `scanOnPush=true`: AWS scans each pushed image for known vulnerabilities (CVEs), for free.
- Output `repositoryUri` = the address to push to:
  `851170079949.dkr.ecr.ap-southeast-2.amazonaws.com/clausecheck-api`.

```bash
aws ecr get-login-password | docker login --username AWS \
  --password-stdin 851170079949.dkr.ecr.ap-southeast-2.amazonaws.com
```
Logs local Docker in to ECR.
- `get-login-password`: a temporary Docker password, valid for 12 hours.
- `|`: pipes it into `docker login`, so it never shows on screen or in shell history.
- `--username AWS`: always literally `AWS` for ECR.
- `--password-stdin`: read the password from the pipe.

```bash
TAG=$(git rev-parse --short HEAD)
docker tag clausecheck-api:local 851170079949.dkr.ecr.ap-southeast-2.amazonaws.com/clausecheck-api:$TAG
```
Gives the image a second name: the ECR address plus the git commit ID.
- `git rev-parse --short HEAD`: the short commit ID, e.g. `3799984`. Commit **before** tagging, so
  the tag points at real code.
- `docker tag` doesn't copy or rebuild anything; the image ID stays the same.

```bash
docker push 851170079949.dkr.ecr.ap-southeast-2.amazonaws.com/clausecheck-api:$TAG
```
Uploads the image layers to ECR.

```bash
aws ecr describe-images --repository-name clausecheck-api \
  --query "imageDetails[].[imageTags,imageSizeInBytes]"
```
Confirms the image is in ECR. The size shown is **compressed** (57 MB vs 239 MB locally).

---

## 9. IAM role + Lambda + Function URL (going live)

```bash
export AWS_PAGER=""
```
Stops the AWS CLI from opening output in a pager (the `:` prompt; press `q` to exit it).

```bash
aws iam create-role --role-name clausecheck-api-lambda-role \
  --assume-role-policy-document file://infra/lambda-trust-policy.json
```
Creates the Lambda's **execution role** (the identity the function runs as).
- `--assume-role-policy-document`: the trust policy, i.e. *who* may use the role (only `lambda.amazonaws.com`).
- `file://`: read the policy from a file.
- Gotcha: IAM rejects a file that starts with a blank line ("JSON strings must not have leading spaces"),
  even though it's valid JSON.

```bash
aws iam attach-role-policy --role-name clausecheck-api-lambda-role \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws iam list-attached-role-policies --role-name clausecheck-api-lambda-role
```
Gives the role its *permissions*: only writing logs to CloudWatch (least privilege). The second command verifies it.

```bash
aws lambda create-function \
  --function-name clausecheck-api \
  --package-type Image \
  --code ImageUri=851170079949.dkr.ecr.ap-southeast-2.amazonaws.com/clausecheck-api:<TAG> \
  --role arn:aws:iam::851170079949:role/clausecheck-api-lambda-role \
  --architectures x86_64 \
  --memory-size 1024 \
  --timeout 30
```
Creates the function from the ECR image.
- `--package-type Image`: code comes from a container image (not a zip).
- `--architectures x86_64`: must match the build's `--platform linux/amd64`.
- `--memory-size 1024`: 1 GB of RAM. More memory on Lambda also means more CPU, so faster cold starts.
- `--timeout 30`: kill any request that takes longer than 30 s.
- `\`: continue the command on the next line.
- The output's `CodeSha256` matched the local image ID, so Lambda runs the exact tested image.

```bash
aws lambda get-function --function-name clausecheck-api \
  --query "Configuration.[State,LastUpdateStatus]"
```
Repeat until `Active` / `Successful` (image functions start as `Pending`).

```bash
aws lambda create-function-url-config --function-name clausecheck-api --auth-type NONE
```
Gives the function a public HTTPS address (`FunctionUrl` in the output).
- `--auth-type NONE`: public. Fine for `/health`; lock it down before Bedrock endpoints exist.

```bash
aws lambda add-permission --function-name clausecheck-api \
  --statement-id FunctionURLAllowPublicAccess \
  --action lambda:InvokeFunctionUrl --principal "*" --function-url-auth-type NONE

aws lambda add-permission --function-name clausecheck-api \
  --statement-id FunctionURLInvokeAllowPublicAccess \
  --action lambda:InvokeFunction --principal "*" --invoked-via-function-url
```
A URL alone returns **403 Forbidden**. Public Function URLs need **both** permissions.
- `--statement-id`: a unique label for the rule.
- `--principal "*"`: everyone.
- `--function-url-auth-type NONE` / `--invoked-via-function-url`: conditions that limit each rule to
  calls coming **through the URL**, so nobody can invoke the function directly through the AWS API.

```bash
time curl https://<id>.lambda-url.ap-southeast-2.on.aws/health
```
Tests the live URL. 1st call ≈ 5 s (cold start), later calls ≈ 0.6 s (warm; mostly India → Sydney
network time).

---

## 10. Editor (nano)

- Open: `nano <file>`
- Save: **Ctrl+O**, then **Enter**
- Exit: **Ctrl+X**
- Cut a line: **Ctrl+K**. Cut to the end of the file: **Alt+T**
- Paste from the clipboard: **Ctrl+Shift+V**
- Always run `cat <file>` afterwards to confirm it really saved.

## Run the API locally

```bash
uvicorn clausecheck.api.main:app --reload
```
Starts the FastAPI app on http://127.0.0.1:8000.
- `clausecheck.api.main:app`: the Python module, then `:` and the `app` object inside it.
- `--reload`: restarts the server when you save a code file (for development only).
- Open http://127.0.0.1:8000/docs for the interactive Swagger page. The first `/ask` or
  `/assess-claim` call is slow because the PDF and the models load then (`lru_cache`).

```bash
curl -s -X POST localhost:8000/ask -H "Content-Type: application/json" \
  -d '{"question": "Is maternity covered?"}'
```
Sends a POST request from the terminal.
- `-s`: silent (no progress bar). `-X POST`: the HTTP method.
- `-H "Content-Type: application/json"`: tells the server the body is JSON.
- `-d '...'`: the request body. Add `| python3 -m json.tool` to pretty-print the reply.

## 11. GCP CLI (gcloud) and Gemini

`PROJECT_ID` below is the project's ID (`gcloud projects list`), not its display name.

```bash
gcloud config configurations list
gcloud config configurations activate clausecheck
```
Named profiles: each one remembers an account and a project, so ClauseCheck and other work don't mix.

```bash
gcloud billing projects describe PROJECT_ID
```
Shows `billingEnabled: true` when the project is linked to a billing account.

```bash
gcloud services enable aiplatform.googleapis.com --project=PROJECT_ID
```
Every GCP service is off until enabled. `aiplatform` is Vertex AI, which serves Gemini. Enabling is free.

```bash
CLOUDSDK_CONFIG=$HOME/.config/gcloud-clausecheck CLOUDSDK_CORE_PROJECT=PROJECT_ID gcloud auth application-default login
```
Signs in the **code** (Application Default Credentials, ADC). `gcloud auth login` only signs in the CLI.
- `CLOUDSDK_CONFIG=...`: saves the login in a separate folder. ADC is normally one file shared by all
  profiles, so without this it would overwrite another project's login.
- `CLOUDSDK_CORE_PROJECT=...`: the project that API usage is counted against.
- `.env` then needs `GOOGLE_APPLICATION_CREDENTIALS` (path of that file) and `GOOGLE_CLOUD_PROJECT`.
  Never commit the file or `.env`.

```bash
python evals/run_answer_eval.py --provider gemini --model gemini-3.5-flash-lite
```
Runs an eval on a chosen model (same options on the claim and attack evals).
- `--provider`: `openai` or `gemini`; the default comes from `LLM_PROVIDER` in `.env`.
- `--workers 6`: how many questions run at once.
