"""Automatic redaction workflow tests (SPEC §8.3-8.5, R1-R7). Synthetic images, mocked OCR."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

import pytest
from PIL import Image

import pii_detect
import redaction
from config import RedactionError
from pii_detect import Candidate
from redaction import Entry, PreviewImage, RedactionConfig, Region

SHA = "b" * 64


def image(size: tuple[int, int] = (200, 120)) -> Image.Image:
    img = Image.new("RGB", size, (180, 140, 90))
    for x in range(0, size[0], 4):
        img.putpixel((x, 5), (20, 60, 200))
    return img


def fake_detect(
    boxes: list[tuple[int, int, int, int]], reason: str = "person_name"
) -> Callable[[Image.Image], list[Candidate]]:
    def run(_image: Image.Image) -> list[Candidate]:
        return [Candidate(b, reason, "test") for b in boxes]

    return run


def skeleton(size: tuple[int, int] = (200, 120)) -> Entry:
    return Entry(original_sha256=SHA, width=size[0], height=size[1], reviewed=False, regions=[])


def patch_detect(monkeypatch: pytest.MonkeyPatch, boxes: list[tuple[int, int, int, int]]) -> None:
    monkeypatch.setattr(pii_detect, "detect_image", fake_detect(boxes))


def preview_of(entry: Entry, img: Image.Image | None = None, *, grid: bool = False) -> PreviewImage:
    return redaction.preview(img or image(), entry.original_sha256, "bill1", entry, grid=grid)


# --------------------------------------------------------------- propose / correct


def test_propose_adds_unreviewed_regions(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_detect(monkeypatch, [(10, 10, 50, 30)])
    entry = redaction.propose(image(), SHA)
    assert entry.reviewed is False and entry.reviewed_by is None
    assert [r.box for r in entry.regions] == [(10, 10, 50, 30)]


def test_propose_is_idempotent_and_keeps_earlier_corrections(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    patch_detect(monkeypatch, [(10, 10, 50, 30)])
    first = redaction.propose(image(), SHA)
    manual = redaction.correct(first, add=[Region(box=(60, 60, 90, 80), reason="address")])
    again = redaction.propose(image(), SHA, manual)
    assert [r.box for r in again.regions] == [(10, 10, 50, 30), (60, 60, 90, 80)]


def test_propose_never_touches_an_approved_entry(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_detect(monkeypatch, [(10, 10, 50, 30)])
    entry = redaction.approve(skeleton(), preview_of(skeleton()))
    with pytest.raises(RedactionError, match="already approved"):
        redaction.propose(image(), SHA, entry)


def test_propose_rejects_a_hash_mismatch_and_bad_hashes(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_detect(monkeypatch, [])
    with pytest.raises(RedactionError, match="does not match"):
        redaction.propose(image(), "c" * 64, skeleton())
    with pytest.raises(RedactionError, match="64 lowercase hex"):
        redaction.propose(image(), "xyz")


def test_propose_fails_closed_when_detection_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(_image: Image.Image) -> list[Candidate]:
        raise RedactionError("PII detection failed")

    monkeypatch.setattr(pii_detect, "detect_image", boom)
    with pytest.raises(RedactionError, match="PII detection failed"):
        redaction.propose(image(), SHA)


def test_correct_adds_removes_and_withdraws_approval() -> None:
    base = Entry(
        original_sha256=SHA, width=200, height=120, reviewed=False,
        regions=[
            Region(box=(1, 1, 20, 20), reason="gps"),
            Region(box=(30, 30, 60, 60), reason="phone"),
        ],
    )  # fmt: skip
    approved = redaction.approve(base, preview_of(base))
    changed = redaction.correct(
        approved, add=[Region(box=(70, 70, 90, 90), reason="email")], remove=[0]
    )
    assert changed.reviewed is False and changed.reviewed_regions_sha256 is None
    assert [r.reason for r in changed.regions] == ["phone", "email"]


def test_correct_rejects_a_bad_index() -> None:
    with pytest.raises(RedactionError, match="no region at index 3"):
        redaction.correct(skeleton(), remove=[3])


# --------------------------------------------------------------- preview and approval


def test_a_preview_is_never_sendable() -> None:
    shown = preview_of(skeleton())
    with pytest.raises(TypeError):
        redaction.require_redacted(shown)


def test_preview_masks_regions_and_leaves_the_original_alone() -> None:
    original = image()
    before = original.tobytes()
    entry = Entry(
        original_sha256=SHA, width=200, height=120, reviewed=False,
        regions=[Region(box=(10, 10, 50, 30), reason="person_name")],
    )  # fmt: skip
    shown = preview_of(entry, original)
    assert shown.mask_count == 1
    assert shown.image.crop((10, 10, 50, 30)).getextrema() == ((0, 0), (0, 0), (0, 0))
    assert original.tobytes() == before


def test_a_grid_preview_differs_and_is_flagged() -> None:
    plain, gridded = preview_of(skeleton()), preview_of(skeleton(), grid=True)
    assert gridded.grid and not plain.grid
    assert gridded.image.tobytes() != plain.image.tobytes()
    assert gridded.regions_sha256 == plain.regions_sha256


def test_approval_needs_the_matching_preview() -> None:
    entry = skeleton()
    other = redaction.correct(entry, add=[Region(box=(1, 1, 9, 9), reason="gps")])
    with pytest.raises(RedactionError, match="does not match"):
        redaction.approve(entry, preview_of(other))
    with pytest.raises(TypeError):
        redaction.approve(entry, image())  # type: ignore[arg-type]


def test_approval_records_owner_date_and_region_hash() -> None:
    entry = skeleton()
    done = redaction.approve(entry, preview_of(entry))
    assert (done.reviewed, done.reviewed_by) == (True, "Ali")
    assert done.reviewed_regions_sha256 == redaction.region_set_sha256(
        done.regions, done.exceptions
    )
    with pytest.raises(RedactionError, match="already approved"):
        redaction.approve(done, preview_of(done))


def test_region_hash_ignores_order_but_not_content() -> None:
    a = Region(box=(1, 1, 5, 5), reason="gps")
    b = Region(box=(6, 6, 9, 9), reason="phone")
    c = Region(box=(6, 6, 9, 10), reason="phone")
    assert redaction.region_set_sha256([a, b], []) == redaction.region_set_sha256([b, a], [])
    assert redaction.region_set_sha256([a, b], []) != redaction.region_set_sha256([a, c], [])


def test_session_approval_redacts_but_is_never_persisted(tmp_path: Path) -> None:
    img = image()
    entry = redaction.correct(skeleton(), add=[Region(box=(5, 5, 40, 25), reason="address")])
    session = redaction.approve_session(entry, preview_of(entry, img))
    assert session.reviewed_by == "session user"
    with pytest.raises(RedactionError):
        redaction.save_config(
            RedactionConfig.model_validate({"bill1": session}), tmp_path / "r.json"
        )
    assert not (tmp_path / "r.json").exists()


def test_regions_changed_after_approval_invalidate_it() -> None:
    entry = skeleton()
    done = redaction.approve(entry, preview_of(entry))
    tampered = done.model_dump() | {"regions": [{"box": (1, 1, 5, 5), "reason": "gps"}]}
    with pytest.raises(ValueError, match="regions changed after approval"):
        Entry.model_validate(tampered)


def test_save_config_round_trips_atomically(tmp_path: Path) -> None:
    entry = skeleton()
    done = redaction.approve(entry, preview_of(entry))
    path = tmp_path / "r.json"
    redaction.save_config(RedactionConfig.model_validate({"bill1": done}), path)
    loaded = redaction.load_config(path)
    assert loaded.entries["bill1"] == done
    assert [p.name for p in tmp_path.iterdir()] == ["r.json"]  # no temp file left behind


# --------------------------------------------------------------------------- CLI


@pytest.fixture
def bills(tmp_path: Path) -> Path:
    folder = tmp_path / "bills"
    folder.mkdir()
    image().save(folder / "bill1.png")
    return folder


def cli(tmp_path: Path, *args: str, answer: str | None = None) -> tuple[int, Path, Path]:
    config, masked = tmp_path / "reg.json", tmp_path / "masked"

    def ask(_prompt: str) -> str:
        if answer is None:
            raise EOFError
        return answer

    code = redaction.main(list(args), config_path=config, masked_dir=masked, input_fn=ask)
    return code, config, masked


def test_init_adds_a_skeleton_and_never_overwrites(
    bills: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, config, _ = cli(tmp_path, "--init", str(bills))
    assert code == 0
    first = config.read_text()
    code, _, _ = cli(tmp_path, "--init", str(bills))
    assert code == 0 and config.read_text() == first
    assert "left unchanged" in capsys.readouterr().out
    entry = redaction.load_config(config).entries["bill1"]
    assert entry.reviewed is False and entry.regions == []


def test_detect_then_preview_then_approve(
    bills: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:  # fmt: skip
    patch_detect(monkeypatch, [(10, 10, 50, 30)])
    original = (bills / "bill1.png").read_bytes()
    assert cli(tmp_path, "--detect", str(bills))[0] == 0
    config = tmp_path / "reg.json"
    assert redaction.load_config(config).entries["bill1"].reviewed is False

    code, _, masked = cli(tmp_path, "--preview", "--bills", str(bills), "--grid")
    assert code == 0 and len(list(masked.iterdir())) == 1

    assert cli(tmp_path, "--approve", "bill1", "--bills", str(bills), answer="nope")[0] == 1
    assert redaction.load_config(config).entries["bill1"].reviewed is False
    assert cli(tmp_path, "--approve", "bill1", "--bills", str(bills))[0] == 1  # no answer (EOF)

    code, _, _ = cli(tmp_path, "--approve", "bill1", "--bills", str(bills), answer="bill1")
    entry = redaction.load_config(config).entries["bill1"]
    assert code == 0 and entry.reviewed and entry.reviewed_by == "Ali"
    assert (bills / "bill1.png").read_bytes() == original
    out = capsys.readouterr().out
    assert "bill1: approved" in out


def test_detect_leaves_an_approved_entry_alone(
    bills: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    patch_detect(monkeypatch, [])
    cli(tmp_path, "--init", str(bills))
    cli(tmp_path, "--approve", "bill1", "--bills", str(bills), answer="bill1")
    config = tmp_path / "reg.json"
    before = config.read_text()
    patch_detect(monkeypatch, [(1, 1, 30, 30)])
    assert cli(tmp_path, "--detect", str(bills))[0] == 0
    assert config.read_text() == before


def test_ocr_failure_writes_nothing_and_exits_nonzero(
    bills: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:  # fmt: skip
    def boom(_image: Image.Image) -> list[Candidate]:
        raise RedactionError("Tesseract is not installed")

    monkeypatch.setattr(pii_detect, "detect_image", boom)
    code, config, _ = cli(tmp_path, "--detect", str(bills))
    assert code == 1 and not config.exists()
    assert "Tesseract is not installed" in capsys.readouterr().err


def test_approve_unknown_id_or_missing_entry_fails(bills: Path, tmp_path: Path) -> None:
    assert cli(tmp_path, "--approve", "zzz", "--bills", str(bills), answer="zzz")[0] == 1
    assert cli(tmp_path, "--approve", "bill1", "--bills", str(bills), answer="bill1")[0] == 1


def test_an_invalid_registry_fails_closed(bills: Path, tmp_path: Path) -> None:
    (tmp_path / "reg.json").write_text("{not json")
    assert cli(tmp_path, "--init", str(bills))[0] == 1


def test_there_is_no_auto_approve_flag(bills: Path, tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        cli(tmp_path, "--approve", "bill1", "--bills", str(bills), "--yes")


def test_non_tty_approval_is_refused(
    bills: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cli(tmp_path, "--init", str(bills))
    monkeypatch.setattr("sys.stdin", open("/dev/null"))  # noqa: SIM115
    code = redaction.main(
        ["--approve", "bill1", "--bills", str(bills)],
        config_path=tmp_path / "reg.json", masked_dir=tmp_path / "m",
    )  # fmt: skip
    assert code == 1
    assert redaction.load_config(tmp_path / "reg.json").entries["bill1"].reviewed is False


def test_cli_output_and_registry_hold_no_recognized_text(
    bills: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:  # fmt: skip
    secret = "ZedExampleSecret"
    words = [pii_detect.Word(secret, (10, 10, 90, 30), (0, 0, 1))]
    monkeypatch.setattr(pii_detect, "ocr_words", lambda _img, timeout=60: words)
    cli(tmp_path, "--detect", str(bills))
    out = capsys.readouterr()
    assert secret not in out.out + out.err
    assert secret not in (tmp_path / "reg.json").read_text()


def test_the_original_hash_is_what_the_registry_records(bills: Path, tmp_path: Path) -> None:
    cli(tmp_path, "--init", str(bills))
    entry = redaction.load_config(tmp_path / "reg.json").entries["bill1"]
    assert entry.original_sha256 == hashlib.sha256((bills / "bill1.png").read_bytes()).hexdigest()
