# Coding-agent prompt: repository setup (task 1)

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied verbatim from the session context
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified. The outcome is recorded separately in `setup-01-repository-structure.outcome.md`.

~~~~text
We are doing repository setup only. Do not begin application development.

I want you to prepare the existing `pearlsense-ai` directory for implementation by creating the agreed project structure and configuring Git hygiene.

### 1. Inspect first
- Confirm the current working directory is `pearlsense-ai`.
- Inspect all existing files and folders.
- Check `git status`, current branch, tracked files and existing `.gitignore`.
- Read `SPEC.md` only to understand the intended project structure.
- Preserve all existing files and challenge materials.

### 2. Create the project structure

Use the structure defined in `SPEC.md`, adapting it to the existing repository.

At minimum, prepare:

```text
pearlsense-ai/
├── Challenge - 001/              # Existing challenge materials
├── source/
│   ├── prompts/
│   ├── data/
│   │   ├── templates/
│   │   └── challenge/
│   │       ├── train/
│   │       └── test/
│   ├── tests/
│   ├── eval/
│   ├── assets/
│   ├── logs/
│   ├── trajectory/
│   └── .cache/
├── output/
├── demo/
├── SPEC.md
├── IMPLEMENTATION_PROMPT.md
├── README.md
└── .gitignore
```

Also create any additional empty directories explicitly required by the project structure in `SPEC.md`.

Use `.gitkeep` only where needed to preserve empty directories.

### 3. Configure `.gitignore`

This is particularly important.

Ensure Git ignores:
- The entire existing `Challenge - 001/` directory.
- All challenge bill images and private datasets.
- `.env` and all environment files except `.env.example`.
- Python virtual environments and cache files.
- `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`.
- API logs and raw AI interaction records.
- `source/.cache/`, `source/.masked/` and `source/logs/`.
- Local development artifacts and generated temporary files.
- OS and IDE-specific files.

Do not ignore:
- `SPEC.md`
- `IMPLEMENTATION_PROMPT.md`
- `README.md`
- `.env.example`
- Source code
- Tests
- Sanitized trajectory records after review
- Required submission CSVs under `output/`
- Demo deliverables

Make sure the ignore rules do not accidentally exclude legitimate source files or submission outputs.

### 4. Verify repository hygiene

After creating the structure:

- Run `git status --short`.
- Verify that `Challenge - 001/` is ignored.
- Verify that `.env` and other sensitive paths are ignored.
- Verify that legitimate project files remain trackable.
- Check whether any challenge materials are already tracked by Git. If so, report them. Do not untrack or delete anything without asking me.
- Do not stage or commit anything.

### 5. Strict scope restrictions

For this task, do NOT:
- Implement Python modules or application logic.
- Install dependencies or create a virtual environment.
- Configure Gemini or make API calls.
- Generate or modify CSV files.
- Implement the UI.
- Modify `SPEC.md` or `IMPLEMENTATION_PROMPT.md`.
- Move, rename or delete existing challenge materials.
- Start any implementation stages described in `IMPLEMENTATION_PROMPT.md`.

### 6. Final report

Show me:
1. The resulting directory tree.
2. The complete `.gitignore`.
3. Git status and verification results.
4. Any existing tracked files that require attention.
5. Anything you couldn't safely configure.

Stop after this setup. Wait for my review before proceeding to implementation.
~~~~
