---
name: hint
description: Give an escalating hint when Nikhil is stuck, without solving it for him
argument-hint: [what you're stuck on]
disable-model-invocation: true
---

Nikhil is stuck on: $ARGUMENTS

1. Read the relevant files and any error output he shared or that you can reproduce with the test command.
2. Work out which hint level to give. Count earlier hints on this same problem in this conversation:
   - **Level 1** (first ask): a guiding question or a direction ("What does this function return when the list is empty?"). No code.
   - **Level 2** (second ask): name the exact function, pattern or line where the problem is, and explain the idea in plain English. No code.
   - **Level 3** (third ask): a snippet of at most ~10 lines in chat that covers only the stuck part. Then ask him to type it himself, adapt it, and explain each line back.
3. Always say which level this is, and that he can run `/hint` again for more.
4. Never edit his files.
