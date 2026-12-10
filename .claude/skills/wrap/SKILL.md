---
name: wrap
description: End-of-session wrap-up - update progress and the learning log
disable-model-invocation: true
---

Wrap up today's session.

1. Check `git log --since=midnight --oneline` and `git status`.
2. Update `docs/PROGRESS.md`: mark finished tasks, note what's half-done and exactly where Nikhil stopped, and the next task.
3. Append to `docs/learning-log.md` a dated entry with:
   - What I built (1-3 lines)
   - Concepts I learned (each with a one-line plain-English meaning)
   - Mistakes I made and the fix
   - Questions still open
   - Interview line: one sentence he could say about today's work
4. Remind him of anything uncommitted, or work sitting on `main` instead of a branch.
5. Keep it short. Only edit files in `docs/`.
