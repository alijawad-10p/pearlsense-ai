"""Redaction gate tests (SPEC §3, §8, §18.2). Synthetic images only, built in memory.

Records covered: approved, pending, missing and invalid. Every fail-closed case asserts a
``RedactionError`` and that no ``RedactedImage`` (the only thing the extractor accepts)
exists. The zero-API-call assertions need the extractor and arrive with it in stage 4.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops

import redaction
from config import MASKED_DIR, REDACTION_CONFIG_PATH, SOURCE_DIR, RedactionError
from redaction import (
    RedactedImage,
    entry_sha256,
    load_config,
    parse_config,
    redact,
    require_redacted,
    write_preview,
)

W, H = 40, 30
SHA = "a" * 64
APPROVED = {"reviewed": True, "reviewed_by": "Ali", "reviewed_on": "2026-12-05"}
PENDING = {"reviewed": False}


def make_image(size: tuple[int, int] = (W, H), mode: str = "RGB") -> Image.Image:
    """A non-black synthetic image, so a mask is visible."""
    img = Image.new("RGB", size, (200, 120, 60))
    for x in range(0, size[0], 3):
        img.putpixel((x, 0), (10, 200, 90))
    return img.convert(mode) if mode != "RGB" else img


def digest(img: Image.Image) -> str:
    return hashlib.sha256(img.tobytes()).hexdigest()


def entry(**fields: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "original_sha256": SHA,
        "width": W,
        "height": H,
        "regions": [{"box": [5, 5, 15, 10], "reason": "meter_photo_overlay"}],
        "exceptions": [],
    } | APPROVED
    data = base | fields
    if data["reviewed"] is True and "reviewed_regions_sha256" not in fields:
        pairs = [(tuple(r.get("box") or ()), r.get("reason")) for r in data["regions"] or []]
        exc = [(tuple(r.get("box") or ()), r.get("reason")) for r in data["exceptions"] or []]
        data["reviewed_regions_sha256"] = redaction.hash_region_pairs(pairs, exc)
    return data


def config(**entries: dict[str, Any]) -> redaction.RedactionConfig:
    return parse_config(json.dumps(entries))


# ---------------------------------------------------------------- approved records


def test_an_approved_entry_masks_the_boxes_and_nothing_else() -> None:
    original = make_image()
    before = digest(original)
    result = redact(original, SHA, "BILL_1", config(BILL_1=entry()))
    assert isinstance(result, RedactedImage)
    assert result.mask_count == 1
    assert result.bill_id == "BILL_1"
    masked = result.image
    assert masked.crop((5, 5, 15, 10)).getextrema() == ((0, 0), (0, 0), (0, 0))
    # Outside the box every pixel equals the original.
    outside = ImageChops.difference(original, masked)
    outside.paste(0, (5, 5, 15, 10))
    assert outside.getbbox() is None
    assert digest(original) == before  # the original is never changed
    assert masked is not original


def test_box_edges_are_half_open() -> None:
    result = redact(make_image(), SHA, None, config(B=entry()))
    assert result.image.getpixel((14, 9)) == (0, 0, 0)  # last masked pixel
    assert result.image.getpixel((15, 9)) != (0, 0, 0)  # x1 is exclusive
    assert result.image.getpixel((14, 10)) != (0, 0, 0)  # y1 is exclusive


def test_a_reviewed_empty_entry_passes_with_zero_masks() -> None:
    original = make_image()
    result = redact(original, SHA, "B", config(B=entry(regions=[])))
    assert result.mask_count == 0
    assert ImageChops.difference(original, result.image).getbbox() is None


def test_exceptions_are_kept_but_never_applied() -> None:
    exc = [{"box": [20, 10, 30, 20], "reason": "handwriting"}]
    result = redact(make_image(), SHA, "B", config(B=entry(exceptions=exc)))
    assert result.mask_count == 1
    assert result.image.getpixel((25, 15)) != (0, 0, 0)


@pytest.mark.parametrize("mode", ["L", "RGBA", "P", "CMYK"])
def test_any_input_mode_is_masked_as_rgb(mode: str) -> None:
    result = redact(make_image(mode=mode), SHA, "B", config(B=entry()))
    assert result.image.mode == "RGB"
    assert result.image.crop((5, 5, 15, 10)).getextrema() == ((0, 0), (0, 0), (0, 0))


def test_the_image_is_found_by_hash_when_the_name_is_unknown_or_missing() -> None:
    cfg = config(KNOWN=entry())
    assert redact(make_image(), SHA, None, cfg).bill_id == "KNOWN"
    assert redact(make_image(), SHA, "RENAMED_COPY", cfg).bill_id == "KNOWN"


def test_masked_hash_and_entry_hash_are_stable_and_meaningful() -> None:
    cfg = config(B=entry())
    one = redact(make_image(), SHA, "B", cfg)
    two = redact(make_image(), SHA, "B", cfg)
    assert one.masked_sha256 == two.masked_sha256
    assert one.entry_sha256 == entry_sha256(cfg.entries["B"])
    other = config(B=entry(regions=[{"box": [6, 5, 15, 10], "reason": "gps"}]))
    changed = redact(make_image(), SHA, "B", other)
    assert changed.masked_sha256 != one.masked_sha256
    assert changed.entry_sha256 != one.entry_sha256


def test_entry_hash_ignores_key_order_in_the_file() -> None:
    reordered = dict(reversed(list(entry().items())))
    a, b = config(B=entry()), config(B=reordered)
    assert entry_sha256(a.entries["B"]) == entry_sha256(b.entries["B"])


# ------------------------------------------------------------ pending records


def test_a_pending_entry_loads_but_never_redacts() -> None:
    cfg = config(B=entry(**PENDING, reviewed_by=None, reviewed_on=None))
    assert cfg.counts() == (0, 1)
    with pytest.raises(RedactionError, match="not reviewed"):
        redact(make_image(), SHA, "B", cfg)


def test_counts_report_reviewed_and_pending() -> None:
    cfg = config(
        A=entry(),
        B=entry(**PENDING, reviewed_by=None, reviewed_on=None, original_sha256="b" * 64),
        C=entry(original_sha256="c" * 64),
    )
    assert cfg.counts() == (2, 1)


@pytest.mark.parametrize("field", ["reviewed_by", "reviewed_on"])
def test_an_unreviewed_entry_cannot_carry_approval_details(field: str) -> None:
    with pytest.raises(RedactionError, match="unreviewed"):
        config(
            B=entry(reviewed=False, **{field: "Ali" if field == "reviewed_by" else "2026-12-05"})
        )


# ------------------------------------------------------------- missing records


def test_no_entry_fails_closed_for_any_name() -> None:
    cfg = config(B=entry())
    for name in ("OTHER", None):
        with pytest.raises(RedactionError, match="no redaction entry"):
            redact(make_image(), "d" * 64, name, cfg)


def test_an_empty_registry_blocks_everything() -> None:
    with pytest.raises(RedactionError, match="no redaction entry"):
        redact(make_image(), SHA, "B", config())


def test_a_missing_or_unreadable_config_file_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(RedactionError, match="not readable"):
        load_config(tmp_path / "absent.json")
    with pytest.raises(RedactionError, match="not readable"):
        load_config(tmp_path)  # a directory


# ------------------------------------------------------------ mismatch records


def test_hash_mismatch_fails_closed() -> None:
    cfg = config(B=entry())
    with pytest.raises(RedactionError, match="does not match"):
        redact(make_image(), "b" * 64, "B", cfg)


def test_a_known_name_never_falls_back_to_another_entrys_hash() -> None:
    cfg = config(A=entry(), B=entry(original_sha256="b" * 64))
    with pytest.raises(RedactionError, match="does not match"):
        redact(make_image(), "b" * 64, "A", cfg)


def test_dimension_mismatch_fails_closed() -> None:
    with pytest.raises(RedactionError, match="entry says"):
        redact(make_image((W + 1, H)), SHA, "B", config(B=entry()))


def test_a_malformed_image_hash_is_rejected() -> None:
    for bad in ("", "A" * 64, "a" * 63, "g" * 64):
        with pytest.raises(RedactionError, match="64 lowercase hex"):
            redact(make_image(), bad, "B", config(B=entry()))


def test_only_pillow_images_are_accepted() -> None:
    for bad in (b"bytes", "path.png", None):
        with pytest.raises(TypeError, match="Pillow"):
            redact(bad, SHA, "B", config(B=entry()))  # type: ignore[arg-type]


# ------------------------------------------------------------- invalid records


def bad_regions() -> list[tuple[str, list[dict[str, Any]]]]:
    gps = "gps"
    return [
        ("not integers (float)", [{"box": [1.5, 1, 9, 9], "reason": gps}]),
        ("not integers (string)", [{"box": ["1", 1, 9, 9], "reason": gps}]),
        ("not integers (bool)", [{"box": [True, 1, 9, 9], "reason": gps}]),
        ("negative", [{"box": [-1, 1, 9, 9], "reason": gps}]),
        ("empty width", [{"box": [5, 1, 5, 9], "reason": gps}]),
        ("empty height", [{"box": [1, 5, 9, 5], "reason": gps}]),
        ("inverted x", [{"box": [9, 1, 5, 9], "reason": gps}]),
        ("inverted y", [{"box": [1, 9, 9, 5], "reason": gps}]),
        ("too few numbers", [{"box": [1, 1, 9], "reason": gps}]),
        ("too many numbers", [{"box": [1, 1, 9, 9, 9], "reason": gps}]),
        ("outside right", [{"box": [1, 1, W + 1, 9], "reason": gps}]),
        ("outside bottom", [{"box": [1, 1, 9, H + 1], "reason": gps}]),
        ("unknown reason", [{"box": [1, 1, 9, 9], "reason": "because"}]),
        ("missing reason", [{"box": [1, 1, 9, 9]}]),
        ("extra key", [{"box": [1, 1, 9, 9], "reason": gps, "note": "x"}]),
    ]


@pytest.mark.parametrize(("label", "regions"), bad_regions(), ids=[b[0] for b in bad_regions()])
def test_invalid_regions_make_the_whole_config_invalid(
    label: str, regions: list[dict[str, Any]]
) -> None:
    with pytest.raises(RedactionError, match="invalid redaction configuration"):
        config(B=entry(regions=regions))
    with pytest.raises(RedactionError, match="invalid redaction configuration"):
        config(B=entry(exceptions=regions))  # exceptions are validated the same way


def test_the_exception_only_reason_is_valid_for_exceptions_and_never_for_masks() -> None:
    special = "numeric_annotation_over_printed_value"
    box = [20, 10, 30, 20]
    cfg = config(B=entry(exceptions=[{"box": box, "reason": special}]))
    assert cfg.entries["B"].exceptions[0].reason == special
    result = redact(make_image(), SHA, "B", cfg)
    assert result.mask_count == 1  # the exception is not applied
    assert result.image.getpixel((25, 15)) != (0, 0, 0)
    with pytest.raises(RedactionError, match="invalid redaction configuration"):
        config(B=entry(regions=[{"box": box, "reason": special}]))


def test_exceptions_still_take_every_ordinary_reason() -> None:
    for reason in ("handwriting", "stamp", "other"):
        exc = [{"box": [20, 10, 30, 20], "reason": reason}]
        assert config(B=entry(exceptions=exc)).entries["B"].exceptions[0].reason == reason


def test_the_exceptions_key_is_optional() -> None:
    data = entry()
    del data["exceptions"]
    assert config(B=data).entries["B"].exceptions == []


def test_one_bad_entry_invalidates_the_good_ones_beside_it() -> None:
    bad = entry(original_sha256="b" * 64, regions=[{"box": [9, 1, 5, 9], "reason": "gps"}])
    with pytest.raises(RedactionError):
        config(GOOD=entry(), BAD=bad)


@pytest.mark.parametrize(
    "fields",
    [
        {"reviewed_by": None},
        {"reviewed_by": ""},
        {"reviewed_by": "Claude"},
        {"reviewed_by": "ali"},
        {"reviewed_on": None},
        {"reviewed_on": "05/12/2026"},
        {"reviewed_on": "2026-02-30"},
        {"reviewed_on": "2999-01-01"},
        {"reviewed": "true"},
        {"reviewed": 1},
    ],
)
def test_an_approval_must_be_complete_and_by_ali(fields: dict[str, Any]) -> None:
    with pytest.raises(RedactionError, match="invalid redaction configuration"):
        config(B=entry(**fields))


@pytest.mark.parametrize(
    "fields",
    [
        {"original_sha256": "xyz"},
        {"original_sha256": "A" * 64},
        {"width": 0},
        {"height": -1},
        {"width": "40"},
        {"regions": None},
        {"unexpected": 1},
    ],
)
def test_invalid_entry_fields_are_rejected(fields: dict[str, Any]) -> None:
    with pytest.raises(RedactionError, match="invalid redaction configuration"):
        config(B=entry(**fields))


def test_a_missing_required_key_is_rejected() -> None:
    for key in ("original_sha256", "width", "height", "reviewed", "regions"):
        data = entry()
        del data[key]
        with pytest.raises(RedactionError, match="invalid redaction configuration"):
            config(B=data)


def test_two_entries_may_not_share_one_hash() -> None:
    with pytest.raises(RedactionError, match="share one original_sha256"):
        config(A=entry(), B=entry())


@pytest.mark.parametrize("name", ["", "has space", "../escape", "a/b", "x" * 65])
def test_bill_ids_are_restricted(name: str) -> None:
    with pytest.raises(RedactionError, match="invalid redaction configuration"):
        config(**{name: entry()})


@pytest.mark.parametrize("text", ["", "not json", "[]", '"x"', "null", '{"B": []}'])
def test_malformed_json_is_rejected(text: str) -> None:
    with pytest.raises(RedactionError, match="invalid redaction configuration"):
        parse_config(text)


def test_the_error_message_names_the_problem_without_leaking_values() -> None:
    with pytest.raises(RedactionError) as info:
        config(B=entry(regions=[{"box": [9, 1, 5, 9], "reason": "gps"}]))
    assert "x1 > x0" in str(info.value)


def test_load_config_reads_a_valid_file(tmp_path: Path) -> None:
    path = tmp_path / "redaction.json"
    path.write_text(json.dumps({"B": entry()}), encoding="utf-8")
    assert load_config(path).entries["B"].width == W


def test_pixel_verification_failure_is_an_error() -> None:
    region = redaction.Region(box=(5, 5, 15, 10), reason="gps")
    with pytest.raises(RedactionError, match="mask verification failed"):
        redaction._verify_masks(make_image(), [region])  # an unmasked image must be refused


# ------------------------------------------------- RedactedImage is the only way in


def test_a_redacted_image_cannot_be_built_directly() -> None:
    kwargs: dict[str, Any] = {
        "image": make_image(),
        "bill_id": "B",
        "masked_sha256": "0" * 64,
        "entry_sha256": "0" * 64,
        "mask_count": 0,
    }
    with pytest.raises(TypeError, match="redact"):
        RedactedImage(**kwargs)
    with pytest.raises(TypeError, match="redact"):
        RedactedImage(**kwargs, token=object())


def test_require_redacted_accepts_only_the_real_thing() -> None:
    good = redact(make_image(), SHA, "B", config(B=entry()))
    assert require_redacted(good) is good
    for bad in (b"bytes", "path.png", Path("x.png"), make_image(), None):
        with pytest.raises(TypeError, match="RedactedImage"):
            require_redacted(bad)


def test_only_redaction_py_constructs_a_redacted_image() -> None:
    offenders = [
        path.name
        for path in SOURCE_DIR.glob("*.py")
        if path.name != "redaction.py" and re.search(r"\bRedactedImage\(", path.read_text("utf-8"))
    ]
    assert offenders == []


# ------------------------------------------------------------------ previews


def test_a_preview_writes_only_masked_pixels_into_the_given_folder(tmp_path: Path) -> None:
    result = redact(make_image(), SHA, "B", config(B=entry()))
    path = write_preview(result, directory=tmp_path / "masked")
    assert path == tmp_path / "masked" / "B.png"
    with Image.open(path) as saved:
        assert saved.size == (W, H)
        assert saved.crop((5, 5, 15, 10)).getextrema() == ((0, 0), (0, 0), (0, 0))


def test_the_default_preview_folder_is_the_ignored_masked_folder() -> None:
    assert MASKED_DIR == SOURCE_DIR / ".masked"


@pytest.mark.parametrize("name", ["../escape", "a/b", "", "x y", "..", "a.png"])
def test_preview_names_cannot_escape_the_folder(tmp_path: Path, name: str) -> None:
    result = redact(make_image(), SHA, "B", config(B=entry()))
    if name == "":
        assert write_preview(result, name, tmp_path).name == "B.png"  # empty falls back to the id
        return
    with pytest.raises(RedactionError, match="preview name"):
        write_preview(result, name, tmp_path)
    assert list(tmp_path.rglob("*")) == []


def test_a_preview_needs_a_redacted_image(tmp_path: Path) -> None:
    with pytest.raises(TypeError, match="RedactedImage"):
        write_preview(make_image(), "B", tmp_path)  # type: ignore[arg-type]
    assert list(tmp_path.iterdir()) == []


# ------------------------------------------------------- the committed registry


def test_the_committed_registry_is_valid() -> None:
    cfg = load_config(REDACTION_CONFIG_PATH)
    for key, item in cfg.entries.items():
        if item.reviewed:
            assert item.reviewed_by == "Ali", key
