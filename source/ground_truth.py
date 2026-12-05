"""Training ground-truth templates and validator (SPEC §18.3).

    python ground_truth.py --init        # write one incomplete template per training bill
    python ground_truth.py --validate    # check the five completed files

Ground truth is drafted and verified by hand from the local images; nothing here reads an image or
a cached extraction, so a template holds no bill values. A file is one ``ExtractedBill``: every
key present, values you cannot read set to ``null``.

A template is an incomplete draft on purpose. ``provider`` and ``bill_month`` start as ``null``
(the schema requires them), and a ``_draft`` block carries the instructions. The validator refuses
a file that still has the ``_draft`` block, so removing it is the explicit step that says "I
checked every field". Reports name the file, the field path and the kind of problem, never a value.
"""

from __future__ import annotations

import argparse
import json
import sys
import typing
from collections.abc import Sequence
from pathlib import Path
from typing import Any, get_args, get_origin

from pydantic import BaseModel, ValidationError

from checks import expected_provider
from config import GROUND_TRUTH_TRAIN_DIR
from schemas import (
    Cell,
    ChargeType,
    Evidence,
    ExtractedBill,
    FuelAdjustment,
    LateTier,
    Note,
    Provider,
    TaxType,
)

#: The five training bills (SPEC §4.2). File names are ``<bill_id>.json``.
TRAIN_BILL_IDS = ("IESCO_0004", "KESC_0004", "KESC_0008", "LESCO_0005", "LESCO_0006")
DRAFT_KEY = "_draft"

_RULES = (
    "Amounts are strings exactly as printed, such as '1243' or '-370.76': no commas, not numbers.",
    "Dates are 'YYYY-MM-DD' and bill_month is 'YYYY-MM'.",
    "Use null for a value that is not printed or cannot be read; use [] for an empty list.",
    "history payment is set exactly when payment_cell is 'amount' (a printed 0 is an amount; "
    "an empty cell is 'blank').",
    "Fill provider and bill_month (null is not allowed for them), then delete this _draft block.",
)


def _model_of(annotation: Any) -> type[BaseModel] | None:
    """The model class in ``Model``, ``Model | None`` or ``list[Model]``, else ``None``."""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation
    for arg in get_args(annotation):
        if (found := _model_of(arg)) is not None:
            return found
    return None


def _blank(model: type[BaseModel]) -> dict[str, None]:
    return dict.fromkeys(model.model_fields)


def _placeholder(annotation: Any) -> Any:
    if get_origin(annotation) is list:
        return []
    model = _model_of(annotation)
    if model is not None and not get_args(annotation):  # a required nested object
        return _blank(model)
    return None


def _literals(annotation: Any) -> list[str]:
    """The values of a ``Literal[...]`` annotation, with or without ``| None``."""
    if get_origin(annotation) is typing.Literal:
        return [str(v) for v in get_args(annotation)]
    return [v for arg in get_args(annotation) for v in _literals(arg)]


def _row_shapes() -> dict[str, Any]:
    shapes: dict[str, Any] = {}
    for name, field in ExtractedBill.model_fields.items():
        model = _model_of(field.annotation)
        if (model is not None and get_origin(field.annotation) is list) or model is FuelAdjustment:
            shapes[name] = _blank(model)
    return shapes


def _allowed() -> dict[str, list[str]]:
    return {
        "provider": _literals(Provider),
        "charges[].type": _literals(ChargeType),
        "taxes[].type": _literals(TaxType),
        "history[].payment_cell": _literals(Cell),
        "late_tiers[].window": _literals(LateTier.model_fields["window"].annotation),
        "fuel_adjustment.source": _literals(FuelAdjustment.model_fields["source"].annotation),
        "net_metering_evidence[]": _literals(Evidence),
        "notes[]": _literals(Note),
    }


def build_template() -> dict[str, Any]:
    """An incomplete draft: every ``ExtractedBill`` key, no values, plus the ``_draft`` block."""
    template: dict[str, Any] = {
        DRAFT_KEY: {
            "status": "INCOMPLETE DRAFT: not ground truth until every field is verified by hand",
            "rules": list(_RULES),
            "row_shapes": _row_shapes(),
            "allowed_values": _allowed(),
        }
    }
    for name, field in ExtractedBill.model_fields.items():
        template[name] = _placeholder(field.annotation)
    return template


def write_templates(directory: Path, bill_ids: Sequence[str] = TRAIN_BILL_IDS) -> list[str]:
    """Write one template per bill, never overwriting a file. Returns one line per bill."""
    directory.mkdir(parents=True, exist_ok=True)
    lines = []
    for bill_id in bill_ids:
        path = directory / f"{bill_id}.json"
        try:
            with path.open("x", encoding="utf-8") as handle:
                handle.write(json.dumps(build_template(), indent=2) + "\n")
        except FileExistsError:
            lines.append(f"{bill_id}: file exists, left unchanged")
        else:
            lines.append(f"{bill_id}: incomplete template written")
    return lines


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [key for key, _ in pairs]
    repeated = sorted({k for k in keys if keys.count(k) > 1})
    if repeated:
        raise ValueError(f"duplicate key {', '.join(repeated)}")
    return dict(pairs)


def validate_file(path: Path, bill_id: str | None = None) -> list[str]:
    """Problems with one completed file (empty means valid). Never quotes a value."""
    name = path.name
    bill_id = bill_id or path.stem
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_no_duplicates)
    except OSError:
        return [f"{name}: file is missing or unreadable"]
    except ValueError as exc:  # JSONDecodeError, UnicodeDecodeError and duplicate keys
        kind = "has a duplicate key" if "duplicate key" in str(exc) else "is not valid JSON"
        return [f"{name}: {kind}"]
    if not isinstance(data, dict):
        return [f"{name}: the top level must be one JSON object"]
    problems: list[str] = []
    if DRAFT_KEY in data:
        problems.append(
            f"{name}: still an incomplete draft; verify every field, then delete the "
            f"{DRAFT_KEY} block"
        )
        data = {k: v for k, v in data.items() if k != DRAFT_KEY}
    try:
        bill = ExtractedBill.model_validate(data)
    except ValidationError as exc:
        for error in exc.errors(include_input=False, include_url=False):
            where = ".".join(str(part) for part in error["loc"]) or "(file)"
            problems.append(f"{name}: {where}: {error['msg']}")
        return problems
    expected = expected_provider(bill_id)
    if expected is not None and bill.provider != expected:
        problems.append(f"{name}: provider does not match the {expected} prefix of {bill_id}")
    return problems


def validate_directory(directory: Path, bill_ids: Sequence[str] = TRAIN_BILL_IDS) -> list[str]:
    """Validate all five files; a missing file or an unexpected ``*.json`` is a problem."""
    problems: list[str] = []
    for bill_id in bill_ids:
        path = directory / f"{bill_id}.json"
        if not path.exists():
            problems.append(f"{path.name}: not drafted yet (run --init)")
        else:
            problems.extend(validate_file(path, bill_id))
    expected = {f"{b}.json" for b in bill_ids}
    problems.extend(
        f"{p.name}: not one of the training bills"
        for p in sorted(directory.glob("*.json")) if p.name not in expected
    )  # fmt: skip
    return problems


def main(argv: Sequence[str] | None = None, *, directory: Path = GROUND_TRUTH_TRAIN_DIR) -> int:
    """Command line. Returns 0 when done or valid, 1 on any problem."""
    parser = argparse.ArgumentParser(prog="ground_truth.py", description=__doc__.split("\n\n")[0])
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--init", action="store_true", help="write incomplete templates")
    action.add_argument("--validate", action="store_true", help="validate the completed files")
    args = parser.parse_args(argv)
    if args.init:
        for line in write_templates(directory):
            print(line)
        return 0
    problems = validate_directory(directory)
    for problem in problems:
        print(f"  - {problem}", file=sys.stderr)
    print(f"{len(TRAIN_BILL_IDS) - len({p.split(':')[0] for p in problems})} of "
          f"{len(TRAIN_BILL_IDS)} files valid, {len(problems)} problem(s)")  # fmt: skip
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
