"""The error catalogue: one place that turns a failure into a title, a sentence and what to do.

Every message a person sees for a failed model call comes from here, so the Dashboard, Ask and
Batch say the same thing. The raw exception type and message only ever go into ``details`` (shown
collapsed as "Technical details"); they are already sanitized (no key, no image data) and have
this computer's paths scrubbed.

No Streamlit import. The clock and the time zone are arguments so the reset time can be tested
across a daylight-saving change.
"""

from __future__ import annotations

import math
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from config import REPO_ROOT, ExtractionError, ModelError

QUOTA_ZONE = ZoneInfo(
    "America/Los_Angeles"
)  # Gemini's free-tier daily quota resets at midnight here
DEFAULT_WAIT_SECONDS = 60  # when the provider gave no delay for a per-minute limit

Kind = Literal["daily_quota", "rate_limit", "auth", "network", "server", "empty", "schema", "other"]
KINDS: tuple[Kind, ...] = (
    "daily_quota",
    "rate_limit",
    "auth",
    "network",
    "server",
    "empty",
    "schema",
    "other",
)
Action = Literal["none", "retry", "wait_retry"]


@dataclass(frozen=True)
class ErrorCard:
    """What the page shows for one failure."""

    kind: Kind
    title: str
    sentence: str
    details: str  # for the local log only; never shown on the page
    action: Action = "none"  # "wait_retry": a retry button that unlocks after ``wait_seconds``
    wait_seconds: int = 0
    reset_local: str = ""  # daily quota: "1:00 PM today"
    reset_relative: str = ""  # daily quota: "in 5 h 20 min"
    reset_at: float = 0.0  # daily quota: when the quota resets (epoch seconds)


def scrub(text: str) -> str:
    """``text`` without this computer's folders (the repository shows as ``.``)."""
    import re

    out = text.replace(str(REPO_ROOT), ".").replace(str(Path.home()), "~")
    out = out.replace(tempfile.gettempdir(), "<temp>")
    return re.sub(r"(?:/Users|/home)/[^/\s\"'`)\]>]+", "~", out)


_COULDNT_READ = "Couldn't read this bill"
TITLES: dict[Kind, str] = {
    "daily_quota": "Today's free Gemini limit is used up",
    "rate_limit": "Too many requests",
    "auth": "Gemini isn't set up correctly",
    "network": "Can't reach Gemini",
    "server": _COULDNT_READ,
    "empty": _COULDNT_READ,
    "schema": _COULDNT_READ,
    "other": _COULDNT_READ,
}
LOCKING: tuple[Kind, ...] = ("daily_quota", "auth")  # the primary action stays off for these


def kind_of(name: str) -> Kind:
    """``name`` as a catalogue kind (``other`` when it is not one)."""
    return next((k for k in KINDS if k == name), "other")


def classify(exc: BaseException) -> Kind:
    """The catalogue kind of a failure; anything unexpected is ``other``."""
    if isinstance(exc, ExtractionError):
        return "schema"
    if isinstance(exc, ModelError):
        return exc.kind if exc.kind in KINDS else "other"
    return "other"


def next_quota_reset(now: datetime) -> datetime:
    """The next midnight in Los Angeles after ``now`` (an aware datetime), as an aware datetime.

    Built from the calendar date and a wall-clock time, so a 23-hour or 25-hour day is handled.
    """
    la = now.astimezone(QUOTA_ZONE)
    midnight = datetime.combine(la.date() + timedelta(days=1), time(0, 0), tzinfo=QUOTA_ZONE)
    return midnight


def _clock(moment: datetime) -> str:
    hour = moment.hour % 12 or 12
    return f"{hour}:{moment.minute:02d} {'AM' if moment.hour < 12 else 'PM'}"


def format_reset(now: datetime, local_zone: ZoneInfo | None = None) -> tuple[str, str]:
    """``(reset_local, reset_relative)``: "1:00 PM today" and "in 5 h 20 min".

    ``local_zone`` is the person's zone; by default ``now``'s own zone is used.
    """
    zone = local_zone or now.tzinfo
    assert zone is not None, "now must be timezone-aware"
    reset = next_quota_reset(now).astimezone(zone)
    here = now.astimezone(zone)
    # subtract in UTC: two datetimes sharing one zone are subtracted as wall-clock times
    days = (reset.date() - here.date()).days
    day = "today" if days == 0 else "tomorrow" if days == 1 else reset.strftime("%A")
    seconds = max(0, math.ceil((reset.astimezone(UTC) - here.astimezone(UTC)).total_seconds()))
    minutes = max(1, math.ceil(seconds / 60))
    hours, rest = divmod(minutes, 60)
    relative = f"in {hours} h {rest} min" if hours else f"in {rest} min"
    return f"{_clock(reset)} {day}", relative


def wait_seconds(exc: BaseException) -> int:
    """Whole seconds to wait before a per-minute retry (the provider's delay, else a minute)."""
    delay = exc.retry_after if isinstance(exc, ModelError) else None
    return max(1, math.ceil(delay)) if delay is not None else DEFAULT_WAIT_SECONDS


def technical_details(exc: BaseException) -> str:
    """The exception type and its (sanitized) message, plus any caveat about the classification."""
    text = f"{type(exc).__name__}: {scrub(str(exc))}".strip()
    note = exc.note if isinstance(exc, ModelError) else ""
    return f"{text} ({note})" if note else text


def card(
    exc: BaseException, now: datetime | None = None, local_zone: ZoneInfo | None = None
) -> ErrorCard:
    """The catalogue entry for ``exc``: a title and one sentence. ``now`` and ``local_zone`` are
    for tests."""
    kind = classify(exc)
    details = technical_details(exc)
    title = TITLES[kind]
    if kind == "daily_quota":
        when = now or datetime.now().astimezone()
        local, relative = format_reset(when, local_zone)
        return ErrorCard(
            kind,
            title,
            f"Try again after {local}. Your bill is saved.",
            details,
            reset_local=local,
            reset_relative=relative,
            reset_at=next_quota_reset(when).timestamp(),
        )
    if kind == "rate_limit":
        wait = wait_seconds(exc)
        return ErrorCard(kind, title, f"Try again in {wait}s.", details, "wait_retry", wait)
    if kind == "auth":
        return ErrorCard(kind, title, "Check the API key, then restart the app.", details)
    if kind == "network":
        return ErrorCard(kind, title, "Check your connection and try again.", details, "retry")
    return ErrorCard(kind, title, "Please try again.", details, "retry")


def batch_summary(
    kind: Kind,
    stopped_at: int,
    total: int,
    reset_local: str = "",
    wait: int = DEFAULT_WAIT_SECONDS,
) -> str:
    """The one sentence for a batch that stopped early, for example "Stopped at 4 of 10. …"."""
    head = f"Stopped at {stopped_at} of {total}. "
    if kind == "daily_quota":
        return f"{head}Try again after {reset_local}. Finished rows are saved."
    if kind == "rate_limit":
        return f"{head}Try again in {wait}s. Finished rows are saved."
    if kind == "auth":
        return f"{head}Check the API key, then restart the app."
    if kind == "network":
        return f"{head}Check your connection and try again. Finished rows are saved."
    return f"{head}Please try again. Finished rows are saved."
