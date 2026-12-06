"""UI session state and backend orchestration (SPEC §15.3, §15.4, stage 9b). No Streamlit import.

This module only wires the existing backend together for the screens; it implements no extraction,
redaction, calculation, answer or export logic. Every model call sits behind an explicit function
a user action calls (``extract``, ``ask``, ``run_batch``); settings (and so ``.env``) are loaded
only inside those functions, after their own input checks, so loading or navigating a page never
reaches the model.

Privacy: an upload is held as bytes in the session. A temporary file exists only while it is
decoded and while ``process_bill`` runs, and is removed afterwards even on failure. The internal
bill ID is generated and never shown. Free-form questions are answered from the validated bill
data in the ``BillResult``; no image is kept there or passed on.
"""

from __future__ import annotations

import csv
import logging
import math
import re
import tempfile
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, cast, get_args

from pydantic import ValidationError

import errors
import exporter
import imaging
import redaction
from answers import (
    MAX_QUESTION_CHARS,
    FreeformAnswer,
    FreeformError,
    answer_freeform,
    plain_text,
)
from config import (
    CHALLENGE_DIR,
    REPO_ROOT,
    TEMPLATES_DIR,
    ConfigError,
    ExtractionError,
    ImageError,
    ModelError,
    PearlSenseError,
    RedactionError,
    Settings,
    TemplateError,
    load_settings,
)
from level1 import dumps_json
from pipeline import BillResult, process_bill, process_folder
from redaction import Entry, PreviewImage, RedactionConfig, Region, load_config
from run_batch import exit_code

if TYPE_CHECKING:
    from extractor import Extractor
    from gemini_client import GeminiClient

SESSION_KEY = "ps_session"
DEFAULT_BATCH_BILLS = CHALLENGE_DIR / "test" / "bills"
SAMPLE_DIR = CHALLENGE_DIR / "train" / "bills"
MAX_UPLOAD_BYTES = (
    10 * 1024 * 1024
)  # also set as server.maxUploadSize (MB) in .streamlit/config.toml
PROCESS_STEPS: tuple[str, ...] = ("Masking", "Extracting", "Validating", "Answering")
REQUIRED_BATCH_ROWS = (exporter.REQUIRED_LEVEL1_ROWS, exporter.REQUIRED_LEVEL2_ROWS)

Scope = Literal["upload", "extract", "ask", "batch"]
SCOPES: tuple[Scope, ...] = ("upload", "extract", "ask", "batch")

LOG = logging.getLogger("pearlsense.ui")  # technical details go here, not on the page
SettingsLoader = Callable[..., Settings]
ExtractorFactory = Callable[[Settings], "Extractor"]
ClientFactory = Callable[[Settings], "GeminiClient"]


class UiInputError(PearlSenseError):
    """The user's input cannot be used (a bad region box, an empty question, a bad folder)."""


class ApprovalRequired(PearlSenseError):
    """Extraction was asked for without an approved preview. Raised before settings are loaded."""


# ------------------------------------------------------------------ session state


@dataclass
class Upload:
    """One bill under review. The original image never leaves memory except to be decoded."""

    data: bytes = field(repr=False)
    suffix: str
    bill_id: str = field(repr=False)  # internal, generated, never displayed
    sha256: str = field(repr=False)
    image: Any = field(repr=False)  # PIL image, shown only after masking
    entry: Entry = field(repr=False)
    grid: bool = False
    canvas_n: int = 0  # bumped to clear the drawn box (a new chart key)

    @property
    def approved(self) -> bool:
        return self.entry.reviewed


@dataclass(frozen=True)
class QAItem:
    question: str
    answer: str
    source: Literal["calculated", "model"]
    estimate: bool = False


@dataclass(frozen=True)
class BatchRow:
    bill_id: str
    provider: str
    status: str
    provider_status: str
    flags: int
    cache_hit: bool
    error: str
    error_kind: str = ""
    flag_checks: tuple[tuple[str, str], ...] = ()  # (check id, name) of each flagged check

    @property
    def not_attempted(self) -> bool:
        """True for a bill a run never tried because an earlier one stopped it."""
        return self.status == "failed" and self.error.startswith("not attempted")


@dataclass
class BatchOutcome:
    """A finished batch: results, verification and the two CSVs held as bytes for download."""

    run_id: str
    rows: list[BatchRow]
    problems: list[str]
    exit_code: int
    level1: bytes = field(repr=False)
    level2: bytes = field(repr=False)
    level1_rows: int
    level2_rows: int
    required: tuple[int, int]
    review: list[str]
    location: str
    finished_at: float = 0.0  # time.time() when the run ended (for a daily-limit lock)


@dataclass
class Session:
    upload: Upload | None = None
    result: BillResult | None = field(default=None, repr=False)
    recent: list[str] = field(default_factory=list)
    history: list[QAItem] = field(default_factory=list)
    batch: BatchOutcome | None = None
    model_name: str | None = None
    blocked: str | None = None  # detection or redaction failed: Extract stays disabled
    # The last failed action of each kind, shown only where that kind belongs (an Ask error is
    # never an extraction or batch error) and cleared by the next action of the same kind.
    failures: dict[str, ErrorView] = field(default_factory=dict)
    uploader_n: int = 0  # bumped to clear the file widget
    seen_file: str | None = None
    notice: str | None = None  # shown once, as a toast, on the next page run
    retry: str | None = None  # a scope whose last action the person asked to run again
    last_ask: tuple[str, str] | None = None  # ("free" or "std", text or question id)
    pill_seen: str | None = None  # the standard question last asked from the pills


def get_session(store: Any) -> Session:
    """The session object held in ``st.session_state`` (or any mapping, for tests)."""
    session = store.get(SESSION_KEY)
    if not isinstance(session, Session):
        session = Session()
        store[SESSION_KEY] = session
    return session


# ------------------------------------------------------------------ error states (§15.5)


@dataclass(frozen=True)
class ErrorView:
    """What the page shows for one failure: a title and one sentence. ``details`` is for the log."""

    kind: Literal["error", "blocked", "warning"]
    title: str
    what: str
    details: str = ""
    action: Literal["none", "retry", "wait_retry"] = "none"
    wait_seconds: int = 0
    failed_at: float = 0.0  # time.time() of the failure, for the retry countdown
    kind_id: str = ""  # the errors.py kind of a model failure, "" otherwise
    reset_local: str = ""  # daily quota: when it resets, in the person's clock
    reset_at: float = 0.0  # daily quota: the reset moment (epoch seconds)


MODEL_LABEL_CHARS = 24


def model_label(loader: SettingsLoader | None = None) -> str:
    """The configured model name for the status pill, shortened; empty when it is not set."""
    try:
        name = (loader or load_settings)(require_model=False).model_name
    except Exception:  # an unreadable configuration just leaves the model out of the pill
        return ""
    name = name.strip()
    if name.startswith("<"):
        return ""
    return name if len(name) <= MODEL_LABEL_CHARS else name[: MODEL_LABEL_CHARS - 1] + "…"


def scrub_paths(text: str) -> str:
    """``text`` without this computer's paths: the repository shows as ``.``, a home as ``~``.

    Screenshots and shared pages must not carry a user name or a folder layout.
    """
    root = str(REPO_ROOT)
    tmp = tempfile.gettempdir()
    text = text.replace(root, ".").replace(str(Path.home()), "~").replace(tmp, "<temp>")
    return re.sub(r"(?:/Users|/home)/[^/\s\"'`)\]>]+", "~", text)


def error_view(exc: BaseException) -> ErrorView:
    """A title and one plain sentence; the exception type and message stay in ``details``."""
    detail = f"{type(exc).__name__}: {scrub_paths(str(exc))}"
    text = scrub_paths(str(exc))
    if isinstance(exc, ConfigError):
        return ErrorView(
            "error", errors.TITLES["auth"], "Check the API key, then restart the app.", detail,
            kind_id="auth",
        )  # fmt: skip
    if isinstance(exc, ApprovalRequired):
        return ErrorView(
            "blocked", "Approve the masked preview first",
            "Nothing is sent until you approve the preview shown.", detail,
        )  # fmt: skip
    if isinstance(exc, RedactionError):
        return ErrorView("blocked", "Blocked: the image cannot be sent", text, detail)
    if isinstance(exc, ImageError):
        return ErrorView("error", "The image could not be read", text, detail)
    if isinstance(exc, ModelError | ExtractionError):
        entry = errors.card(exc)
        return ErrorView(
            "error", entry.title, entry.sentence, entry.details, entry.action,
            entry.wait_seconds, kind_id=entry.kind, reset_local=entry.reset_local,
            reset_at=entry.reset_at,
        )  # fmt: skip
    if isinstance(exc, FreeformError | UiInputError):
        return ErrorView(
            "warning", "That input cannot be used", f"{text} Change it and try again.", detail
        )
    if isinstance(exc, TemplateError):
        return ErrorView("error", "The batch inputs are not valid", text, detail)
    return ErrorView("error", errors.TITLES["other"], "Please try again.", detail, "retry")


def locked(failure: ErrorView | None, now: float | None = None) -> str:
    """The helper line when ``failure`` keeps the primary action off, else an empty string.

    A daily limit lifts at its reset time; a rejected key lifts only when the app restarts
    (a new session).
    """
    if failure is None:
        return ""
    if failure.kind_id == "auth":
        return "Available after you restart the app"
    if failure.kind_id == "daily_quota" and (now or time.time()) < failure.reset_at:
        return f"Available after {failure.reset_local}"
    return ""


def fail(session: Session, scope: Scope, exc: BaseException) -> None:
    """Record ``exc`` as the failure of one kind of action."""
    view = error_view(exc)
    LOG.info("%s failed: %s | %s", scope, view.title, view.details)
    session.failures[scope] = replace(view, failed_at=time.time())


def failure_for(session: Session, *scopes: Scope) -> ErrorView | None:
    """The first recorded failure among ``scopes`` (the order given), if any."""
    return next((session.failures[s] for s in scopes if s in session.failures), None)


def clear_failures(session: Session, *scopes: Scope) -> None:
    for scope in scopes:
        session.failures.pop(scope, None)


# ------------------------------------------------------------------ stepper


def stepper_states(session: Session) -> dict[str, Any]:
    """Step states for the Dashboard stepper (SPEC §15.4 screen 2)."""
    if session.result is not None and session.upload is None:
        return dict.fromkeys(
            ("Decode", "Redact", "Review", "Extract", "Validate", "Answer"), "done"
        )
    if session.blocked is not None:
        return {"Decode": "done", "Redact": "failed"}
    upload = session.upload
    if upload is None:
        return {}
    if "extract" in session.failures and upload.approved:
        return {"Decode": "done", "Redact": "done", "Review": "done", "Extract": "failed"}
    if upload.approved:
        return {"Decode": "done", "Redact": "done", "Review": "done"}
    return {"Decode": "done", "Redact": "done", "Review": "active"}


def stepper_details(session: Session) -> dict[str, str]:
    """Status text that replaces the default word for a step (Redact shows the real count)."""
    upload = session.upload
    if upload is None or session.blocked is not None:
        return {}
    count = len(upload.entry.regions)
    return {"Redact": f"{count} masked"}


# ------------------------------------------------------------------ upload and redaction review


def _safe_suffix(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in imaging.IMAGE_SUFFIXES:
        raise ImageError("only PNG and JPEG images are supported")
    return suffix


def reset_upload(session: Session) -> None:
    """Drop the upload under review (and the blocked or failed state) and clear the file widget."""
    session.upload = None
    session.blocked = None
    clear_failures(session, "upload", "extract")
    session.uploader_n += 1
    session.seen_file = None


def start_upload(session: Session, data: bytes, filename: str) -> None:
    """Decode the upload, run local detection and open the review.

    The temporary file exists only inside this call. On a detection failure the upload is not
    kept, ``session.blocked`` is set and ``RedactionError`` propagates (no fallback).
    """
    session.upload = None
    session.blocked = None
    clear_failures(session, "upload", "extract")
    suffix = _safe_suffix(filename)
    if len(data) > MAX_UPLOAD_BYTES:
        raise ImageError(f"the file is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB")
    with tempfile.TemporaryDirectory(prefix="pearlsense-") as folder:
        path = Path(folder) / f"upload{suffix}"
        path.write_bytes(data)
        image, digest = imaging.load_image(path)
    try:
        entry = redaction.propose(image, digest)
    except RedactionError as exc:
        session.blocked = str(exc)
        raise
    session.upload = Upload(
        data=data, suffix=suffix, bill_id=f"UPLOAD_{uuid.uuid4().hex[:16]}", sha256=digest,
        image=image, entry=entry,
    )  # fmt: skip


@dataclass(frozen=True)
class Sample:
    """A local training bill offered as a starting point (it opens the normal review)."""

    provider: str  # KE, LESCO or IESCO
    number: int  # 1, 2, ... within the provider
    path: Path = field(repr=False)

    @property
    def label(self) -> str:
        return f"{self.provider} sample {self.number}"


_SAMPLE_PROVIDERS = {"IESCO": "IESCO", "LESCO": "LESCO", "KESC": "KE", "KE": "KE"}


def sample_bills(directory: Path | None = None) -> list[Sample]:
    """The PNG and JPEG files of the sample folder, named by provider. Only names are read."""
    folder = SAMPLE_DIR if directory is None else directory
    if not folder.is_dir():
        return []
    counts: dict[str, int] = {}
    found: list[Sample] = []
    for path in sorted(folder.iterdir()):
        provider = _SAMPLE_PROVIDERS.get(path.stem.split("_")[0].upper())
        if provider is None or path.suffix.lower() not in imaging.IMAGE_SUFFIXES:
            continue
        counts[provider] = counts.get(provider, 0) + 1
        found.append(Sample(provider, counts[provider], path))
    return sorted(found, key=lambda x: (x.provider, x.number))


def start_sample(session: Session, sample: Sample) -> None:
    """Open a sample in the normal review: detection, masked preview and explicit approval."""
    try:
        data = sample.path.read_bytes()
    except OSError as exc:
        raise ImageError("the sample bill could not be read") from exc
    start_upload(session, data, sample.path.name)


def current_preview(upload: Upload, *, grid: bool | None = None) -> PreviewImage:
    """The masked preview of the entry's regions: viewable, never sendable."""
    return redaction.preview(
        upload.image, upload.sha256, upload.bill_id, upload.entry,
        grid=upload.grid if grid is None else grid,
    )  # fmt: skip


def _require_upload(session: Session) -> Upload:
    if session.upload is None:
        raise UiInputError("there is no image under review")
    return session.upload


def add_region(session: Session, box: tuple[int, int, int, int], reason: str) -> None:
    """Add a mask by coordinates. The entry becomes unreviewed: approval is withdrawn."""
    upload = _require_upload(session)
    try:
        region = Region(box=box, reason=reason)  # type: ignore[arg-type]
        upload.entry = redaction.correct(upload.entry, add=[region])
    except (ValidationError, ValueError) as exc:
        raise UiInputError("that box is not valid for this image") from exc
    clear_failures(session, "upload", "extract")


DRAW_REASONS: tuple[str, ...] = ("other", *(r for r in get_args(redaction.Reason) if r != "other"))
MIN_DRAWN_SIDE = 4  # pixels: a click or a slip of the hand is not a region


def box_from_selection(selection: Any, width: int, height: int) -> tuple[int, int, int, int] | None:
    """The pixel box of a dragged rectangle, or None when nothing usable is selected.

    ``selection`` is the chart event's selection (``{"brush": {"x": [x0, x1], "y": [y0, y1]}}``),
    which is in image pixels (the chart's scales are 1:1 with the image, y reversed). The box is
    rounded outward and clamped to the image; it is then added with ``add_region``, so the same
    validation applies as for typed coordinates.
    """
    try:
        brush = selection["brush"]
        xs, ys = sorted(float(v) for v in brush["x"]), sorted(float(v) for v in brush["y"])
        x0, x1 = math.floor(xs[0]), math.ceil(xs[-1])
        y0, y1 = math.floor(ys[0]), math.ceil(ys[-1])
    except (KeyError, IndexError, TypeError, ValueError):
        return None
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(width, x1), min(height, y1)
    if x1 - x0 < MIN_DRAWN_SIDE or y1 - y0 < MIN_DRAWN_SIDE:
        return None
    return (x0, y0, x1, y1)


def clear_selection(session: Session) -> None:
    """Forget the drawn box by giving the chart a new key."""
    _require_upload(session).canvas_n += 1


def remove_region(session: Session, index: int) -> None:
    """Remove a mask by position. The entry becomes unreviewed: approval is withdrawn."""
    upload = _require_upload(session)
    upload.entry = redaction.correct(upload.entry, remove=[index])
    clear_failures(session, "upload", "extract")


def approve(session: Session) -> None:
    """Approve the previewed region set for this session only (``approve_session``).

    Zero regions still need this explicit step. The approval is bound to the exact region set.
    """
    upload = _require_upload(session)
    shown = current_preview(upload, grid=False)
    upload.entry = redaction.approve_session(upload.entry, shown)
    clear_failures(session, "upload", "extract")


def can_extract(session: Session) -> bool:
    return session.upload is not None and session.upload.approved


# ------------------------------------------------------------------ extraction


def _default_extractor_factory(settings: Settings) -> Extractor:
    from extractor import build_extractor  # lazy: nothing is built until a user action calls this

    return build_extractor(settings)


def _default_client_factory(settings: Settings) -> GeminiClient:
    from gemini_client import GeminiClient
    from interaction_log import InteractionLog

    return GeminiClient(settings, InteractionLog(secrets=[settings.gemini_api_key]))


class _StepExtractor:
    """Wraps an extractor to report when the request starts and ends; behaviour is unchanged.

    ``process_bill`` masks the image before it calls ``extract``, so the first call marks the end
    of masking and the return marks the start of validation.
    """

    def __init__(self, inner: Any, on_step: Callable[[str], None]) -> None:
        self._inner, self._on_step = inner, on_step

    def extract(self, *args: Any, **kwargs: Any) -> Any:
        self._on_step("Extracting")
        result = self._inner.extract(*args, **kwargs)
        self._on_step("Validating")
        return result

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def extract(
    session: Session,
    *,
    settings_loader: SettingsLoader | None = None,
    extractor_factory: ExtractorFactory | None = None,
    on_step: Callable[[str], None] | None = None,
) -> BillResult:
    """Run the pipeline on the approved upload. The only extraction entry point of the UI.

    Raises ``ApprovalRequired`` before anything is loaded when the preview is not approved. A
    configuration or key problem raises ``ConfigError`` before any request. The temporary file is
    removed whatever happens; on success the upload is dropped and the result is kept.
    ``on_step`` hears "Masking" (before the pipeline starts), "Extracting", "Validating" and
    "Answering" (when the pipeline returns), then "Done"; it never sees an image or a value.
    """
    clear_failures(session, "extract")
    if not can_extract(session):
        raise ApprovalRequired("the previewed regions have not been approved")
    upload = _require_upload(session)
    settings = (settings_loader or load_settings)()
    session.model_name = settings.model_name
    extractor = (extractor_factory or _default_extractor_factory)(settings)
    if on_step is not None:
        extractor = cast("Extractor", _StepExtractor(extractor, on_step))
        on_step("Masking")
    config = RedactionConfig.model_validate({upload.bill_id: upload.entry})
    with tempfile.TemporaryDirectory(prefix="pearlsense-") as folder:
        path = Path(folder) / f"upload{upload.suffix}"
        path.write_bytes(upload.data)
        result = process_bill(
            path, upload.bill_id, extractor=extractor, config=config,
            run_id=str(uuid.uuid4()), use_cache=True,
        )  # fmt: skip
    if on_step is not None:
        on_step("Answering")
        on_step("Done")
    session.result = result
    session.notice = "Bill decoded"
    session.history = []
    session.recent.append(_recent_label(session, result))
    session.upload = None
    session.blocked = None
    session.uploader_n += 1  # clear the file widget so no copy of the original lingers
    session.seen_file = None
    return result


def _recent_label(session: Session, result: BillResult) -> str:
    provider = result.level1.provider or "Unknown provider"
    month = result.level1.bill_month or "month not shown"
    return f"Bill {len(session.recent) + 1}: {provider}, {month}"


# ------------------------------------------------------------------ Ask about this bill


def question_texts() -> dict[str, str]:
    """Q1 to Q12 question text from the organizer template (SPEC §12)."""
    from training_answers import question_texts as texts

    return texts()


def looks_like_estimate(answer: str) -> bool:
    """Backend answers mark an estimate by starting a line with "Estimate:"."""
    return any(line.startswith("Estimate:") for line in answer.splitlines())


def standard_answer(session: Session, question_id: str, question: str) -> QAItem:
    result = session.result
    if result is None or question_id not in result.answers:
        raise UiInputError("there is no bill loaded")
    answer = result.answers[question_id]
    return QAItem(question, answer, "calculated", looks_like_estimate(answer))


def ask_standard(session: Session, question_id: str, question: str) -> QAItem:
    """Add a standard question and its calculated answer to the conversation (no model call)."""
    item = standard_answer(session, question_id, question)
    session.history.append(item)
    return item


def validate_question(text: str) -> str:
    """The trimmed question, or ``UiInputError``: empty or over the backend's limit."""
    question = text.strip()
    if not question:
        raise UiInputError("type a question first")
    if len(question) > MAX_QUESTION_CHARS:
        raise UiInputError(f"the question is longer than {MAX_QUESTION_CHARS} characters")
    return question


def ask(
    session: Session,
    text: str,
    *,
    settings_loader: SettingsLoader | None = None,
    client_factory: ClientFactory | None = None,
) -> FreeformAnswer:
    """Answer a free-form question with ``answers.answer_freeform`` from validated bill data.

    The input is checked first; settings are loaded only then, and a missing configuration
    raises ``ConfigError`` before any request. No image is involved at any point.
    """
    clear_failures(session, "ask")
    question = validate_question(text)
    result = session.result
    if result is None or result.extracted is None or result.normalized is None:
        raise UiInputError("there is no bill loaded")
    settings = (settings_loader or load_settings)()
    session.model_name = settings.model_name
    client = (client_factory or _default_client_factory)(settings)
    answer = answer_freeform(
        question, result.extracted, result.normalized, result.answers, result.checks, client,
        bill_request_id=result.bill_request_id,
    )  # fmt: skip
    session.history.append(QAItem(question, plain_text(answer.text), "model"))
    return answer


# ------------------------------------------------------------------ display data


def level1_json(result: BillResult) -> str:
    """The Level 1 object exactly as the exporter writes it."""
    return dumps_json(result.level1.to_dict())


def check_counts(result: BillResult) -> tuple[int, int]:
    """``(passed, flagged)`` over the checks that ran (``n/a`` is neither)."""
    passed = sum(c.status == "pass" for c in result.checks)
    flagged = sum(c.status == "flag" for c in result.checks)
    return passed, flagged


# ------------------------------------------------------------------ batch


def display_path(path: Path | str) -> str:
    """A path as shown on a page: relative to the repository when it lies inside it."""
    p = Path(path)
    try:
        return p.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return scrub_paths(str(p))


def resolve_path(text: str) -> Path:
    """A folder typed on a page: a relative path is taken from the repository root."""
    p = Path(text.strip()).expanduser()
    return p if p.is_absolute() else REPO_ROOT / p


def default_bills_dir() -> str:
    """``Challenge - 001/test/bills`` (relative to the repository) only when it exists."""
    return display_path(DEFAULT_BATCH_BILLS) if DEFAULT_BATCH_BILLS.is_dir() else ""


def default_templates_dir() -> str:
    return display_path(TEMPLATES_DIR)


def folder_status(bills: str) -> tuple[int, int] | None:
    """``(bills found, bills reviewed)`` for a folder, or ``None`` when it cannot be read.

    "Reviewed" means the image's name has an approved entry in the committed redaction registry.
    Only file names are read, never an image.
    """
    if not bills.strip():
        return None
    folder = resolve_path(bills)
    if not folder.is_dir():
        return None
    try:
        entries = load_config().entries
    except PearlSenseError:
        return None
    stems = sorted(p.stem for p in folder.iterdir() if p.suffix.lower() in imaging.IMAGE_SUFFIXES)
    return len(stems), sum(1 for stem in stems if stem in entries and entries[stem].reviewed)


def validate_batch_inputs(
    bills: str, templates: str, required: tuple[int, int] | None = None
) -> tuple[Path, exporter.Templates]:
    """Check both folders and the templates before any processing; ``TemplateError`` otherwise."""
    required = required or REQUIRED_BATCH_ROWS
    if not bills.strip():
        raise TemplateError("choose the folder that holds the bill images")
    bills_dir = resolve_path(bills)
    templates_dir = resolve_path(templates) if templates.strip() else TEMPLATES_DIR
    if not bills_dir.is_dir():
        raise TemplateError("the bills folder does not exist")
    if not templates_dir.is_dir():
        raise TemplateError("the templates folder does not exist")
    loaded = exporter.read_templates(templates_dir)
    loaded.check_shape(*required)
    images = {p.stem for p in bills_dir.iterdir() if p.suffix.lower() in imaging.IMAGE_SUFFIXES}
    missing = [b for b in loaded.bill_ids if b not in images]
    if missing:
        raise TemplateError(
            f"{len(missing)} bill image(s) named by the templates are not in the folder"
        )
    return bills_dir, loaded


def _read_body_rows(path: Path) -> int:
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            return max(sum(1 for _ in csv.reader(handle)) - 1, 0)
    except OSError:
        return 0


def run_batch(
    session: Session,
    bills: str,
    templates: str,
    *,
    settings_loader: SettingsLoader | None = None,
    extractor_factory: ExtractorFactory | None = None,
    config_loader: Callable[[], RedactionConfig] | None = None,
    required: tuple[int, int] | None = None,
    use_cache: bool = True,
    progress: Callable[[int, int, BillResult], None] | None = None,
    plan: Callable[[list[str]], None] | None = None,
    error_log: Path | None = None,
) -> BatchOutcome:
    """Process the template's bills and verify both CSVs, all inside a temporary directory.

    The repository's ``output/`` folder is never named, written or retired: the CSVs are read
    back as bytes for download and the temporary directory is removed. Uses the same
    ``process_folder``, ``publish_outputs`` and ``exit_code`` as the command line. ``plan`` is
    called once with the bill IDs after the inputs are validated and before the first bill starts,
    so a page can show the queue; ``progress`` is called after each bill.
    """
    clear_failures(session, "batch")
    required = required or REQUIRED_BATCH_ROWS
    bills_dir, loaded = validate_batch_inputs(bills, templates, required)
    settings = (settings_loader or load_settings)()
    session.model_name = settings.model_name
    extractor = (extractor_factory or _default_extractor_factory)(settings)
    config = (config_loader or load_config)()
    run_id = str(uuid.uuid4())
    if plan is not None:
        plan(list(loaded.bill_ids))
    extra: dict[str, Any] = {} if error_log is None else {"error_log": error_log}
    results = process_folder(
        bills_dir, extractor=extractor, config=config, bill_ids=loaded.bill_ids, run_id=run_id,
        use_cache=use_cache, progress=progress, **extra,
    )  # fmt: skip
    by_id = {r.bill_id: r for r in results}
    with tempfile.TemporaryDirectory(prefix="pearlsense-batch-") as folder:
        out = Path(folder)
        problems = exporter.publish_outputs(
            loaded, by_id, out, level1_rows=required[0], level2_rows=required[1]
        )
        level1_path, level2_path = out / exporter.LEVEL1_FILE, out / exporter.LEVEL2_FILE
        level1 = level1_path.read_bytes() if level1_path.exists() else b""
        level2 = level2_path.read_bytes() if level2_path.exists() else b""
        counts = (_read_body_rows(level1_path), _read_body_rows(level2_path))
        location = str(out)
    code = exit_code(results, problems, loaded.bill_ids)
    outcome = BatchOutcome(
        run_id=run_id,
        rows=[batch_row(r) for r in results],
        problems=list(problems),
        exit_code=code,
        level1=level1,
        level2=level2,
        level1_rows=counts[0],
        level2_rows=counts[1],
        required=required,
        review=[r.bill_id for r in results if r.status == "provider_mismatch"],
        location=location,
        finished_at=time.time(),
    )
    session.batch = outcome
    return outcome


_FLAG_SENTENCES = {
    "sum of charges": "Charges sum to {l}; printed total {r}",
    "sum of taxes": "Taxes sum to {l}; printed total {r}",
    "register units": "Meter readings give {l} units; printed units {r}",
    "payable after vs highest tier": "Amount after the due date is {l}; highest tier amount {r}",
    "bill + dues vs payable within": "Bill plus dues is {l}; printed payable {r}",
    "bill + dues vs grand total": "Bill plus dues is {l}; printed grand total {r}",
    "total - subsidies vs net": "Total less subsidies is {l}; printed net {r}",
    "net + taxes vs current bill": "Net plus taxes is {l}; printed bill {r}",
    "bill + FPA vs within": "Bill plus fuel adjustment is {l}; printed payable {r}",
    "last bar vs units": "Last history bar is {l} units; printed units {r}",
}
_FLAG_PART = re.compile(r"^(?P<what>.+): (?P<l>\S+) != (?P<r>\S+)$")


def flag_sentence(detail: str) -> str:
    """A flagged check's compared values as plain sentences; other shapes are shown as they are."""
    out = []
    for part in detail.split("; "):
        found = _FLAG_PART.match(part)
        if found is None:
            out.append(part[:1].upper() + part[1:])
            continue
        what, left, right = found["what"], found["l"], found["r"]
        template = _FLAG_SENTENCES.get(what, "Calculated {l}; printed {r}")
        sentence = template.format(l=left, r=right)
        out.append(
            sentence
            if what in _FLAG_SENTENCES
            else f"{what[:1].upper()}{what[1:]}: {sentence.lower()}"
        )
    return ". ".join(out) + "."


CHECK_NAMES = {
    "C1": "Late-payment tier surcharges",
    "C2": "Amount after the due date",
    "C3": "Units from the meter readings",
    "C4": "Charges add up to the total",
    "C5": "Taxes add up to the total",
    "C6": "Dates are in order",
    "C7": "12-month history",
    "C8": "Fuel-adjustment reference units",
    "N1": "Total less subsidies equals net",
    "N2": "Net plus taxes equals the bill",
    "N3": "Bill plus dues equals grand total",
    "L1": "Bill plus fuel adjustment equals payable",
    "L2": "Fuel adjustment and its taxes add up",
    "K1": "Fuel units times rate equals amount",
    "K2": "Charges plus taxes equal the bill",
    "K3": "Bill plus dues equals payable",
    "K4": "Late surcharge matches its percentage",
    "K5": "Bar chart matches the bill",
}


def batch_row(result: BillResult) -> BatchRow:
    flags = sum(c.status == "flag" for c in result.checks)
    return BatchRow(
        bill_id=result.bill_id,
        provider=result.level1.provider or "Not read",
        status=result.status,
        provider_status=result.provider_status or "n/a",
        flags=flags,
        cache_hit=result.cache_hit,
        error=result.error,
        error_kind=result.error_kind,
        flag_checks=tuple(
            (c.id, CHECK_NAMES.get(c.id, c.id)) for c in result.checks if c.status == "flag"
        ),
    )


def csv_rows_exact(outcome: BatchOutcome) -> bool:
    """True when both files have the required row counts (shown with the verification card)."""
    return (outcome.level1_rows, outcome.level2_rows) == outcome.required


def problems_text(problems: Sequence[str]) -> str:
    return "; ".join(problems)


@dataclass(frozen=True)
class ChargeShare:
    label: str
    type: str
    amount: Decimal
    fraction: float  # 0 to 1 of the listed positive charges, for a bar only


def charge_shares(lines: Sequence[Any]) -> list[ChargeShare]:
    """Each listed charge's size relative to all listed positive charges (display only).

    No printed or validated figure changes: ``fraction`` only sets the length of a bar. Zero and
    negative lines (a subsidy, a credit) get an empty bar and still show their amount.
    """
    positive = sum((c.amount for c in lines if c.amount > 0), Decimal(0))
    return [
        ChargeShare(
            c.label, str(c.type).replace("_", " "), c.amount,
            float(c.amount / positive) if positive > 0 and c.amount > 0 else 0.0,
        )
        for c in lines
    ]  # fmt: skip
