"""Trajectory sanitizer, index and check tests (SPEC §16.5, §16.6, §18.2).

Fake secrets, paths and image strings are assembled from pieces so this file holds
no scanner-like literal patterns.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

import export_trajectory as et

# ---- fake sensitive values, built piecewise --------------------------------------------------
FAKE_AIZA = "AI" + "za" + "B" * 35
FAKE_BEARER = "Bear" + "er " + "abcdefghij" * 3
FAKE_ENV_LINE = "GEMINI_API" + "_KEY=" + "not-a-real-value"
FAKE_B64 = "A" * 300
FAKE_IMAGE = "data:" + "image/png;" + "base64," + "AAAA"
USERS = "/" + "Users"
HOME = "/" + "home"
FIELD_NAME = "raw_response" + "_text"
JSON_FIELD = '"' + FIELD_NAME + '": "secret model text"'
ESCAPED_JSON_FIELD = '\\"' + FIELD_NAME + '\\": \\"secret model text\\"'


def fake_home_path(name: str, rest: str = "x/y.py") -> str:
    return f"{USERS}/{name}/{rest}"


HEADER = (
    "| "
    + " | ".join(et.INDEX_COLUMNS)
    + " |\n|"
    + "|".join("---" for _ in et.INDEX_COLUMNS)
    + "|\n"
)


def _row(
    file: str = "design/a.md",
    status: str = et.STATUS_PENDING,
    type_: str = "design",
    rid: str = "r1",
    reviewed: bool = False,
) -> str:
    by, on = ("Ali", "2026-12-05") if reviewed else ("", "")
    cells = [rid, "2026-12-05", type_, "00", file, "src", "n/a", "", status, by, on]
    return "| " + " | ".join(cells) + " |\n"


def _make(tmp_path: Path, rows: str, files: dict[str, str]) -> Path:
    traj = tmp_path / "trajectory"
    traj.mkdir(parents=True)
    (traj / "INDEX.md").write_text("# Index\n\n" + HEADER + rows, encoding="utf-8")
    for rel, content in files.items():
        path = traj / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return traj


def _make_with_exempt(tmp_path: Path) -> Path:
    return _make(
        tmp_path, _row(), {"design/a.md": "clean text\n", "README.md": "x", ".gitkeep": ""}
    )


def _exported_files(traj: Path) -> list[Path]:
    return [p for p in traj.rglob("*.md") if p.name != "INDEX.md"]


# ---------------------------------------------------------------- sanitizing


def test_sanitize_removes_images_base64_paths_and_secrets() -> None:
    text = (
        f"image {FAKE_IMAGE}\nblob {FAKE_B64}\nhome {fake_home_path('someone')}\n"
        f"key {FAKE_AIZA}\ntoken {FAKE_BEARER}\n{FAKE_ENV_LINE}\n"
    )
    clean, counts = et.sanitize_text(text, repo_root=Path("/nowhere"), home=Path("/nowhere2"))
    for leaked in ("base64,", FAKE_B64, "someone", FAKE_AIZA, "abcdefghij", "not-a-real-value"):
        assert leaked not in clean
    for marker in (
        "[REDACTED:image]",
        "[REDACTED:api_key]",
        "[REDACTED:bearer_token]",
        "[REDACTED:env_assignment]",
        "<home>",
    ):
        assert marker in clean
    assert counts["image"] == 1
    assert et.privacy_findings(clean) == []


def test_sanitize_maps_repo_and_home_paths_and_keeps_other_text() -> None:
    text = f"see /work/repo/source/app.py and {HOME}/dev/notes.txt, plain words stay verbatim"
    clean, _ = et.sanitize_text(text, repo_root=Path("/work/repo"), home=Path(f"{HOME}/dev"))
    assert clean == "see <repo>/source/app.py and <home>/notes.txt, plain words stay verbatim"


def test_sanitize_redacts_listed_literals() -> None:
    clean, counts = et.sanitize_text("value 123-456 here", extra_literals=["123-456"])
    assert clean == "value [REDACTED:listed_literal] here"
    assert counts["listed_literal"] == 1


@pytest.mark.parametrize("field", [JSON_FIELD, ESCAPED_JSON_FIELD], ids=["plain", "escaped"])
def test_sanitizer_redacts_the_raw_response_field_to_end_of_line(field: str) -> None:
    text = "before\n{" + field + ', "next": 1}\nafter'
    assert et.privacy_findings(text) == ["raw response field"]
    clean, counts = et.sanitize_text(text)
    assert "secret model text" not in clean
    assert "[REDACTED:raw_response_text]" in clean
    assert clean.startswith("before\n{")
    assert clean.endswith("\nafter")
    assert counts["raw_response_text"] == 1
    assert et.privacy_findings(clean) == []


@pytest.mark.parametrize("value", ["null", "123", "[1]", "{}", "true"])
def test_non_string_values_of_the_raw_field_are_findings(value: str) -> None:
    assert et.privacy_findings('{"' + FIELD_NAME + '": ' + value + "}") == ["raw response field"]


def test_the_bare_key_quoted_in_text_is_not_a_finding() -> None:
    quoted = f'Detect the JSON field `"{FIELD_NAME}":` rather than the phrase anywhere.'
    assert et.privacy_findings(quoted) == []
    clean, counts = et.sanitize_text(quoted)
    assert clean == quoted
    assert "raw_response_text" not in counts


def test_the_phrase_in_prose_is_not_a_finding() -> None:
    prose = f"The `{FIELD_NAME}` field is local only; the check looks for the JSON key."
    assert et.privacy_findings(prose) == []
    clean, counts = et.sanitize_text(prose)
    assert clean == prose
    assert "raw_response_text" not in counts


def test_render_transcript_drops_image_blocks_and_counts_what_it_omits() -> None:
    message = {
        "message": {
            "role": "user",
            "content": [
                {"type": "text", "text": "hello"},
                {"type": "image", "source": {"data": FAKE_B64}},
                {"type": "thinking", "thinking": "hidden"},
            ],
        },
        "timestamp": "2026-12-05T00:00:00Z",
    }
    other = {"type": "attachment", "content": "x"}
    raw = "\n".join(json.dumps(e) for e in (message, other, other, {"type": "last-prompt"}))
    rendered = et.render_transcript(raw)
    assert rendered.structured
    assert "hello" in rendered.text
    assert "[REDACTED:image]" in rendered.text
    assert "[REDACTED:unsupported_block:thinking]" in rendered.text
    assert FAKE_B64 not in rendered.text
    assert "hidden" not in rendered.text
    assert dict(rendered.omitted_entries) == {"attachment": 2, "last-prompt": 1}
    assert dict(rendered.replaced_blocks) == {"image": 1, "thinking": 1}


def test_export_notes_state_the_counts() -> None:
    rendered = et.render_transcript(json.dumps({"type": "attachment"}))
    notes = et.export_notes(rendered, Counter({"path": 3}))
    assert "attachment=1" in notes
    assert "path=3" in notes
    assert "not part of the original record" in notes


def test_render_transcript_keeps_plain_text() -> None:
    rendered = et.render_transcript("just a note\nsecond line")
    assert rendered.text == "just a note\nsecond line"
    assert not rendered.structured
    assert "Plain-text input" in et.export_notes(rendered, Counter())


# --------------------------------------------------------------------- INDEX


def test_upsert_adds_then_replaces_a_row(tmp_path: Path) -> None:
    index = tmp_path / "INDEX.md"
    row = dict.fromkeys(et.INDEX_COLUMNS, "x") | {"id": "id1", "status": et.STATUS_PENDING}
    et.upsert_index_row(index, row)
    et.upsert_index_row(index, row | {"source": "changed"})
    et.upsert_index_row(index, row | {"id": "id2"})
    rows, problems = et.parse_index(index.read_text(encoding="utf-8"))
    assert problems == []
    assert [r["id"] for r in rows] == ["id1", "id2"]
    assert rows[0]["source"] == "changed"


# --------------------------------------------------------------------- check


def test_clean_tree_passes_and_pending_is_only_a_warning(tmp_path: Path) -> None:
    errors, warnings = et.check_trajectory(_make_with_exempt(tmp_path))
    assert errors == []
    assert any("not yet reviewed" in w for w in warnings)


def test_strict_fails_on_pending_and_passes_when_reviewed(tmp_path: Path) -> None:
    errors, _ = et.check_trajectory(_make_with_exempt(tmp_path), strict=True)
    assert any("not yet reviewed" in e for e in errors)

    good = _make(
        tmp_path / "ok", _row(status=et.STATUS_REVIEWED, reviewed=True), {"design/a.md": "clean\n"}
    )
    assert et.check_trajectory(good, strict=True) == ([], [])


@pytest.mark.parametrize(
    ("content", "fragment"),
    [
        (FAKE_IMAGE, "image or base64"),
        ("x" + FAKE_B64, "base64"),
        (f"path {fake_home_path('someone')}", "home path"),
        (f"path {HOME}/someone/x", "home path"),
        ("{" + JSON_FIELD + "}", "raw response field"),
        (FAKE_AIZA, "secret pattern"),
        (FAKE_ENV_LINE, "secret pattern"),
    ],
)
def test_check_fails_on_privacy_problems(tmp_path: Path, content: str, fragment: str) -> None:
    traj = _make(tmp_path, _row(), {"design/a.md": content})
    errors, _ = et.check_trajectory(traj)
    assert any(fragment in e for e in errors), errors


def test_check_allows_the_phrase_in_prose(tmp_path: Path) -> None:
    traj = _make(tmp_path, _row(), {"design/a.md": f"the {FIELD_NAME} field is local only"})
    assert et.check_trajectory(traj)[0] == []


def test_check_fails_on_structural_problems(tmp_path: Path) -> None:
    traj = _make(tmp_path, _row(), {"design/a.md": "ok", "design/orphan.md": "ok"})
    assert any("orphan.md: no INDEX.md row" in e for e in et.check_trajectory(traj)[0])

    traj2 = _make(tmp_path / "b", _row(file="design/missing.md"), {})
    assert any("file not found" in e for e in et.check_trajectory(traj2)[0])

    traj3 = _make(tmp_path / "c", _row(status="done"), {"design/a.md": "ok"})
    assert any("invalid status" in e for e in et.check_trajectory(traj3)[0])

    traj4 = _make(tmp_path / "d", _row(type_="chat"), {"design/a.md": "ok"})
    assert any("invalid type" in e for e in et.check_trajectory(traj4)[0])

    traj5 = _make(tmp_path / "e", _row(status=et.STATUS_REVIEWED), {"design/a.md": "ok"})
    assert any("reviewed without" in e for e in et.check_trajectory(traj5)[0])


def test_check_fails_on_binary_files_and_missing_index(tmp_path: Path) -> None:
    traj = _make(tmp_path, _row(), {"design/a.md": "ok"})
    (traj / "design" / "pic.png").write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe\x00")
    assert any("not UTF-8" in e for e in et.check_trajectory(traj)[0])

    empty = tmp_path / "empty"
    empty.mkdir()
    assert et.check_trajectory(empty)[0] == ["INDEX.md is missing"]


def test_gap_rows_need_no_file(tmp_path: Path) -> None:
    traj = _make(tmp_path, _row(file="-", type_="gap"), {})
    assert et.check_trajectory(traj)[0] == []


# ------------------------------------------------------------------ real tree


def test_real_trajectory_passes_the_normal_check() -> None:
    errors, _ = et.check_trajectory()
    assert errors == []


# ------------------------------------------------------------------- commands


def test_cli_check_exit_codes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(et, "TRAJECTORY_DIR", _make_with_exempt(tmp_path))
    assert et.main(["check"]) == 0
    assert et.main(["check", "--strict"]) == 1


def _raw_session(tmp_path: Path) -> Path:
    raw = tmp_path / "raw.jsonl"
    entries = [
        {"message": {"role": "user", "content": f"hi {fake_home_path('zed')}"}},
        {"type": "attachment", "content": "dropped"},
    ]
    raw.write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")
    return raw


def test_transcript_command_writes_file_notes_and_pending_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    traj = _make(tmp_path, "", {})
    monkeypatch.setattr(et, "TRAJECTORY_DIR", traj)
    args = ["transcript", str(_raw_session(tmp_path)), "--stage", "00", "--type", "implementation"]
    assert et.main(args) == 0
    (written,) = (traj / "coding-agent" / "stage-00" / "sessions").glob("*-implementation-*.md")
    text = written.read_text(encoding="utf-8")
    assert "zed" not in text
    assert "attachment=1" in text
    assert "Export notes" in capsys.readouterr().out
    rows, _ = et.parse_index((traj / "INDEX.md").read_text(encoding="utf-8"))
    assert [(r["type"], r["status"]) for r in rows] == [("implementation", et.STATUS_PENDING)]
    assert et.check_trajectory(traj)[0] == []


def test_design_command_sanitizes_and_indexes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    traj = _make(tmp_path, "", {})
    monkeypatch.setattr(et, "TRAJECTORY_DIR", traj)
    raw = tmp_path / "chat.txt"
    raw.write_text(f"planning notes\n{FAKE_AIZA}\nin {fake_home_path('zed')}\n", encoding="utf-8")
    assert et.main(["design", str(raw)]) == 0
    (written,) = (traj / "design").glob("*-design-*.md")
    text = written.read_text(encoding="utf-8")
    assert "planning notes" in text
    assert FAKE_AIZA not in text
    assert "zed" not in text
    assert "Plain-text input" in text
    rows, _ = et.parse_index((traj / "INDEX.md").read_text(encoding="utf-8"))
    assert [(r["type"], r["stage"], r["status"]) for r in rows] == [
        ("design", "design", et.STATUS_PENDING)
    ]


@pytest.mark.parametrize("command", ["design", "transcript"])
def test_redact_list_removes_listed_literals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    traj = _make(tmp_path, "", {})
    monkeypatch.setattr(et, "TRAJECTORY_DIR", traj)
    raw = tmp_path / "raw.txt"
    raw.write_text("account 0042-1234-5678 and more text\n", encoding="utf-8")
    listed = tmp_path / "literals.txt"
    listed.write_text("0042-1234-5678\n\n", encoding="utf-8")
    args = [command, str(raw), "--redact-list", str(listed)]
    if command == "transcript":
        args += ["--stage", "00", "--type", "testing"]
    assert et.main(args) == 0
    (written,) = _exported_files(traj)
    text = written.read_text(encoding="utf-8")
    assert "0042-1234-5678" not in text
    assert "[REDACTED:listed_literal]" in text
    assert "listed_literal=1" in text


def test_export_is_refused_when_findings_remain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    traj = _make(tmp_path, "", {})
    monkeypatch.setattr(et, "TRAJECTORY_DIR", traj)
    # A broken sanitizer that leaves everything in place.
    monkeypatch.setattr(et, "sanitize_text", lambda text, **_: (text, Counter()))
    raw = tmp_path / "chat.txt"
    raw.write_text(f"oops {FAKE_AIZA}\n", encoding="utf-8")
    assert et.main(["design", str(raw)]) == 1
    assert "export refused" in capsys.readouterr().out
    assert _exported_files(traj) == []
    assert et.parse_index((traj / "INDEX.md").read_text(encoding="utf-8"))[0] == []
