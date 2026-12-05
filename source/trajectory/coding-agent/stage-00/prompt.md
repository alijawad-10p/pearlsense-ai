# Stage 00 prompt record (foundation)

Verbatim instructions given to the coding agent (Claude Code) for stage 00, in the order given. Each entry is copied from the session context without edits. The stage's governing instruction document is `IMPLEMENTATION_PROMPT.md` at the repository root; its SHA-256 when the stage was executed was `b1782cb48f08a8192c3c266944bfd6ff1062e3f4bf7d73618f7c3d2af88b638e`.

Timestamps: only the third entry's time was captured (UTC, approximate, taken when the agent started executing it). The earlier two were given on 2026-12-05; their exact times were not captured. The repository-setup prompts that preceded stage 00 are kept separately as `setup-01` to `setup-06`.

Review status: not yet reviewed (see `../../INDEX.md`).

## Entry 1: environment inspection (2026-12-05, time not captured)

~~~~text
Begin Stage 0 from `IMPLEMENTATION_PROMPT.md`.

First inspect the repository, Git status, existing project structure and Python environment. Verify whether Python 3.12 is available and report the exact versions.

Do not inspect challenge images or their contents. Do not install dependencies, create or modify files, stage, commit or push anything yet.

Report the environment findings, any discrepancies with the specification, and the next required Stage 0 actions. Keep it concise.
~~~~

## Entry 2: Python 3.12 installation (2026-12-05, time not captured)

~~~~text
Install Python 3.12 using Homebrew (`brew install python@3.12`).

Verify:
- `python3.12 --version`
- `python3.12 -m venv` works
- Python 3.12 is available at the expected Homebrew path.

Do not install project dependencies or create the project virtual environment yet. Do not modify project files, stage, commit or push.

Report the installation result and exact Python path.
~~~~

## Entry 3: Stage 0 execution (2026-12-05T00:25Z, approximate)

The message ended with a stray single quote on its own line after the pasted text; it is shown below as it appeared.

~~~~text
Execute Stage 0 from `IMPLEMENTATION_PROMPT.md`, using `/opt/homebrew/bin/python3.12` explicitly.

- Verify the existing structure and create only missing files.
- Create the project virtual environment under `source/`.
- Install compatible, pinned dependencies required by the specification.
- Implement the Stage 0 configuration, templates, trajectory tooling and tests.
- Record the actual Python and dependency versions.
- Run the required tests, Ruff and mypy checks.

Follow the existing architecture and keep the implementation minimal. Do not inspect challenge images or their contents. Do not modify the challenge folder, stage, commit or push.

When finished, report changed files, dependency versions, test results, lint/type-check results and any unresolved issues. Do not commit.
~~~~

'
