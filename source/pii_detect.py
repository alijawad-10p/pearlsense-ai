"""Local PII detection: Tesseract word boxes plus regex and label rules (SPEC §8.5).

Detection only *proposes* regions. It never approves anything, and it runs entirely on
this machine: no network, no Gemini, no cloud OCR. Recognized text exists in memory while
rules run and is then discarded; a ``Candidate`` holds a box, a reason and a rule name,
never text. If Tesseract is missing, errors or times out, ``RedactionError`` is raised and
the caller must treat the image as blocked. An empty result from a failed run is never
returned as "nothing to mask".

This is practical PII reduction, not guaranteed detection (SPEC §8.7).
"""

from __future__ import annotations

import importlib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from PIL import Image

from config import RedactionError

RULES_VERSION = "1"
OCR_TIMEOUT_SECONDS = 60
OCR_LANGUAGE = "eng"  # SPEC §8.5, decision R2: English only
PAD_PX = 4

Box = tuple[int, int, int, int]
LineKey = tuple[int, int, int]


@dataclass(frozen=True)
class Word:
    """One OCR word: its text, its pixel box and the line it was read on."""

    text: str
    box: Box
    line: LineKey


@dataclass(frozen=True)
class Candidate:
    """A proposed mask. ``reason`` is a SPEC §8.1 reason; there is deliberately no text field."""

    box: Box
    reason: str
    rule: str


# --------------------------------------------------------------------------- OCR


def _load_pytesseract() -> Any:
    """Import ``pytesseract`` lazily so a missing package is a typed, fail-closed error."""
    try:
        return importlib.import_module("pytesseract")
    except ImportError as exc:
        raise RedactionError("PII detection unavailable: pytesseract is not installed") from exc


def tesseract_version() -> str:
    """The Tesseract version string, or ``RedactionError`` when the binary is unusable."""
    module = _load_pytesseract()
    try:
        return str(module.get_tesseract_version())
    except (OSError, RuntimeError, ValueError) as exc:
        raise RedactionError("PII detection unavailable: Tesseract is not installed") from exc


def detector_string() -> str:
    """Traceability label for records: the Tesseract version and the rules version."""
    return f"tesseract {tesseract_version()}; rules {RULES_VERSION}"


def ocr_words(image: Image.Image, *, timeout: int = OCR_TIMEOUT_SECONDS) -> list[Word]:
    """Run Tesseract on a copy of ``image`` and return its words with pixel boxes.

    The only function that calls Tesseract. Missing binary, an OCR error, a timeout or a
    malformed result each raise ``RedactionError``.
    """
    module = _load_pytesseract()
    try:
        data = module.image_to_data(
            image.convert("RGB"), lang=OCR_LANGUAGE, output_type="dict", timeout=timeout
        )
    except (OSError, RuntimeError, ValueError) as exc:
        raise RedactionError(f"PII detection failed: {type(exc).__name__}") from exc
    try:
        return _words_from_data(data)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RedactionError("PII detection failed: unreadable OCR result") from exc


def _words_from_data(data: dict[str, Sequence[Any]]) -> list[Word]:
    words: list[Word] = []
    for i, raw in enumerate(data["text"]):
        text = str(raw).strip()
        if not text or float(data["conf"][i]) < 0:  # -1 marks layout rows, not words
            continue
        left, top = int(data["left"][i]), int(data["top"][i])
        width, height = int(data["width"][i]), int(data["height"][i])
        line = (int(data["block_num"][i]), int(data["par_num"][i]), int(data["line_num"][i]))
        words.append(Word(text, (left, top, left + width, top + height), line))
    return words


# ------------------------------------------------------------------------- rules

_BILLING_WORDS = re.compile(
    r"\b(?:rs|pkr|amount|units?|kwh|kw|payable|arrears?|total|balance|charges?|tax|surcharge|"
    r"fpa|fca|rate|tariff|load|due|current|previous|reading)\b|@",
    re.IGNORECASE,
)
_AMOUNT = re.compile(r"^-?\d{1,3}(,\d{3})*(\.\d+)?(CR)?$|^-?\d+(\.\d+)?$", re.IGNORECASE)
_DATE = re.compile(r"^\d{1,4}[-/.]\d{1,2}[-/.]\d{2,4}$")
_MONTH = re.compile(r"^(?:[A-Za-z]{3}[ \-']?\d{2,4}|\d{2}/\d{2,4})$")
_TARIFF = re.compile(r"^[A-Za-z]-?\d[A-Za-z]?(?:\(\d+\))?[A-Za-z]?$")
_QUANTITY = re.compile(r"^\d+(\.\d+)?\s?(?:kw|kwh|units?)$", re.IGNORECASE)


def is_billing_value(text: str) -> bool:
    """True for text that is only an amount, reading, date, month, tariff or load figure.

    The preserve rule (SPEC §8.5): such text is bill data the extraction needs, so a rule
    without an identifying label must not mask it.
    """
    value = text.strip().strip(".,:;")
    return any(p.match(value) for p in (_AMOUNT, _DATE, _MONTH, _TARIFF, _QUANTITY))


_IDENT_LABELS: tuple[tuple[str, str], ...] = (
    ("meter_identifier", r"meter\s*(?:no|number|#|serial(?:\s*(?:no|number))?|s/?n)\b\.?"),
    ("meter_identifier", r"serial\s*(?:no|number)\b\.?"),
    (
        "consumer_number",
        r"(?:consumer|customer|connection)\s*(?:no|number|id|#)\b\.?|"
        r"account\s*(?:no|number|#)\b\.?|a/c\s*(?:no\b\.?|#)?|contract\s*(?:no|number|account)\b\.?",
    ),
    ("reference_id", r"ref(?:erence)?\s*(?:no|number|id|#)\b\.?|invoice\s*(?:no|number)\b\.?"),
)
_VALUE = r"[\s:.#\-]*(?P<value>[A-Za-z]{0,3}\d[\d\- /]{3,}\d|[A-Za-z]{0,3}\d{4,})"
_IDENT_RULES = [
    (reason, re.compile(rf"(?:{label}){_VALUE}", re.IGNORECASE)) for reason, label in _IDENT_LABELS
]
_NAME_LABEL = re.compile(
    r"(?:(?P<reader>reader(?:\s*name)?|read\s*by)|"
    r"(?:consumer|customer|father(?:'s)?|husband(?:'s)?)\s*name|"
    r"(?:^|\s)name(?=\s*[:\-]))\s*[:\-]?\s*",
    re.IGNORECASE,
)
_ADDRESS_LABEL = re.compile(r"(?:address|addr|location)\s*[:\-.]\s*", re.IGNORECASE)
_NAME_TOKEN = re.compile(r"^[A-Za-z][A-Za-z.'\-]*$")
_NAME_STOP = re.compile(
    r"^(?:address|addr|tariff|date|due|bill|meter|account|consumer|customer|reference|ref|"
    r"phone|mobile|cnic|load|units|amount|month)$",
    re.IGNORECASE,
)
_GPS_PAIR = re.compile(r"(?<![\d.])[-+]?\d{1,3}\.\d{3,}\s*[,;/ ]\s*[-+]?\d{1,3}\.\d{3,}(?!\d)")
_GPS_HEMI = re.compile(
    r"(?<![\d.])\d{1,3}\.\d{3,}\s*°?\s*[NSEW]\b|\b[NSEW]\s*\d{1,3}\.\d{3,}(?!\d)|"
    r"\d{1,3}°\s*\d{1,2}['\u2032]\s*\d{1,2}(?:\.\d+)?[\"\u2033]?\s*[NSEW]\b"
)
_GPS_LABEL = re.compile(
    r"\b(?:lat(?:itude)?|lon(?:g(?:itude)?)?|gps)\b\s*[:=]?\s*(?P<value>[-+]?\d{1,3}\.\d+)",
    re.IGNORECASE,
)
_MOBILE = re.compile(r"(?<!\d)(?:(?:\+|00)?92[\s-]?|0)3\d{2}[\s-]?\d{7}(?!\d)")
_LANDLINE = re.compile(r"(?<!\d)0\d{2,3}[\s-]\d{6,8}(?!\d)")
_CNIC = re.compile(r"(?<!\d)\d{5}-\d{7}-\d(?!\d)")
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_LONG_DIGITS = re.compile(r"(?<![\d.,])\d{10,}(?!\d)")


def _lines(words: Sequence[Word]) -> list[list[Word]]:
    grouped: dict[LineKey, list[Word]] = {}
    for word in words:
        grouped.setdefault(word.line, []).append(word)
    return list(grouped.values())


def _line_text(line: Sequence[Word]) -> tuple[str, list[tuple[int, int]]]:
    """Join a line's words with single spaces and return each word's character span."""
    spans: list[tuple[int, int]] = []
    parts: list[str] = []
    pos = 0
    for word in line:
        spans.append((pos, pos + len(word.text)))
        parts.append(word.text)
        pos += len(word.text) + 1
    return " ".join(parts), spans


def _box_of(line: Sequence[Word], spans: Sequence[tuple[int, int]], start: int, end: int) -> Box:
    """Union of the boxes of the words that overlap characters ``[start, end)``."""
    hit = [w for w, (a, b) in zip(line, spans, strict=True) if a < end and b > start]
    return (
        min(w.box[0] for w in hit),
        min(w.box[1] for w in hit),
        max(w.box[2] for w in hit),
        max(w.box[3] for w in hit),
    )


def _pad(box: Box, size: tuple[int, int]) -> Box | None:
    """Pad a box by ``PAD_PX`` and clip it to the image; None if nothing is left."""
    x0, y0 = max(0, box[0] - PAD_PX), max(0, box[1] - PAD_PX)
    x1, y1 = min(size[0], box[2] + PAD_PX), min(size[1], box[3] + PAD_PX)
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def _words_after(line: Sequence[Word], spans: Sequence[tuple[int, int]], pos: int) -> list[int]:
    return [i for i, (a, _b) in enumerate(spans) if a >= pos]


def _name_run(line: Sequence[Word], spans: Sequence[tuple[int, int]], pos: int) -> tuple[int, int]:
    """Character span of up to five name-like words starting at ``pos`` (empty if none)."""
    start, end = -1, -1
    for taken, i in enumerate(_words_after(line, spans, pos)):
        text = line[i].text.strip(".,:;")
        if taken == 5 or not _NAME_TOKEN.match(text) or _NAME_STOP.match(text):
            break
        start = spans[i][0] if start < 0 else start
        end = spans[i][1]
    return start, end


def detect(words: Sequence[Word], image_size: tuple[int, int]) -> list[Candidate]:
    """Apply the rules to OCR words and return padded, clipped, de-duplicated candidates.

    A pure function of text and boxes: it needs no Tesseract, so it is tested on plain
    strings. Each rule masks only the matched span, never a whole line. Rules without an
    identifying label never mask billing values (``is_billing_value``).
    """
    found: list[tuple[Box, str, str]] = []

    def add(
        line: Sequence[Word],
        spans: Sequence[tuple[int, int]],
        a: int,
        b: int,
        reason: str,
        rule: str,
    ) -> None:
        if b > a:
            found.append((_box_of(line, spans, a, b), reason, rule))

    for line in _lines(words):
        text, spans = _line_text(line)
        billing_line = bool(_BILLING_WORDS.search(text))

        for reason, pattern in _IDENT_RULES:
            for m in pattern.finditer(text):
                add(line, spans, m.start("value"), m.end("value"), reason, "labelled_identifier")
        for m in _NAME_LABEL.finditer(text):
            a, b = _name_run(line, spans, m.end())
            reason = "reader_name" if m.group("reader") else "person_name"
            add(line, spans, a, b, reason, "labelled_name")
        for m in _ADDRESS_LABEL.finditer(text):
            add(line, spans, m.end(), len(text), "address", "labelled_address")

        for m in _GPS_LABEL.finditer(text):
            add(line, spans, m.start("value"), m.end("value"), "gps", "gps_label")
        for m in _GPS_HEMI.finditer(text):
            add(line, spans, m.start(), m.end(), "gps", "gps_hemisphere")
        if not billing_line:  # two rates on a bill line look like a coordinate pair
            for m in _GPS_PAIR.finditer(text):
                add(line, spans, m.start(), m.end(), "gps", "gps_pair")

        for m in _MOBILE.finditer(text):
            add(line, spans, m.start(), m.end(), "phone", "mobile")
        if not billing_line:
            for m in _LANDLINE.finditer(text):
                add(line, spans, m.start(), m.end(), "phone", "landline")
        for m in _CNIC.finditer(text):
            add(line, spans, m.start(), m.end(), "national_id", "cnic")
        for m in _EMAIL.finditer(text):
            add(line, spans, m.start(), m.end(), "email", "email")
        if not billing_line:
            for m in _LONG_DIGITS.finditer(text):
                if not is_billing_value(m.group()):
                    add(line, spans, m.start(), m.end(), "reference_id", "long_digits")

    seen: set[tuple[Box, str]] = set()
    result: list[Candidate] = []
    for box, reason, rule in sorted(found, key=lambda f: (f[0][1], f[0][0], f[1])):
        padded = _pad(box, image_size)
        if padded is not None and (padded, reason) not in seen:
            seen.add((padded, reason))
            result.append(Candidate(padded, reason, rule))
    return result


def detect_image(image: Image.Image) -> list[Candidate]:
    """OCR an image and apply the rules. Any OCR problem raises ``RedactionError``."""
    return detect(ocr_words(image), image.size)
