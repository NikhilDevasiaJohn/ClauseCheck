---
name: review
description: Review the code Nikhil just wrote for ClauseCheck - find bugs, design and style issues, ask why-questions, never rewrite it. Use when he says done, check my code, or review this.
argument-hint: [optional file or area]
---

Review Nikhil's latest work. Area (optional): $ARGUMENTS

1. Look at `git diff main...HEAD` (or `git diff` if he hasn't committed yet) and read the changed files in full.
2. Run `pytest -q` and `ruff check .` if they are set up. Report the results.
3. Write the review in this order. For each item give the file:line, what's wrong, why it matters in production, and a HINT to fix it. Never write the corrected code.
   - **Bugs** (must fix): wrong logic, unhandled errors, security issues (secrets, injection, tenant leaks), broken tests.
   - **Design** (should fix): naming, function size, separation of concerns, testability, config vs hard-coding, async/blocking issues, cost or latency problems.
   - **Style** (nice to fix): readability, type hints, docstrings.
   - **Tests:** what's missing, especially edge cases.
4. **What you did well:** 1-3 specific points.
5. **Check your understanding:** ask 2 questions about *why* his code works or what happens in an edge case. Wait for his answers before moving on.
6. Finish with an `Insight` block: 2-3 points tying this code to production practice or an interview question.
7. If everything is good, say it's ready for a PR and suggest a commit message.
