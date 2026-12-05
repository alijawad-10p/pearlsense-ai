"""Training-answer tests (SPEC stage 7): 60 answers from the validated ground truth.
Synthetic bills for behaviour; the committed ground truth is checked for structure only."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest
from factories import hist, make_bill

import ground_truth
import training_answers
from answers import QUESTION_IDS
from config import GROUND_TRUTH_TRAIN_DIR, TEMPLATES_DIR, TemplateError
from exporter import LEVEL2_HEADER
from ground_truth import TRAIN_BILL_IDS
from training_answers import TrainingAnswersError

PROVIDERS = {"IESCO": "IESCO", "KESC": "KE", "LESCO": "LESCO"}


def write_truth(folder: Path, **changes: object) -> Path:
    """Five valid synthetic ground-truth files (one history row so answers have some data)."""
    folder.mkdir(parents=True, exist_ok=True)
    for bill_id in TRAIN_BILL_IDS:
        provider = PROVIDERS[bill_id.split("_")[0]]
        bill = make_bill(
            provider=provider, units_consumed="100", history=[hist("Aug 26", "90", "900")]
        )
        data = {**json.loads(bill.model_dump_json()), **changes}
        (folder / f"{bill_id}.json").write_text(json.dumps(data), encoding="utf-8")
    return folder


def questions() -> dict[str, str]:
    return training_answers.question_texts(TEMPLATES_DIR)


# ------------------------------------------------------------------ questions


def test_question_text_comes_from_the_template_for_q1_to_q12() -> None:
    texts = questions()
    assert set(texts) == set(QUESTION_IDS) and len(texts) == 12
    assert all(t.strip() for t in texts.values())
    assert any("don't" in t for t in texts.values())  # the straight apostrophe is kept


def test_a_template_with_conflicting_or_missing_questions_is_refused(tmp_path: Path) -> None:
    header = ",".join(LEVEL2_HEADER)
    (tmp_path / "level2.csv").write_text(f"{header}\nB,Q1,one,\nC,Q1,other,\n", encoding="utf-8")
    with pytest.raises(TemplateError, match="two different texts"):
        training_answers.question_texts(tmp_path)
    (tmp_path / "level2.csv").write_text(f"{header}\nB,Q1,one,\n", encoding="utf-8")
    with pytest.raises(TemplateError, match="no question text"):
        training_answers.question_texts(tmp_path)


# ------------------------------------------------------------------ building


def test_sixty_rows_five_bills_by_twelve_questions_in_order(tmp_path: Path) -> None:
    truth = training_answers.load_truth(write_truth(tmp_path / "gt"))
    rows = training_answers.build_rows(truth, questions())
    assert len(rows) == 60 == training_answers.REQUIRED_ROWS
    assert [(r[0], r[1]) for r in rows] == [(b, q) for b in TRAIN_BILL_IDS for q in QUESTION_IDS]
    assert all(len(r) == 4 and all(cell.strip() for cell in r) for r in rows)
    assert all(r[2] == questions()[r[1]] for r in rows)
    assert training_answers.verify_rows(rows, questions()) == []
    assert rows == training_answers.build_rows(truth, questions())  # deterministic


def test_answers_follow_the_ground_truth_and_a_null_is_never_invented(tmp_path: Path) -> None:
    low = training_answers.build_rows(
        training_answers.load_truth(write_truth(tmp_path / "a")), questions()
    )
    high = training_answers.build_rows(
        training_answers.load_truth(write_truth(tmp_path / "b", units_consumed="777")),
        questions(),
    )
    assert low != high  # the units in the ground truth reach the answers
    assert any("777" in r[3] for r in high) and not any("777" in r[3] for r in low)
    empty = training_answers.build_rows(
        training_answers.load_truth(write_truth(tmp_path / "c", units_consumed=None, history=[])),
        questions(),
    )
    assert any("doesn't show" in r[3] for r in empty)  # SPEC §12.1 wording, no empty cell


def test_the_module_never_touches_the_cache_the_extractor_or_gemini() -> None:
    tree = ast.parse(Path(training_answers.__file__).read_text(encoding="utf-8"))
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names
    }
    assert not imported & {"cache", "extractor", "gemini_client", "pipeline", "evaluate", "imaging"}


def test_invalid_ground_truth_stops_before_anything_is_written(tmp_path: Path) -> None:
    out = tmp_path / "out" / "answers.csv"
    ground_truth.write_templates(tmp_path / "drafts")  # incomplete drafts
    with pytest.raises(TrainingAnswersError, match="not valid"):
        training_answers.publish(out, truth_dir=tmp_path / "drafts")
    with pytest.raises(TrainingAnswersError, match="not valid"):
        training_answers.publish(out, truth_dir=tmp_path / "missing")
    assert not out.exists() and not out.parent.exists()


# ------------------------------------------------------------------ verification


def test_verify_rows_reports_every_kind_of_problem_without_quoting_a_cell(tmp_path: Path) -> None:
    truth = training_answers.load_truth(write_truth(tmp_path / "gt"))
    rows = training_answers.build_rows(truth, questions())
    canary = "CANARY-4242"
    assert training_answers.verify_rows(rows[:-1], questions())  # 59 rows
    swapped = [list(r) for r in rows]
    swapped[0], swapped[1] = swapped[1], swapped[0]
    assert any("order" in p for p in training_answers.verify_rows(swapped, questions()))
    blank = [list(r) for r in rows]
    blank[3][3] = "  "
    assert any("empty" in p for p in training_answers.verify_rows(blank, questions()))
    changed = [list(r) for r in rows]
    changed[4][2] = canary
    problems = training_answers.verify_rows(changed, questions())
    assert any("question differs" in p for p in problems)
    assert not any(canary in p for p in problems)


# ------------------------------------------------------------------ publishing and command line


def test_publish_writes_a_verified_level2_shaped_file_and_keeps_an_existing_one(
    tmp_path: Path,
) -> None:
    truth_dir, out = write_truth(tmp_path / "gt"), tmp_path / "eval" / "answers.csv"
    rows = training_answers.publish(out, truth_dir=truth_dir)
    body = training_answers.read_file(out)
    assert body == rows and len(body) == 60
    assert out.read_text(encoding="utf-8").splitlines()[0] == ",".join(LEVEL2_HEADER)
    assert not list(out.parent.glob(".*.tmp"))
    before = out.read_bytes()
    with pytest.raises(TrainingAnswersError, match="already exists"):
        training_answers.publish(out, truth_dir=truth_dir)
    assert out.read_bytes() == before
    write_truth(tmp_path / "gt", units_consumed="555")
    training_answers.publish(out, truth_dir=truth_dir, replace=True)
    assert out.read_bytes() != before


def test_a_failed_run_leaves_no_file_and_no_temporary(tmp_path: Path) -> None:
    out = tmp_path / "answers.csv"
    bad_templates = tmp_path / "templates"
    bad_templates.mkdir()
    (bad_templates / "level2.csv").write_text(",".join(LEVEL2_HEADER) + "\nB,Q1,one,\n")
    with pytest.raises(TemplateError):
        training_answers.publish(
            out, truth_dir=write_truth(tmp_path / "gt"), templates_dir=bad_templates
        )
    assert list(tmp_path.glob("answers*")) == [] and list(tmp_path.glob(".answers*")) == []


def test_command_line_success_and_refusal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    truth_dir, out = write_truth(tmp_path / "gt"), tmp_path / "answers.csv"
    assert training_answers.main(["--out", str(out)], truth_dir=truth_dir) == 0
    printed = capsys.readouterr().out
    assert "60 answers" in printed and all(f"{b}: 12 answers" in printed for b in TRAIN_BILL_IDS)
    assert "doesn't" not in printed  # no answer text is printed
    assert training_answers.main(["--out", str(out)], truth_dir=truth_dir) == 1
    assert "already exists" in capsys.readouterr().err


# ------------------------------------------------------------------ the committed ground truth


def test_the_committed_ground_truth_gives_sixty_complete_answers(tmp_path: Path) -> None:
    out = tmp_path / "answers.csv"
    rows = training_answers.publish(out, truth_dir=GROUND_TRUTH_TRAIN_DIR)
    assert len(rows) == 60
    assert {r[0] for r in rows} == set(TRAIN_BILL_IDS)
    assert all(sum(1 for r in rows if r[0] == b) == 12 for b in TRAIN_BILL_IDS)
    assert all(r[3].strip() for r in rows)
    assert training_answers.read_file(out) == rows


# ------------------------------------------------------------------ import separation

_FORBIDDEN_MODULES = (
    "google", "google.genai", "gemini_client", "extractor", "cache", "pipeline", "imaging",
    "redaction", "interaction_log", "evaluate",
)  # fmt: skip


def test_the_generator_loads_no_extraction_client_cache_or_sdk_at_import_or_run(
    tmp_path: Path,
) -> None:
    """In a fresh interpreter: import, build and write the 60 answers, then inspect sys.modules.

    The direct-import test above cannot see a module pulled in by a dependency; this one does.
    """
    source = Path(training_answers.__file__).resolve().parent
    script = (
        "import sys\n"
        f"sys.path.insert(0, {str(source)!r})\n"
        "import answers, training_answers\n"
        f"early = [m for m in {_FORBIDDEN_MODULES!r} if m in sys.modules]\n"
        f"code = training_answers.main(['--out', {str(tmp_path / 'fresh.csv')!r}])\n"
        f"late = [m for m in {_FORBIDDEN_MODULES!r} if m in sys.modules]\n"
        "print('RESULT', code, early, late)\n"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", script], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr[-500:]
    assert "RESULT 0 [] []" in done.stdout, done.stdout[-500:]
    assert (tmp_path / "fresh.csv").exists()
