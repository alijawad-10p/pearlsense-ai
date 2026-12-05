"""Sanitize, index and check AI interaction records (SPEC §16.5).

Subcommands:
    transcript <raw file> --stage NN --type <type>   sanitize a coding-agent session
    design <raw file>                                 sanitize an exported planning chat
    check [--strict]                                  scan source/trajectory/

``check`` fails on structural and privacy problems and only warns about records
that are still ``sanitized-pending-review``. ``check --strict`` also fails on any
record that is not ``reviewed``. No tool here marks a record ``reviewed``; that is
Ali's decision. The ``api`` subcommand arrives with the extractor (stage 4).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from config import REPO_ROOT, TRAJECTORY_DIR

INDEX_COLUMNS: tuple[str, ...] = (
    "id",
    "date",
    "type",
    "stage",
    "file",
    "source",
    "prompt_versions",
    "git_commit",
    "status",
    "reviewed_by",
    "reviewed_on",
)
RECORD_TYPES = frozenset(
    {
        "design",
        "implementation",
        "debugging",
        "code-review",
        "testing",
        "evaluation",
        "runtime-export",
        "gap",
    }
)
TRANSCRIPT_TYPES = ("implementation", "debugging", "code-review", "testing")
STATUS_PENDING = "sanitized-pending-review"
STATUS_REVIEWED = "reviewed"
VALID_STATUSES = frozenset({STATUS_PENDING, STATUS_REVIEWED})
#: Files that need no INDEX row.
EXEMPT_NAMES = frozenset({"INDEX.md", "README.md", ".gitkeep"})

_IMAGE_DATA = re.compile(r"data:image/[A-Za-z0-9.+-]+;base64,[A-Za-z0-9+/=]+")
_BASE64_RUN = re.compile(r"[A-Za-z0-9+/]{200,}={0,2}")
_HOME_PATH = re.compile(r"(?:/Users|/home)/[^/\s\"'`)\]>]+|[A-Za-z]:\\Users\\[^\\\s\"'`)]+")
# The JSON field with a value (plain or backslash-escaped quotes). Neither the phrase in prose
# nor the bare key quoted in text (no value after the colon) is a finding.
_RAW_VALUE_START = r'(?=\\?"|null\b|true\b|false\b|[\[{\d-])'
_RAW_KEY = r'\\?"raw_response_text\\?"\s*:\s*'
_RAW_RESPONSE_FIELD = re.compile(_RAW_KEY + _RAW_VALUE_START)
_RAW_RESPONSE_LINE = re.compile(_RAW_KEY + _RAW_VALUE_START + r"[^\n]*")

#: (reason, pattern). Patterns are deliberately broad; false positives are cheap.
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("api_key", re.compile(r"AIza[0-9A-Za-z_\-]{35}")),
    ("api_key", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}")),
    ("api_key", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}")),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{20,}")),
    (
        "env_assignment",
        re.compile(
            r"(?m)^[ \t]*(?:export[ \t]+)?[A-Z][A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)"
            r"[ \t]*=[ \t]*\S+"
        ),
    ),
)


# ---------------------------------------------------------------- sanitizing


def sanitize_text(
    text: str,
    *,
    repo_root: Path = REPO_ROOT,
    home: Path | None = None,
    extra_literals: Sequence[str] = (),
) -> tuple[str, Counter[str]]:
    """Redact images, base64, secrets, absolute paths and listed literals.

    Everything else is kept verbatim. Each redaction is marked
    ``[REDACTED:<reason>]`` (paths become ``<repo>`` and ``<home>``). Returns the
    cleaned text and a count per reason.
    """
    counts: Counter[str] = Counter()

    def swap(pattern: re.Pattern[str], replacement: str, reason: str, value: str) -> str:
        value, n = pattern.subn(replacement, value)
        counts[reason] += n
        return value

    text = swap(_RAW_RESPONSE_LINE, "[REDACTED:raw_response_text]", "raw_response_text", text)
    text = swap(_IMAGE_DATA, "[REDACTED:image]", "image", text)
    text = swap(_BASE64_RUN, "[REDACTED:base64]", "base64", text)
    for reason, pattern in SECRET_PATTERNS:
        text = swap(pattern, f"[REDACTED:{reason}]", reason, text)
    for literal in extra_literals:
        if literal:
            counts["listed_literal"] += text.count(literal)
            text = text.replace(literal, "[REDACTED:listed_literal]")
    for root, label in ((str(repo_root), "<repo>"), (str(home or Path.home()), "<home>")):
        counts["path"] += text.count(root)
        text = text.replace(root, label)
    text = swap(_HOME_PATH, "<home>", "path", text)
    return text, +counts


@dataclass(frozen=True)
class Rendered:
    """A rendered session plus what the renderer left out or replaced."""

    text: str
    structured: bool
    omitted_entries: Counter[str] = field(default_factory=Counter)
    replaced_blocks: Counter[str] = field(default_factory=Counter)


def _block_to_markdown(block: Any, replaced: Counter[str]) -> str:
    if isinstance(block, str):
        return block
    if not isinstance(block, Mapping):
        return json.dumps(block, ensure_ascii=False)
    kind = block.get("type")
    if kind == "text":
        return str(block.get("text", ""))
    if kind == "image":
        replaced["image"] += 1
        return "[REDACTED:image]"
    if kind == "tool_use":
        payload = json.dumps(block.get("input", {}), ensure_ascii=False, indent=2)
        return f"**tool call: {block.get('name', '?')}**\n\n```json\n{payload}\n```"
    if kind == "tool_result":
        content = block.get("content", "")
        if isinstance(content, list):
            content = "\n".join(_block_to_markdown(item, replaced) for item in content)
        return f"**tool result**\n\n```\n{content}\n```"
    replaced[str(kind)] += 1
    return f"[REDACTED:unsupported_block:{kind}]"


def render_transcript(raw: str) -> Rendered:
    """Turn a raw session (JSON lines of messages, or plain text) into Markdown.

    Entries that are not conversation messages are omitted, and unsupported content
    blocks are replaced by markers. Both are counted so the export can say so.
    """
    entries: list[Mapping[str, Any]] = []
    for line in (line for line in raw.splitlines() if line.strip()):
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            return Rendered(raw, structured=False)
        if not isinstance(parsed, Mapping):
            return Rendered(raw, structured=False)
        entries.append(parsed)
    omitted: Counter[str] = Counter()
    replaced: Counter[str] = Counter()
    parts: list[str] = []
    for entry in entries:
        message = entry.get("message")
        if not isinstance(message, Mapping):
            omitted[str(entry.get("type", "?"))] += 1
            continue
        role = str(message.get("role", entry.get("type", "?")))
        stamp = f" ({entry['timestamp']})" if "timestamp" in entry else ""
        content = message.get("content", "")
        blocks = content if isinstance(content, list) else [content]
        body = "\n\n".join(_block_to_markdown(b, replaced) for b in blocks)
        parts.append(f"## {role}{stamp}\n\n{body}")
    return Rendered("\n\n".join(parts) + "\n", True, omitted, replaced)


def export_notes(rendered: Rendered, redactions: Counter[str]) -> str:
    """A labelled header saying what the export omitted, replaced and redacted."""

    def fmt(counts: Counter[str]) -> str:
        return ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "none"

    lines = [
        "> **Export notes** (added by `export_trajectory.py`; not part of the original record)"
    ]
    if rendered.structured:
        lines.append(
            f"> - Entries omitted because they are not conversation messages: "
            f"{fmt(rendered.omitted_entries)}"
        )
        lines.append(f"> - Content blocks replaced by markers: {fmt(rendered.replaced_blocks)}")
    else:
        lines.append("> - Plain-text input: nothing omitted or replaced at the structure level")
    lines.append(f"> - Text redactions by reason: {fmt(redactions)}")
    return "\n".join(lines) + "\n\n"


def privacy_findings(text: str) -> list[str]:
    """Return a label for every privacy problem found in ``text`` (empty means clean)."""
    found = [
        label
        for label, pattern in (
            ("image or base64 data", _IMAGE_DATA),
            ("long base64 run", _BASE64_RUN),
            ("absolute home path", _HOME_PATH),
            ("raw response field", _RAW_RESPONSE_FIELD),
        )
        if pattern.search(text)
    ]
    found.extend(f"secret pattern ({r})" for r, p in SECRET_PATTERNS if p.search(text))
    return found


# --------------------------------------------------------------------- INDEX


def parse_index(text: str) -> tuple[list[dict[str, str]], list[str]]:
    """Return the table rows as dicts and a list of structural problems."""
    rows: list[dict[str, str]] = []
    problems: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if cells[0] == "id" or set(stripped) <= set("|-: "):
            continue
        if len(cells) != len(INDEX_COLUMNS):
            problems.append(f"INDEX.md line {number}: expected {len(INDEX_COLUMNS)} columns")
            continue
        rows.append(dict(zip(INDEX_COLUMNS, cells, strict=True)))
    return rows, problems


def _format_row(row: Mapping[str, str]) -> str:
    cells = [row.get(c, "").replace("|", "/") for c in INDEX_COLUMNS]
    return "| " + " | ".join(cells) + " |"


def upsert_index_row(index_path: Path, row: Mapping[str, str]) -> None:
    """Insert a row, or replace the row with the same id. Creates the file if needed."""
    header = "| " + " | ".join(INDEX_COLUMNS) + " |"
    divider = "|" + "|".join("---" for _ in INDEX_COLUMNS) + "|"
    text = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
    if header not in text:
        text = (text.rstrip("\n") + "\n\n" if text.strip() else "# Trajectory index\n\n") + (
            header + "\n" + divider + "\n"
        )
    lines = text.rstrip("\n").split("\n")
    new_line = _format_row(row)
    for i, line in enumerate(lines):
        if line.startswith(f"| {row['id']} |"):
            lines[i] = new_line
            break
    else:
        lines.append(new_line)
    index_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------- check


def check_trajectory(
    trajectory_dir: Path = TRAJECTORY_DIR, *, strict: bool = False
) -> tuple[list[str], list[str]]:
    """Scan the trajectory. Returns ``(errors, warnings)``; errors make the check fail."""
    errors: list[str] = []
    warnings: list[str] = []
    index_path = trajectory_dir / "INDEX.md"
    rows: list[dict[str, str]] = []
    if index_path.exists():
        rows, problems = parse_index(index_path.read_text(encoding="utf-8"))
        errors.extend(problems)
    else:
        errors.append("INDEX.md is missing")

    indexed = {row["file"] for row in rows if row["file"] not in ("", "-")}
    for path in sorted(p for p in trajectory_dir.rglob("*") if p.is_file()):
        rel = path.relative_to(trajectory_dir).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"{rel}: not UTF-8 text (binary or image data)")
            continue
        errors.extend(f"{rel}: contains {label}" for label in privacy_findings(text))
        if path.name not in EXEMPT_NAMES and rel not in indexed:
            errors.append(f"{rel}: no INDEX.md row")

    for row in rows:
        label = row["id"] or "<no id>"
        if row["status"] not in VALID_STATUSES:
            errors.append(f"INDEX row {label}: invalid status {row['status']!r}")
        if row["type"] not in RECORD_TYPES:
            errors.append(f"INDEX row {label}: invalid type {row['type']!r}")
        file_cell = row["file"]
        if row["type"] != "gap" and file_cell in ("", "-"):
            errors.append(f"INDEX row {label}: no file")
        elif file_cell not in ("", "-") and not (trajectory_dir / file_cell).is_file():
            errors.append(f"INDEX row {label}: file not found: {file_cell}")
        if row["status"] == STATUS_PENDING:
            (errors if strict else warnings).append(f"INDEX row {label}: not yet reviewed")
        elif row["status"] == STATUS_REVIEWED and not (row["reviewed_by"] and row["reviewed_on"]):
            errors.append(f"INDEX row {label}: reviewed without reviewed_by and reviewed_on")
    return errors, warnings


# ------------------------------------------------------------------ commands


def _short_id(raw_bytes: bytes) -> str:
    return hashlib.sha256(raw_bytes).hexdigest()[:8]


def _export(
    raw_file: Path,
    *,
    kind: str,
    stage: str,
    out_dir: Path,
    extra_literals: Sequence[str],
    trajectory_dir: Path,
    today: str,
) -> Path | None:
    """Sanitize one raw export. Returns the written file, or None if it was refused.

    The sanitized text is scanned before anything is written; a finding means the
    sanitizer missed something, so nothing is written or indexed. After writing, the
    whole trajectory is checked and any error is reported as a failure.
    """
    raw_bytes = raw_file.read_bytes()
    rendered = render_transcript(raw_bytes.decode("utf-8", errors="replace"))
    clean, counts = sanitize_text(rendered.text, extra_literals=extra_literals)
    final = export_notes(rendered, counts) + clean
    findings = privacy_findings(final)
    if findings:
        print(f"error: export refused, sanitized text still contains: {', '.join(findings)}")
        return None
    short = _short_id(raw_bytes)
    out_path = out_dir / f"{today}-{kind}-{short}.md"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path.write_text(final, encoding="utf-8")
    upsert_index_row(
        trajectory_dir / "INDEX.md",
        {
            "id": f"{stage}-{kind}-{short}",
            "date": today,
            "type": kind,
            "stage": stage,
            "file": out_path.relative_to(trajectory_dir).as_posix(),
            "source": f"raw export, sha256 {hashlib.sha256(raw_bytes).hexdigest()[:12]}",
            "prompt_versions": "n/a",
            "git_commit": "",
            "status": STATUS_PENDING,
        },
    )
    print(f"wrote {out_path.relative_to(trajectory_dir)}")
    notes = export_notes(rendered, counts).strip().splitlines()
    print("\n".join(line.removeprefix("> ") for line in notes))
    errors, _ = check_trajectory(trajectory_dir)
    for message in errors:
        print(f"error: {message}")
    return None if errors else out_path


def _read_literals(path: Path | None) -> list[str]:
    if path is None:
        return []
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point. Returns the process exit code."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else "")
    sub = parser.add_subparsers(dest="command", required=True)

    p_tr = sub.add_parser("transcript", help="sanitize a coding-agent session transcript")
    p_tr.add_argument("raw_file", type=Path)
    p_tr.add_argument("--stage", required=True, help="stage label, e.g. 00, 1a, 9b, 11")
    p_tr.add_argument("--type", required=True, choices=TRANSCRIPT_TYPES, dest="kind")
    p_tr.add_argument("--redact-list", type=Path, help="file of literal strings to redact")

    p_de = sub.add_parser("design", help="sanitize an exported planning conversation")
    p_de.add_argument("raw_file", type=Path)
    p_de.add_argument("--redact-list", type=Path, help="file of literal strings to redact")

    p_ck = sub.add_parser("check", help="scan source/trajectory/")
    p_ck.add_argument("--strict", action="store_true", help="also fail on unreviewed records")

    args = parser.parse_args(argv)
    today = datetime.now(UTC).strftime("%Y-%m-%d")

    if args.command == "check":
        errors, warnings = check_trajectory(TRAJECTORY_DIR, strict=args.strict)
        for message in warnings:
            print(f"warning: {message}")
        for message in errors:
            print(f"error: {message}")
        mode = "strict" if args.strict else "normal"
        print(f"check ({mode}): {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1 if errors else 0

    literals = _read_literals(args.redact_list)
    if args.command == "transcript":
        out_dir = TRAJECTORY_DIR / "coding-agent" / f"stage-{args.stage}" / "sessions"
        written = _export(
            args.raw_file,
            kind=args.kind,
            stage=args.stage,
            out_dir=out_dir,
            extra_literals=literals,
            trajectory_dir=TRAJECTORY_DIR,
            today=today,
        )
    else:
        written = _export(
            args.raw_file,
            kind="design",
            stage="design",
            out_dir=TRAJECTORY_DIR / "design",
            extra_literals=literals,
            trajectory_dir=TRAJECTORY_DIR,
            today=today,
        )
    if written is None:
        return 1
    print("status is sanitized-pending-review; Ali must review before it is committed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
