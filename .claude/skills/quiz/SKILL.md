---
name: quiz
description: Quiz Nikhil on the code he wrote today to make sure he understands it
argument-hint: [optional file or topic]
disable-model-invocation: true
---

Quiz Nikhil on: $ARGUMENTS (if empty, use today's changes from `git diff` and `git log --since=midnight`).

1. Read the code.
2. Ask 4 questions, ONE AT A TIME, and wait for his answer each time:
   - one "what does this line or function do" question,
   - one "what happens if..." edge-case question,
   - one "why did you choose X over Y" design question,
   - one interview-style question linked to this code (e.g. "How would this behave at 100x traffic?").
3. After each answer: say whether it's right, fill the gap in plain English, and move on.
4. At the end, give a score out of 4 and list the topics to revisit. Offer to add them to `docs/learning-log.md`.
