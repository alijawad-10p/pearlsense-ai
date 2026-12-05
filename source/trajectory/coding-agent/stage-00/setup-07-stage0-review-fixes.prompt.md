# Coding-agent prompt: fix the stage 0 review findings (task 7)

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied verbatim from the session context
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified. The outcome is recorded separately in `setup-07-stage0-review-fixes.outcome.md`.

~~~~text
Fix the Stage 0 review findings:

1. Update repository hygiene tests to inspect `git ls-files -z --cached --others --exclude-standard`, not only tracked files.
2. Make the transcript sanitizer detect the JSON field `"raw_response_text":` rather than that phrase anywhere. Run privacy checks on transcript and design exports before reporting success.
3. Add tests for `load_settings(env=None)`, the `design` command and `--redact-list`.
4. Build fake secrets, paths and image strings in tests without leaving scanner-like literal patterns.
5. Document transcript entries or content blocks omitted during export, including counts.
6. Remove redundant `.gitkeep` files where real files now exist.

Also identify the correct GitHub noreply email using the authenticated GitHub account, but do not change Git configuration.

Do not mark trajectory records reviewed, stage, commit or push. Do not inspect challenge images or modify the challenge folder.

Run pytest, Ruff, formatting, mypy and normal trajectory checks. Report actual results, remaining issues and the final proposed commit file list.
~~~~
