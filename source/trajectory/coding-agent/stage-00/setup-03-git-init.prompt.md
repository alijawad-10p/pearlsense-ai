# Coding-agent prompt: initialize Git repository (task 3)

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied verbatim from the session context
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified. The outcome is recorded separately in `setup-03-git-init.outcome.md`.

~~~~text
Initialize a Git repository in the existing project root (`pearlsense-ai`).

Before initializing, confirm there is no existing `.git` directory.

Then:
1. Run `git init`.
2. Verify `git status` and confirm `Challenge - 001/` is ignored.
3. Confirm the specification files and source structure appear as untracked files.

Do not stage or commit anything.

Save this exact prompt and a separate outcome record under `source/trajectory/coding-agent/stage-00/`, and update `source/trajectory/INDEX.md`.

Report the initialization result and Git status. Stop for review.
~~~~
