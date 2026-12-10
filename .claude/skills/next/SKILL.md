---
name: next
description: Give Nikhil his next small build task for ClauseCheck, without writing the code
argument-hint: [optional focus, e.g. "chunking"]
disable-model-invocation: true
---

Pick the next task for ClauseCheck. Focus (optional): $ARGUMENTS

1. Read `docs/PROGRESS.md` and `docs/PLAN.md`, and check the repo state (`git status`, `git log --oneline -10`, the files under `src/` and `tests/`).
2. Choose ONE task of 30-90 minutes that moves the current phase toward its gate. If the previous task isn't finished or reviewed, say so and suggest finishing it first.
3. Reply with exactly these parts:
   - **Task:** one sentence.
   - **Why it matters:** one or two lines, linked to the phase gate or a real production concern.
   - **Branch name:** `feat/...`
   - **Files to create or change:** paths only.
   - **Concepts you'll use:** each with a one-line plain-English meaning. If a concept is new to him, use the format: idea → analogy → terms → say-it-out-loud.
   - **Steps:** 3-7 numbered steps saying *what* to do, not the code.
   - **Docs to read:** 1-3 links to official docs.
   - **Watch out for:** 2-3 common mistakes.
   - **Done when:** a concrete acceptance check (a test to write and pass, a command and its expected output).
4. Do not write code in files. Do not paste a solution.
