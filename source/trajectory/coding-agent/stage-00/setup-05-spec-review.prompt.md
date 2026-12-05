# Coding-agent prompt: review SPEC.md and IMPLEMENTATION_PROMPT.md (task 5)

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied verbatim from the session context
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified. The outcome is recorded separately in `setup-05-spec-review.outcome.md`.

~~~~text
Read `SPEC.md` and `IMPLEMENTATION_PROMPT.md` completely.

Identify:
1. Contradictions between the two documents.
2. Unresolved technical or architectural decisions.
3. Missing requirements or acceptance criteria.
4. Risks, unnecessary complexity, or unrealistic implementation steps.

Do not modify either file or start implementation.

Save this prompt verbatim and a separate outcome record under `source/trajectory/coding-agent/stage-00/`, then update `source/trajectory/INDEX.md`.

Return concise findings, grouped into blockers, decisions needed, and recommendations. Reference the relevant sections.
~~~~
