# Interview Q&A — ClauseCheck

Running list of interview questions and answers learned while building ClauseCheck.
At the end of the project this becomes a PDF. Add to it as we go.

---

## Python packaging and tooling

**Q: What's the difference between runtime and dev dependencies?**
A: Runtime dependencies are what the app needs to run in production (FastAPI, uvicorn). Dev dependencies
are only for building and testing (pytest, ruff, httpx2). Keeping them separate makes the production
image smaller and gives it fewer packages to patch.

**Q: Why use an editable install (`pip install -e .`)?**
A: It links the installed package to my source folder, so code changes are picked up without
reinstalling, while imports still work the same way they will in production.

**Q: Why use a `src/` layout?**
A: Tests run against the installed package, not against whatever is in the current folder, so a
packaging mistake shows up in tests instead of in production.

## Git, CI and testing

**Q: Why use pull requests when you work alone?**
A: A PR is a checkpoint. CI runs on a clean machine, I review my own diff, and `main` stays green
because the branch ruleset blocks direct pushes and failing checks.

**Q: Why set `permissions: contents: read` in GitHub Actions?**
A: Least privilege. The CI token can only read the repo, so a compromised dependency or step can't
push code or change settings.

**Q: How did you prove that swapping httpx for httpx2 fixed the deprecation warning?**
A: I ran `pytest -W error`, which turns every warning into a failure. It failed before the change
and passed after it.

## API

**Q: Liveness vs readiness?**
A: Liveness means "the process is up" (`/health` returns 200). Readiness means "the app can serve real
traffic" (the database and model are reachable). The platform restarts the app on a failed liveness
check and stops sending traffic on a failed readiness check.

## Docker

**Q: Why run the container as a non-root user?**
A: If someone breaks into the app, they don't get root inside the container, which limits the damage.

**Q: Why `CMD exec uvicorn ...` and not a plain shell command?**
A: Shell form is needed to expand `${PORT}`. `exec` replaces the shell with uvicorn, so uvicorn becomes
PID 1 and receives SIGTERM directly, which lets it shut down gracefully.

**Q: Why copy `pyproject.toml` before the source code?**
A: Docker caches each layer. Copying the dependency file first means that changing app code doesn't
reinstall every dependency (still a TODO in my Dockerfile).

**Q: What does `.dockerignore` do?**
A: It keeps files like `.git`, tests, caches and `.env` out of the build context, so the image is
smaller, builds are faster and no secrets leak into it.

**Q: How does your FastAPI container run on Lambda without code changes?**
A: With the Lambda Web Adapter. `COPY --from=<adapter image>` pulls a single binary out of another
image into `/opt/extensions/`, and Lambda auto-starts anything in that folder as an extension. The
adapter turns Lambda events into normal HTTP requests to uvicorn, so the same image runs locally, on
Lambda or on ECS.

**Q: Why point the adapter's readiness check at `/health`?**
A: My app has no `/` route, so `/` returns 404. That only proves some HTTP server is listening.
`/health` returns 200 only when my app itself is up, so traffic flows only when the app is really ready.

## Cloud and AWS

**Q: How did you secure the AWS account?**
A: MFA on the root user, no root access keys ever, a budget alert, and the CLI signs in with
`aws login` (short-lived credentials) instead of stored keys.

**Q: How does your CLI authenticate to AWS?**
A: "My CLI uses temporary STS credentials from an assumed role, not long-lived access keys, so nothing
on my laptop stays useful to an attacker after it expires."

**Q: Which region did you choose and why?**
A: For Indian customers in production I'd use ap-south-1 (Mumbai) for latency and data residency. My
free-plan account is locked to its home region, ap-southeast-2 (Sydney), so I deployed there. The
data is public policies and synthetic claims, so residency isn't an issue.

**Q: How do you stop a cloud bill from surprising you?**
A: An AWS Budget ($15/month, my credits spread over 6 months) emails me on actual and forecasted spend.
I didn't use a zero-spend alert because it would fire on every small charge, and alerts that fire all
the time get ignored. Budgets only alert and don't stop spending, so I also cap Lambda concurrency.

**Q: Why scale-to-zero services on a small budget?**
A: Cost has a fixed part (always-on servers like a database) and a variable part (requests and tokens).
Scale-to-zero services like Lambda cost nothing when idle, so a demo project's bill follows usage.

**Q: Why Lambda for the API, and how does it compare to ECS?**
A: Lambda with the Lambda Web Adapter gave me the Cloud Run model: a standard FastAPI container, an
HTTPS URL, and $0 when idle. The trade-offs are cold starts and a 15-minute limit per request. ECS
Fargate behind a load balancer has no cold starts and gives full networking control, but it costs
money all the time (the ALB alone is about $16/month). I deployed the same image both ways.

**Q: Why did you move from GCP to AWS mid-project?**
A: I lost access to GCP. Because the app is a plain container with a clean API, the move was mostly a
service-mapping exercise, which I recorded in an ADR (architecture decision record).
