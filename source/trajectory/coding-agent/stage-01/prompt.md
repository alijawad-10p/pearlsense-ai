# Coding-agent prompt: stage 1a, redaction gate

- Tool: Claude Code (VS Code extension)
- Source: user message in the current Claude Code session, copied verbatim from the session context
- Received: 2026-12-05 06:07 PKT
- Stage numbering: the user wrote "SPEC Stage 01"; this is SPEC §20 stage 1a (redaction). The earlier "Stage 1" request was filed as `stage-02` because its content matched SPEC stage 2.
- Review status: not yet reviewed
- The prompt text is between the `~~~~` fences below, unmodified. Later instructions in this stage are appended below with their own timestamps.

~~~~text
Implement SPEC Stage 01's redaction gate.

Build the minimal redaction registry, approval validation, masked-image handling and fail-closed checks. Add synthetic tests for approved, pending, missing and invalid records.

Do not inspect challenge images, access the challenge folder, create masks, call Gemini or build a UI. Do not modify extraction prompts.

Follow the existing architecture and document the work in a stage-01 trajectory prompt/outcome pair.

Run all checks. Do not stage or commit.
~~~~
