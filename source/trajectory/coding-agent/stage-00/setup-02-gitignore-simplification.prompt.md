# Coding-agent prompt: simplify .gitignore and record prompt history (task 2)

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied verbatim from the session context
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified. The outcome is recorded separately in `setup-02-gitignore-simplification.outcome.md`.

~~~~text
The initial repository setup is complete. You created the directory structure and `.gitignore`, without initializing Git or modifying `SPEC.md`, `IMPLEMENTATION_PROMPT.md`, or `Challenge - 001/`.

I reviewed the `.gitignore` and want to simplify it. We don't need an extensive list of anticipated files. Replace its contents with this minimal version:

```gitignore
# Challenge materials and private data
/Challenge - 001/
/source/data/challenge/
/source/.masked/

# Environment and secrets
.env
.env.*
!.env.example
**/.env
**/.env.*
!**/.env.example
.streamlit/secrets.toml

# Python
.venv/
__pycache__/
*.py[cod]
.pytest_cache/

# Local logs and caches
/source/logs/
/source/.cache/
*.log

# Local files
.DS_Store
.vscode/
.idea/
```

### Prompt history requirement

The challenge requires us to submit the prompts and commands used with AI coding tools as part of the development history.

For this task:

1. Save my complete prompt from this follow-up verbatim under `source/trajectory/coding-agent/`.
2. Also preserve the original repository setup prompt from the previous task, if it is available in the current Claude Code session history. Do not reconstruct it if the exact wording is unavailable.
3. Keep these as separate, clearly named Markdown files.
4. Do not replace the original prompts with summaries or polished versions.
5. Record the outcome separately from the original prompts. Do not claim that a command succeeded unless you verified it.

### Scope and verification

- Modify only `.gitignore` and the required trajectory records.
- Do not change the directory structure or application files.
- Do not initialize Git, stage, or commit anything.
- Do not modify `SPEC.md`, `IMPLEMENTATION_PROMPT.md`, or `Challenge - 001/`.
- Verify that challenge materials, nested environment files, Python caches, and local logs are ignored.
- Verify that `.env.example`, source code, tests, output CSVs, and sanitized trajectory records remain trackable.

At the end, show me the final `.gitignore`, the trajectory files created, and the verification results. Then stop and wait for my review. Do not proceed with implementation.
~~~~
