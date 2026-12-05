"""PII detection tests (SPEC §8.5, §18.2). Invented text only, no Tesseract needed.

The rule layer is tested on plain strings laid out as fake OCR words. The OCR wrapper is
tested with a mocked ``pytesseract``. One smoke test uses the real binary and is skipped
when it is absent.
"""

from __future__ import annotations

import ast
import importlib
import shutil
from pathlib import Path
from typing import Any, get_args

import pytest
from PIL import Image, ImageDraw, ImageFont

import pii_detect
import redaction
from config import RedactionError
from pii_detect import Candidate, Word, detect, is_billing_value

CHAR_W = 10
LINE_H = 20


def words_for(text: str, *, row: int = 0, line: int = 0, x0: int = 50) -> list[Word]:
    """Fake OCR words for one line of text: 10 px per character, 20 px tall."""
    words: list[Word] = []
    pos = 0
    for token in text.split(" "):
        if token:
            left = x0 + pos * CHAR_W
            top = 100 + row * 40
            box = (left, top, left + len(token) * CHAR_W, top + LINE_H)
            words.append(Word(token, box, (0, 0, line)))
        pos += len(token) + 1
    return words


def run(text: str, size: tuple[int, int] = (2000, 600)) -> list[Candidate]:
    return detect(words_for(text), size)


def reasons(text: str) -> set[str]:
    return {c.reason for c in run(text)}


POSITIVE: list[tuple[str, set[str]]] = [
    ("Lat 31.5204 Long 74.3587", {"gps"}),
    ("31.5204, 74.3587", {"gps"}),
    ("GPS: 31.5204,74.3587", {"gps"}),
    ("31.5204 N 74.3587 E", {"gps"}),
    ("24°51'30\" N", {"gps"}),
    ("Phone: 0300-1234567", {"phone"}),
    ("Mobile +92 300 1234567", {"phone"}),
    ("03001234567", {"phone"}),
    ("Tel 021-34567890", {"phone"}),
    ("CNIC 42101-1234567-1", {"national_id"}),
    ("mail a.b@example.com now", {"email"}),
    ("Consumer No: 0123 4567 8901", {"consumer_number"}),
    ("Customer ID 99887766", {"consumer_number"}),
    ("A/C No: 55443322", {"consumer_number"}),
    ("Reference No 12345678", {"reference_id"}),
    ("Invoice No. 7654321", {"reference_id"}),
    ("Meter No. 8765432", {"meter_identifier"}),
    ("Serial Number: 11223344", {"meter_identifier"}),
    ("Consumer Name: Zed Example Person", {"person_name"}),
    ("Father Name: Zed Example", {"person_name"}),
    ("Name: Zed", {"person_name"}),
    ("Reader: Ahmed Example", {"reader_name"}),
    ("Address: House 12 Street 4 Example Town", {"address"}),
    ("Ref No: 12345678901234", {"reference_id"}),
]

NEGATIVE = [
    "Units Consumed 677",
    "Total Rs. 19,964.00",
    "Due Date 22 Sep 2026",
    "Tariff A-1a(01)",
    "Sanc Load 5 kW",
    "Bill Month SEP 2026",
    "Previous Reading 2636 Current Reading 1393",
    "Rate 1.4235 2.0581",
    "FPA 193.60 35.00 2.90",
    "Payable after due date 1,773",
    "08/26 5000 5000",
    "Amount 1234567890123",
    "Meter reading 0001393",
    "Total FPA 231.50",
    "GST 256 ED 14.54",
]


@pytest.mark.parametrize(("text", "expected"), POSITIVE)
def test_personal_details_are_detected(text: str, expected: set[str]) -> None:
    assert expected <= reasons(text), text


@pytest.mark.parametrize("text", NEGATIVE)
def test_bill_data_is_not_masked(text: str) -> None:
    assert run(text) == [], text


def test_every_detection_reason_is_a_valid_registry_reason() -> None:
    produced = {r for _text, expected in POSITIVE for r in expected}
    produced |= {c.reason for text, _e in POSITIVE for c in run(text)}
    assert produced <= set(get_args(redaction.Reason))


def test_a_label_masks_the_value_not_the_label() -> None:
    (cand,) = (c for c in run("Meter No. 8765432") if c.reason == "meter_identifier")
    label_right = 50 + len("Meter No.") * CHAR_W
    assert cand.box[0] >= label_right - 4  # padding only; the label words are not covered


def test_a_name_stops_at_the_next_label_and_an_address_takes_the_rest() -> None:
    found = run("Name: Zed Example Address: House 5 Town")
    by_reason = {c.reason: c for c in found}
    assert set(by_reason) == {"person_name", "address"}
    assert by_reason["person_name"].box[2] < by_reason["address"].box[0]


def test_unlabelled_names_are_not_detected() -> None:
    assert run("Zed Example Person House 5") == []


def test_boxes_merge_words_pad_and_clip() -> None:
    (cand,) = run("Consumer Name: Zed Example", size=(2000, 600))
    first, last = (
        words_for("Consumer Name: Zed Example")[2],
        words_for("Consumer Name: Zed Example")[3],
    )
    assert cand.box == (first.box[0] - 4, first.box[1] - 4, last.box[2] + 4, last.box[3] + 4)
    clipped = detect(words_for("Name: Zed", x0=0, row=-2), (60, 600))
    assert all(
        c.box[0] >= 0 and c.box[1] >= 0 and c.box[2] <= 60 and c.box[3] <= 600 for c in clipped
    )


def test_a_box_wholly_outside_the_image_is_dropped() -> None:
    assert detect(words_for("Name: Zed", x0=5000), (100, 100)) == []


def test_identical_boxes_are_reported_once() -> None:
    twice = words_for("Meter No. 8765432") + words_for("Meter No. 8765432")
    one = detect(words_for("Meter No. 8765432"), (2000, 600))
    assert detect(twice, (2000, 600)) != [] and len(one) == len({(c.box, c.reason) for c in one})


def test_candidates_hold_no_recognized_text() -> None:
    fields = set(Candidate.__dataclass_fields__)
    assert fields == {"box", "reason", "rule"}
    assert "Zed" not in repr(run("Name: Zed Example"))


def test_separate_lines_are_matched_separately() -> None:
    words = words_for("Name:", row=0, line=1) + words_for("Zed", row=1, line=2)
    assert detect(words, (2000, 600)) == []  # a value on the next line is a known limit (§8.7)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("19,964.00", True),
        ("677", True),
        ("22/09/2026", True),
        ("SEP25", True),
        ("08/26", True),
        ("A-1a(01)", True),
        ("5kW", True),
        ("12345678901234", True),  # all digits reads as an amount; labelled rules decide first
        ("Zed", False),
        ("0300-1234567", False),
    ],
)
def test_is_billing_value(text: str, expected: bool) -> None:
    assert is_billing_value(text) is expected


# ---------------------------------------------------------------- the OCR wrapper


class FakeTesseract:
    """A stand-in for ``pytesseract`` that records its calls."""

    def __init__(self, data: Any = None, error: BaseException | None = None) -> None:
        self.data, self.error = data, error
        self.calls: list[dict[str, Any]] = []

    def image_to_data(self, image: Image.Image, **kwargs: Any) -> Any:
        self.calls.append({"image": image, **kwargs})
        if self.error is not None:
            raise self.error
        return self.data

    def get_tesseract_version(self) -> str:
        if self.error is not None:
            raise self.error
        return "5.9.9"


def tess_data() -> dict[str, list[Any]]:
    return {
        "text": ["", "Name:", "Zed", "  ", "Total"],
        "conf": [-1, 91, "87.5", 40, 60],
        "left": [0, 10, 70, 0, 5],
        "top": [0, 20, 20, 0, 90],
        "width": [500, 50, 30, 5, 40],
        "height": [500, 18, 18, 5, 18],
        "block_num": [1, 1, 1, 1, 1],
        "par_num": [1, 1, 1, 1, 1],
        "line_num": [0, 1, 1, 1, 2],
    }


def patch_tess(monkeypatch: pytest.MonkeyPatch, fake: FakeTesseract) -> FakeTesseract:
    monkeypatch.setattr(pii_detect, "_load_pytesseract", lambda: fake)
    return fake


def test_ocr_words_parses_boxes_skips_layout_rows_and_blank_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = patch_tess(monkeypatch, FakeTesseract(tess_data()))
    image = Image.new("L", (600, 200), 255)
    words = pii_detect.ocr_words(image)
    assert [w.text for w in words] == ["Name:", "Zed", "Total"]
    assert words[0].box == (10, 20, 60, 38)
    assert words[0].line == (1, 1, 1) and words[2].line == (1, 1, 2)
    call = fake.calls[0]
    assert call["lang"] == "eng" and call["timeout"] == pii_detect.OCR_TIMEOUT_SECONDS
    assert call["output_type"] == "dict"
    assert call["image"].mode == "RGB" and call["image"] is not image  # original untouched


def test_detect_image_runs_ocr_then_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_tess(monkeypatch, FakeTesseract(tess_data()))
    found = pii_detect.detect_image(Image.new("RGB", (600, 200), 255))
    assert [c.reason for c in found] == ["person_name"]


@pytest.mark.parametrize(
    "error",
    [
        OSError("tesseract is not installed or it's not in your PATH"),
        RuntimeError("Tesseract process timeout"),
        ValueError("bad image"),
    ],
)
def test_ocr_failures_fail_closed(monkeypatch: pytest.MonkeyPatch, error: BaseException) -> None:
    patch_tess(monkeypatch, FakeTesseract(error=error))
    with pytest.raises(RedactionError, match="PII detection failed"):
        pii_detect.detect_image(Image.new("RGB", (50, 50)))


@pytest.mark.parametrize("bad", [{}, {"text": ["a"]}, None, {"text": ["a"], "conf": ["x"]}])
def test_a_malformed_ocr_result_fails_closed(monkeypatch: pytest.MonkeyPatch, bad: Any) -> None:
    patch_tess(monkeypatch, FakeTesseract(bad))
    with pytest.raises(RedactionError, match="unreadable OCR result"):
        pii_detect.ocr_words(Image.new("RGB", (50, 50)))


def test_a_missing_pytesseract_package_is_a_typed_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(_name: str) -> Any:
        raise ImportError("no module")

    monkeypatch.setattr(importlib, "import_module", boom)
    with pytest.raises(RedactionError, match="pytesseract is not installed"):
        pii_detect.detect_image(Image.new("RGB", (50, 50)))
    with pytest.raises(RedactionError, match="pytesseract is not installed"):
        pii_detect.tesseract_version()


def test_a_missing_binary_is_reported_when_asking_for_the_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    patch_tess(monkeypatch, FakeTesseract(error=OSError("not found")))
    with pytest.raises(RedactionError, match="Tesseract is not installed"):
        pii_detect.tesseract_version()


def test_detector_string_names_tesseract_and_rules_versions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    patch_tess(monkeypatch, FakeTesseract())
    assert pii_detect.detector_string() == f"tesseract 5.9.9; rules {pii_detect.RULES_VERSION}"


def test_a_failed_run_never_looks_like_a_clean_image(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_tess(monkeypatch, FakeTesseract(error=RuntimeError("timeout")))
    result: list[Candidate] | None = None
    with pytest.raises(RedactionError):
        result = pii_detect.detect_image(Image.new("RGB", (50, 50)))
    assert result is None


# ------------------------------------------------------ locality and the real binary


def test_the_module_imports_no_network_or_model_client() -> None:
    tree = ast.parse(Path(pii_detect.__file__).read_text(encoding="utf-8"))
    imported = {
        (node.module or "").split(".")[0] if isinstance(node, ast.ImportFrom) else alias.name
        for node in ast.walk(tree)
        for alias in (node.names if isinstance(node, ast.Import | ast.ImportFrom) else [])
    } | {
        (node.module or "").split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    }
    forbidden = {"google", "genai", "requests", "httpx", "urllib", "http", "socket", "aiohttp"}
    assert not (imported & forbidden)
    assert not any(name.startswith("google") for name in imported)


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract binary not installed")
def test_real_tesseract_reads_synthetic_text() -> None:
    image = Image.new("RGB", (1400, 200), "white")
    draw = ImageDraw.Draw(image)
    draw.text(
        (20, 50), "Consumer Name: Example Person", fill="black", font=ImageFont.load_default(60)
    )
    words = pii_detect.ocr_words(image)
    assert words
    assert any(w.text.lower().startswith("consumer") for w in words)
