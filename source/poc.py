"""First proof-of-concept runner (SPEC §9.10): one approved, masked bill, one request.

Only ``KESC_0004`` is allowed. The image goes through the existing gate (``redaction.redact``),
so only its approved ``RedactedImage`` can reach ``GeminiClient``. Without ``--send`` nothing is
requested and ``.env`` is not read: the gate and preprocessing run and sizes and hashes are
printed. Output holds counts and hashes, never bill values, pixels or response text; the raw
response stays in the local interaction log.
"""

from __future__ import annotations

import argparse
import sys
import uuid
from collections.abc import Callable, Sequence
from pathlib import Path

from pydantic import ValidationError

import imaging
import redaction
from cache import canonical_json, sha256_hex
from config import (
    DEFAULT_MAX_IMAGE_SIDE,
    LLM_LOG_PATH,
    REDACTION_CONFIG_PATH,
    SOURCE_DIR,
    PearlSenseError,
    Settings,
    load_settings,
)
from gemini_client import GeminiClient, Prompt, load_prompt
from interaction_log import InteractionLog, InteractionRecord
from schemas import ExtractedBill, gemini_response_schema

BILL_ID = "KESC_0004"
BILLS_DIR = SOURCE_DIR / "data" / "challenge" / "train" / "bills"
PROMPT_PATH = SOURCE_DIR / "prompts" / "extraction.md"
PROMPT_VERSION = "extraction-v1"


def gate(folder: Path, config_path: Path) -> tuple[redaction.RedactedImage, str]:
    """Load ``KESC_0004`` and run the redaction gate. Returns the ``RedactedImage`` and the hash."""
    matches = [p for p in imaging.list_images(folder) if p.stem == BILL_ID]
    if len(matches) != 1:
        raise PearlSenseError(f"{BILL_ID}: expected exactly one image, found {len(matches)}")
    image, digest = imaging.load_image(matches[0])
    config = redaction.load_config(config_path)
    return redaction.redact(image, digest, BILL_ID, config), digest


def validation_errors(exc: ValidationError) -> list[dict[str, str]]:
    """Field path and error type only; never the offending input (SPEC §9.4)."""
    return [
        {"path": ".".join(str(part) for part in err["loc"]), "type": err["type"]}
        for err in exc.errors(include_input=False, include_url=False, include_context=False)
    ]


def summarize(bill: ExtractedBill) -> str:
    """Counts of what was extracted, with no values."""
    return (
        f"provider {bill.provider}; registers {len(bill.registers)}; charges {len(bill.charges)}; "
        f"taxes {len(bill.taxes)}; history rows {len(bill.history)}; "
        f"payment rows {len(bill.payment_history)}; late tiers {len(bill.late_tiers)}; "
        f"notes {sorted(bill.notes)}; net-metering evidence {sorted(bill.net_metering_evidence)}"
    )


def _check_prompt() -> Prompt:
    prompt = load_prompt(PROMPT_PATH)
    if prompt.version != PROMPT_VERSION:
        raise PearlSenseError(f"expected prompt {PROMPT_VERSION}, found {prompt.version}")
    return prompt


def main(
    argv: Sequence[str] | None = None,
    *,
    folder: Path = BILLS_DIR,
    config_path: Path = REDACTION_CONFIG_PATH,
    log_path: Path = LLM_LOG_PATH,
    settings_loader: Callable[[], Settings] = load_settings,
    client_factory: Callable[[Settings, InteractionLog], GeminiClient] = GeminiClient,
) -> int:
    parser = argparse.ArgumentParser(prog="poc.py", description=__doc__)
    parser.add_argument("--send", action="store_true", help="make the one real request")
    args = parser.parse_args(argv)

    try:
        prompt = _check_prompt()
        schema = gemini_response_schema()
        redacted, digest = gate(folder, config_path)
        prepared = imaging.preprocess(redacted.image, DEFAULT_MAX_IMAGE_SIDE)
    except PearlSenseError as exc:
        print(f"BLOCKED {exc}", file=sys.stderr)
        return 1
    print(f"gate passed: {type(redacted).__name__} for {redacted.bill_id}")
    print(f"masked regions: {redacted.mask_count}")
    print(f"original sha256 {digest}; masked pixels sha256 {redacted.masked_sha256}")
    print(f"prompt {prompt.version} sha256 {prompt.sha256}")
    print(f"schema sha256 {sha256_hex(canonical_json(schema))}")
    print(f"image to send: {prepared.width}x{prepared.height} PNG, {len(prepared.png)} bytes")
    print(f"image sha256 {prepared.sha256}")
    if not args.send:
        print("dry run: no request made and .env not read.")
        print("pass --send to make the one request.")
        return 0

    try:
        settings = settings_loader()
        log = InteractionLog(log_path, secrets=[settings.gemini_api_key])
        client = client_factory(settings, log)
        result = client.generate(
            redacted, prompt, schema, kind="poc", run_id=str(uuid.uuid4()), original_sha256=digest
        )
    except PearlSenseError as exc:
        print(f"REQUEST FAILED {exc}", file=sys.stderr)
        return 1
    print(f"response received: record {result.record_id}; finish {result.finish_reason}")
    print(f"usage {result.usage}")
    try:
        bill = ExtractedBill.model_validate_json(result.text)
    except ValidationError as exc:
        errors = validation_errors(exc)
        log.write(
            InteractionRecord(
                kind="poc", bill_request_id=result.record_id, bill_id=BILL_ID,
                parent_record_id=result.record_id, outcome="validation_failed",
                model_requested=settings.model_name, validation_errors=errors,
            )
        )  # fmt: skip
        print(
            f"VALIDATION FAILED: {len(errors)} error(s); first paths: {errors[:5]}", file=sys.stderr
        )
        return 2
    print(f"strict validation passed: {summarize(bill)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
