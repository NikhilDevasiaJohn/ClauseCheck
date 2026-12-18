# Learning log

Entries are added by `/wrap` at the end of each session, newest at the bottom.

## 2026-12-10 → 2026-12-11

**What I built**
The walking skeleton foundation: an installable package with ruff and pytest, a protected `main` with required CI, a FastAPI `/health` endpoint with a test, and a non-root Docker image that runs on `$PORT`. 5 PRs merged.

**Concepts I learned**
- **src layout + editable install:** code under `src/` is importable only once installed (`pip install -e .`), which catches packaging bugs early.
- **Runtime vs dev dependencies:** prod installs only `dependencies`; pytest and ruff stay out of the image.
- **Ruleset / branch protection:** GitHub enforces "PR only, CI must pass, no force push" on `main`.
- **CI (GitHub Actions):** every PR is linted and tested on a fresh machine. The `push: main` run tests the merged result, because two green PRs can still break together.
- **Least privilege:** read-only CI token, non-root container user.
- **Negative test:** break it on purpose to prove the check really catches failures.
- **Linter vs formatter (ruff):** `check` finds bugs and bad patterns; `format` fixes layout only.
- **ASGI / uvicorn:** uvicorn is the server that runs the FastAPI app. `module.path:variable` tells it where the app is.
- **TestClient:** calls the app in memory inside pytest, with no network needed.
- **One PR = one change:** the httpx2 swap got its own PR, proven with `pytest -W error`.
- **Docker image vs container, layers, `.dockerignore`, `0.0.0.0` vs `127.0.0.1`, shell-form CMD for `$PORT`, `exec` for clean shutdown.**
- **Walking skeleton:** deploy a trivial version end to end early, so infrastructure problems show up in week 1.
- **GCP cost model:** fixed costs (an always-on Cloud SQL) vs variable costs (tokens × queries); scale to zero; budget alerts.

**Mistakes I made and the fix**
- Files typed but not saved (0 bytes) several times → always run `cat <file>` before saying "done"; use `nano` or turn on editor auto-save.
- Typed the test into `main.py`, overwriting the app → check the filename before typing.
- Test asserted `{"status": "ok"}`, but the endpoint returns version too → `==` on dicts needs an exact match; read pytest's diff output.
- Used `__version__` in the test without importing it → each file has its own namespace.
- `git switch main` blocked by an uncommitted edit → `git stash` / `git stash pop`.
- `ruff` not found in the `!` shell → the conda env wasn't active; use `python -m ruff` or activate the env.
- Merged PRs #1 and #3 before review → wait for review (I did it right on #4 and #5).
- Typos and a missing space in commit messages (`ci:run`, "restric") → re-read the message before pressing Enter.

**Questions still open**
- Shell-form vs exec-form `CMD`: why does `["...", "${PORT}"]` break?
- Why does changing `main.py` make Docker reinstall FastAPI?
- What does it prove that tests still passed after uninstalling `httpx`?
- If the app variable were renamed to `application`, what would the uvicorn command be?

**Interview line**
"Before writing any RAG logic, I built a walking skeleton: a protected `main` with required CI, a tested FastAPI health endpoint, and a slim non-root Docker image that honours Cloud Run's `$PORT` contract, so the first deploy was a non-event."

## 2026-12-14: GCP → AWS, account safety, first live deploy on Lambda

**What I built**
- Moved the plan to AWS (ADR 0001 accepted), secured the account, and set up the CLI with no access keys.
- Made the Docker image Lambda-ready (Lambda Web Adapter), pushed it to ECR, and deployed it as a Lambda with a public Function URL. `/health` is live.

**Concepts I learned**
- **Free-plan home region:** this AWS plan only allows one region (Sydney); other regions are denied.
- **`aws login` / STS / assumed role:** the CLI gets temporary credentials from a role; nothing long-lived sits on the laptop.
- **AWS Budgets:** emails on actual and forecasted spend; it doesn't stop spending. Zero-spend alerts are too noisy.
- **Image = immutable snapshot:** a Dockerfile change means a rebuild; tag images with the git commit ID.
- **buildx, `--platform`, `--provenance=false`:** build for the target CPU, and skip attestations Lambda rejects.
- **`COPY --from=<image>`:** take one file out of another image (vs `FROM`, which takes the whole image as the base).
- **Lambda extensions (`/opt/extensions`):** Lambda auto-starts anything there; that's how the adapter runs.
- **Readiness check:** the adapter polls `/health` until 200 before sending traffic (seen live in the logs).
- **ECR:** a private image registry; sizes are compressed (57 MB vs 239 MB locally).
- **Execution role:** trust policy = *who* can wear the role; attached policy = *what* it can do. Least privilege.
- **Function URL permissions:** a public URL needs both `InvokeFunctionUrl` and `InvokeFunction`, each scoped to calls through the URL.
- **Cold vs warm start:** about 5 s vs 0.6 s; init time is billed; memory also controls CPU.
- **Account concurrency limit of 10:** AWS must keep 10 unreserved, so reserved concurrency can't be set yet.

**Mistakes I made and the fix**
- Pressed Enter at the region prompt and got us-east-1 → read the default in `[ ]`; fixed with `aws configure set region`.
- Pushed a branch but never opened the PR, so "my docs disappeared" after `git pull` → push ≠ merge; check with `gh pr list`.
- Tested the old `clausecheck:dev` image and thought the new one worked → check `docker images` (creation time) after building.
- `buildx` missing on Ubuntu's docker.io → `sudo apt install docker-buildx`.
- Trust policy started with a blank line → IAM rejected it ("leading spaces"); valid JSON isn't always accepted.
- PR #8 title was the branch name, so `main` shows `feat/first deploy (#8)` → the squash title becomes the commit message.
- Merged PR #8 before review, and the commit said "add runbook" without the file → check `git show --stat` before pushing.

**Questions still open**
- ~~Which `aws lambda` command updates an existing function to a new image?~~ Answered: `aws lambda update-function-code --image-uri`.
- Lambda memory vs cold start: does 512 MB or 2048 MB change the 4.2 s init?
- How will we protect the public URL before Bedrock endpoints exist (IAM auth, API key, or API Gateway throttling)?
- Older explain-backs: exec vs shell CMD; Docker layer cache; httpx uninstall proof; uvicorn with `application`.

**Interview line**
"I deployed the same FastAPI container to AWS Lambda using the Lambda Web Adapter, with a least-privilege execution role, an image tagged by git SHA in ECR, a URL-scoped public Function URL, and I measured a 5-second cold start against 0.6-second warm requests."
