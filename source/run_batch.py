"""Batch runner (SPEC §14): bills folder in, ``level1.csv`` and ``level2.csv`` out.

    python run_batch.py --bills data/challenge/test/bills --templates data/templates --out ../output

Every bill goes through ``pipeline.process_folder`` (redaction gate included); this module only
reads the templates, writes and verifies the CSVs and writes a local run report. A failed bill
still gets rows and never stops the others. Console output and the report hold statuses, check
IDs and counts only: never bill values.

Exit codes: 0 every bill succeeded with no review items; 1 a bill or the verification failed, or
the run could not start; 2 completed with review items (a persistent ``provider_mismatch``).
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import exporter
from cache import canonical_json, sha256_hex
from config import (
    ERROR_LOG_PATH,
    LOG_DIR,
    REDACTION_CONFIG_PATH,
    REPO_ROOT,
    SOURCE_DIR,
    TEMPLATES_DIR,
    PearlSenseError,
    Settings,
    load_settings,
)
from exporter import REQUIRED_LEVEL1_ROWS, REQUIRED_LEVEL2_ROWS
from extractor import PROMPTS_DIR, Extractor, build_extractor
from gemini_client import _git_state, load_prompt
from interaction_log import utc_now
from pipeline import BillResult, process_folder, record_error
from redaction import load_config
from schemas import gemini_response_schema

EXIT_OK, EXIT_FAILED, EXIT_REVIEW = 0, 1, 2
DEFAULT_BILLS = SOURCE_DIR / "data" / "challenge" / "test" / "bills"
RUNS_DIR = LOG_DIR / "runs"


def _flagged(result: BillResult) -> list[str]:
    return [c.id for c in result.checks if c.status == "flag"]


def exit_code(
    results: Sequence[BillResult], problems: Sequence[str], expected: Sequence[str] = ()
) -> int:
    """0, 1 or 2 (see the module docstring). No results, or a missing result, is a failure."""
    answered = {r.bill_id for r in results}
    missing = [bill_id for bill_id in expected if bill_id not in answered]
    if problems or missing or not results or any(r.status == "failed" for r in results):
        return EXIT_FAILED
    return EXIT_REVIEW if any(r.status == "provider_mismatch" for r in results) else EXIT_OK


def build_report(
    run_id: str,
    settings: Settings,
    results: Sequence[BillResult],
    problems: Sequence[str],
    code: int,
    *,
    use_cache: bool,
) -> dict[str, Any]:
    """The run report: per-bill status and flags, versions and hashes. No bill values."""
    prompts = [load_prompt(PROMPTS_DIR / f"{name}.md") for name in ("extraction", "schema_repair")]
    commit, dirty = _git_state()
    return {
        "run_id": run_id,
        "finished": utc_now(),
        "exit_code": code,
        "model": settings.model_name,
        "prompts": [{"name": p.name, "version": p.version, "sha256": p.sha256} for p in prompts],
        "response_schema_sha256": sha256_hex(canonical_json(gemini_response_schema())),
        "git_commit": commit,
        "git_dirty": dirty,
        "cache_enabled": use_cache,
        "cache_hits": sum(r.cache_hit for r in results),
        "verification_problems": list(problems),
        "bills": [
            {
                "bill_id": r.bill_id,
                "status": r.status,
                "provider_status": r.provider_status,
                "flagged_checks": _flagged(r),
                "cache_hit": r.cache_hit,
                "repaired": r.repaired,
                "reextracted": r.reextracted,
                "bill_request_id": r.bill_request_id,
                "error": r.error,
            }
            for r in results
        ],
    }


def _progress(number: int, total: int, result: BillResult) -> None:
    note = result.error or (f"flagged {','.join(_flagged(result))}" if _flagged(result) else "")
    print(f"[{number}/{total}] {result.bill_id}: {result.status}" + (f" ({note})" if note else ""))


def _stop(reason: str) -> int:
    print(
        f"STOPPED, no CSV files were written ({reason}). An earlier pair, if any, was kept "
        "as *.stale.",
        file=sys.stderr,
    )
    return EXIT_FAILED


def main(
    argv: Sequence[str] | None = None,
    *,
    settings_loader: Callable[[], Settings] = load_settings,
    extractor_factory: Callable[[Settings], Extractor] = build_extractor,
    redaction_path: Path = REDACTION_CONFIG_PATH,
    runs_dir: Path = RUNS_DIR,
    error_log: Path = ERROR_LOG_PATH,
    required_rows: tuple[int, int] = (REQUIRED_LEVEL1_ROWS, REQUIRED_LEVEL2_ROWS),
) -> int:
    parser = argparse.ArgumentParser(prog="run_batch.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--bills", type=Path, default=DEFAULT_BILLS)
    parser.add_argument("--templates", type=Path, default=TEMPLATES_DIR)
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "output")
    parser.add_argument("--no-cache", action="store_true", help="force fresh requests")
    parser.add_argument("--stage", default=None, help="implementation stage label for the log")
    parser.add_argument("--pace", type=float, default=0.0, help="seconds between bills")
    args = parser.parse_args(argv)

    run_id = str(uuid.uuid4())
    try:
        # Retire an earlier pair first: from here on, any failure or interruption leaves no
        # pair that looks current. The old data is kept as *.stale.
        exporter.retire_stale(args.out)
        templates = exporter.read_templates(args.templates)
        templates.check_shape(*required_rows)
        settings = settings_loader()
        if args.stage is not None:
            settings = replace(settings, stage=args.stage)
        config = load_config(redaction_path)
        extractor = extractor_factory(settings)
        print(f"run {run_id}: {len(templates.bill_ids)} bills, model {settings.model_name}")
        results = process_folder(
            args.bills, extractor=extractor, config=config, bill_ids=templates.bill_ids,
            run_id=run_id, use_cache=not args.no_cache, pace_seconds=args.pace,
            error_log=error_log, progress=_progress,
        )  # fmt: skip
    except PearlSenseError as exc:
        return _stop(str(exc))
    except OSError as exc:
        return _stop(f"file error: {type(exc).__name__}")
    except Exception as exc:
        record_error(error_log, run_id, "-", exc)
        return _stop(f"unexpected {type(exc).__name__}; the stack trace is in the local log")

    try:
        problems = exporter.publish_outputs(
            templates, {r.bill_id: r for r in results}, args.out,
            level1_rows=required_rows[0], level2_rows=required_rows[1],
        )  # fmt: skip
    except OSError as exc:
        problems = [f"the CSV files could not be published ({type(exc).__name__})"]
    except Exception as exc:
        record_error(error_log, run_id, "-", exc)
        problems = ["the CSV files could not be published (unexpected error; see the local log)"]
    code = exit_code(results, problems, templates.bill_ids)

    cache_hits = sum(r.cache_hit for r in results)
    report_path = runs_dir / run_id / "report.json"
    try:
        report = build_report(
            run_id, settings, results, problems, code, use_cache=not args.no_cache
        )
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        report_note = f"report: logs/runs/{run_id}/report.json"
    except Exception as exc:  # the CSVs are already decided; a missing report is a failed run
        if not isinstance(exc, OSError):
            record_error(error_log, run_id, "-", exc)
        report_note = f"report NOT written ({type(exc).__name__})"
        code = EXIT_FAILED

    counts = {s: sum(r.status == s for r in results) for s in ("ok", "provider_mismatch", "failed")}
    print(f"bills: {counts['ok']} ok, {counts['provider_mismatch']} provider_mismatch, "
          f"{counts['failed']} failed; cache hits {cache_hits}")  # fmt: skip
    print("verification: " + ("passed" if not problems else f"{len(problems)} problem(s)"))
    for problem in problems:
        print(f"  - {problem}", file=sys.stderr)
    print(report_note)
    print(f"exit code {code}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
