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
