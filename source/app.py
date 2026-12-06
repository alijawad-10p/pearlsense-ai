"""PearlSense AI: Streamlit app (SPEC §15). Composes ``theme``, ``components`` and Streamlit
primitives over ``ui_flow``; it holds no styling and no backend logic.

Nothing here makes a model call on load or navigation: extraction, free-form questions and the
batch run each start only from a button the user presses, and each loads settings lazily.
"""

from __future__ import annotations

import math
import time
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import streamlit as st

import calculations as calc
import check_text
import components as ui
import errors
import redaction
import theme
import ui_flow
from answers import MAX_QUESTION_CHARS
from config import SOURCE_DIR, ConfigError, PearlSenseError, load_settings
from pipeline import BillResult
from schemas import MonthUsage

PAGE_TITLE = "PearlSense AI"
LOGO = SOURCE_DIR / "assets" / "logo.svg"  # bolt tile and wordmark (sidebar header)
LOGO_ICON = SOURCE_DIR / "assets" / "logo-icon.svg"  # the bolt tile alone (collapsed sidebar)
_PAGES: dict[str, Any] = {}
# One short chip label per standard question (SPEC §12 numbering); the full text is the tooltip
# and what the conversation shows.
CHIP_LABELS = {
    "Q1": "Net metering?", "Q2": "Highest month", "Q3": "Fuel adjustment", "Q4": "Late charges",
    "Q5": "Vs last year", "Q6": "Average units", "Q7": "Summer vs winter", "Q8": "Paid every bill?",
    "Q9": "Last 3 months", "Q10": "Next month", "Q11": "Monthly set-aside", "Q12": "Same units?",
}  # fmt: skip
SAMPLES_PER_ROW = 3
TAB_LABELS = (
    ":material/dashboard: Overview",
    ":material/forum: Questions",
    ":material/data_object: Level 1 JSON",
    ":material/fact_check: Checks",
    ":material/history: History",
)
HOW_IT_WORKS = (
    ("Upload and mask", "Personal details are found and hidden on this computer."),
    ("Review and approve", "You check the masked preview before anything is sent."),
    ("Read and check", "Charges, history and answers, checked against the bill."),
)
_BATCH_STATE = {"ok": "ok", "provider_mismatch": "review", "failed": "failed"}

_PAYMENT_TEXT = {
    "paid": "Paid",
    "partial": "Partial payment",
    "no_payment": "No payment recorded",
    "not_shown": "Payment not shown on the bill",
    "unknown": "Unknown",
    "no_usable_row": "Unknown",
    "nothing_due": "Nothing due",
}
_WINDOW_TEXT = {"until": "Until the due date", "between": "Between the dates", "after": "After"}
_REGISTER_TEXT = {
    "none": "No meter register printed",
    "single": "One meter register",
    "time_of_use": "Time-of-use registers",
    "net_metering": "Net-metering registers",
    "multiple": "Several meter registers",
}


# ------------------------------------------------------------------ small helpers


def session() -> ui_flow.Session:
    return ui_flow.get_session(st.session_state)


_ANNOUNCED: list[str] = []


def _announce_model(name: str) -> None:
    """Print the active model once per process and per change, so it is never silent."""
    if not _ANNOUNCED or _ANNOUNCED[-1] != name:
        _ANNOUNCED.append(name)
        print(f"PearlSense AI: model {name}", flush=True)


def status_pill() -> tuple[str, ui.BadgeKind]:
    """One pill: model provider, tier and masking (SPEC §15.3). Fails closed."""
    model = ui_flow.model_label()
    name = f"Gemini {model}" if model else "Gemini"
    try:
        reviewed, pending = redaction.load_config().counts()
    except Exception:  # the registry must load; otherwise say so
        return f"{name} · free tier · masking unavailable", "danger"
    if pending == 0 and reviewed:
        return f"{name} · free tier · masking on", "success"
    return f"{name} · free tier · masking: {pending or 'none'} pending review", "warning"


def _num(value: Decimal | None) -> str:
    if value is None:
        return "Not shown on the bill"
    tail = " credit" if value.is_signed() and value else ""  # never a leading minus on the page
    shown = abs(value)
    return (f"{shown:,.0f}" if shown == shown.to_integral_value() else f"{shown:,.2f}") + tail


def _date(value: date | None) -> str:
    return ui.format_date(value)


def _show_failure(ses: ui_flow.Session, *scopes: ui_flow.Scope) -> None:
    """Show the failure of the given kinds of action only (never another page's)."""
    scope = next((name for name in scopes if name in ses.failures), None)
    failure = ui_flow.failure_for(ses, *scopes)
    if failure is None or scope is None:
        return
    if failure.kind == "warning":
        ui.render(ui.banner("warning", failure.title, failure.what))
        return
    ui.render(ui.error_state(failure.title, failure.what, blocked=failure.kind == "blocked"))
    if failure.action == "retry":
        _retry_button(ses, scope)
    elif failure.action == "wait_retry":
        left = failure.wait_seconds - (time.time() - failure.failed_at)
        if left > 0:
            _countdown(scope, failure.wait_seconds, failure.failed_at)
        else:
            _retry_button(ses, scope)


def _retry_button(ses: ui_flow.Session, scope: str) -> None:
    if st.button("Try again", key=f"retry_{scope}", icon=":material/refresh:"):
        ses.retry = scope
        st.rerun()


@st.fragment(run_every="1s")
def _countdown(scope: str, wait: int, failed_at: float) -> None:
    """A disabled retry button that counts down; the page reruns when it can be used."""
    left = math.ceil(wait - (time.time() - failed_at))
    if not left > 0:
        st.rerun()
    st.button(f"Try again in {left}s", key=f"retry_wait_{scope}", disabled=True)


def _link(key: str, label: str, icon: str | None = None) -> None:
    page = _PAGES.get(key)
    if page is not None:
        st.page_link(page, label=label, icon=icon)


def _open_sample(ses: ui_flow.Session, sample: ui_flow.Sample) -> None:
    """Open a sample in the normal review, then show Decode a bill where the review lives."""
    try:
        ui_flow.start_sample(ses, sample)
    except PearlSenseError as exc:
        ui_flow.fail(ses, "upload", exc)
    page = _PAGES.get("decode")
    if page is not None:
        st.switch_page(page)
    st.rerun()


def _goto(key: str) -> None:
    page = _PAGES.get(key)
    if page is not None:
        st.switch_page(page)
    st.rerun()


def _empty_card(
    key: str,
    title: str,
    body: str,
    icon: str,
    tint: ui.Tint = "blue",
    *,
    upload: bool = True,
    sample: bool = True,
) -> None:
    """The shared empty state: one bordered card, a centred column, then a row of real buttons."""
    with st.container(key=f"pane-empty-{key}"):
        ui.render(ui.empty_state(title, body, icon, tint, card=False))
        samples = ui_flow.sample_bills() if sample else []
        if not (upload or samples):
            return
        with st.container(
            horizontal=True, horizontal_alignment="center", key=f"empty-actions-{key}"
        ):
            if upload and st.button(
                "Decode a bill", key=f"empty_upload_{key}", type="primary", icon=":material/upload:"
            ):
                _goto("decode")
            if samples and st.button("Try a sample bill", key=f"empty_sample_{key}"):
                _open_sample(session(), samples[0])


def _no_bill() -> None:
    _empty_card("results", "No bill loaded", "Decode a bill or try a sample.", "receipt_long")


def _reason_label(reason: str) -> str:
    if reason == "other":
        return "Personal detail"  # the default reason for a box the person draws
    return reason.replace("_", " ").capitalize()


# ------------------------------------------------------------------ Decode a bill


def _toast(ses: ui_flow.Session) -> None:
    """The one-time "Bill decoded" toast, shown on whichever page runs next (Results)."""
    if ses.notice:
        st.toast(ses.notice, icon=":material/check_circle:")
        ses.notice = None


def decode() -> None:
    ses = session()
    _toast(ses)
    if ses.upload is not None:
        _head("Review the masked preview", "Check it, then approve.")
        holder = st.empty()
        ui.render_into(
            holder, ui.stepper(ui_flow.stepper_states(ses), ui_flow.stepper_details(ses))
        )
        _show_failure(ses, "upload")
        _review(ses, holder)
        return
    if ses.blocked is not None:
        _head("Image blocked", "This image cannot be used.")
        ui.render(ui.stepper(ui_flow.stepper_states(ses), ui_flow.stepper_details(ses)))
        _show_failure(ses, "upload", "extract")
        ui.render(ui.section("Try another image"))
        _uploader(ses)
        return
    _head("Decode a bill")
    _show_failure(ses, "upload", "extract")
    ui.render(
        ui.hero(
            "Utility bill decoder",
            "Read any electricity bill in",
            "Upload a bill, review the masked preview, get every figure explained.",
            chips=[("KE", "blue"), ("LESCO", "teal"), ("IESCO", "amber")],
            accent="seconds",
            actions=True,
        )
    )
    ui.render(ui.anchor("ps-upload"))
    drop, privacy_col = st.columns([2, 1], gap="medium")
    with drop, st.container(key="pane-drop"):
        _uploader(ses)
    with privacy_col, st.container(key="pane-privacy"):
        ui.render(ui.privacy_card())
        _link("privacy", "How masking works", ":material/arrow_forward:")
    _samples(ses)
    ui.render(ui.section("What you'll get"))
    ui.render(ui.preview_cards())
    if ses.recent:
        ui.render(ui.section("Recent in this session", "Kept until you close this tab."))
        ui.render(ui.data_table(["Bill"], [[label] for label in ses.recent]))


def _uploader(ses: ui_flow.Session) -> None:
    uploaded = st.file_uploader(
        "Bill image (PNG or JPEG)",
        type=["png", "jpg", "jpeg"],
        key=f"uploader-{ses.uploader_n}",
        label_visibility="collapsed",
        help="Checked on this computer first; nothing is sent until you approve.",
    )
    if uploaded is not None and uploaded.file_id != ses.seen_file:
        ses.seen_file = uploaded.file_id
        try:
            ui_flow.start_upload(ses, uploaded.getvalue(), uploaded.name)
        except PearlSenseError as exc:
            ui_flow.fail(ses, "upload", exc)
        st.rerun()


def _samples(ses: ui_flow.Session) -> None:
    """One sample card per provider for the local training bills: each opens the masked review."""
    first: dict[str, ui_flow.Sample] = {}
    for sample in ui_flow.sample_bills():
        first.setdefault(sample.provider, sample)
    if not first:
        return
    ui.render(ui.anchor("ps-samples"))
    ui.render(ui.section("Sample bills"))
    ordered = [first[name] for name in ("KE", "LESCO", "IESCO") if name in first]
    for column, sample in zip(st.columns(SAMPLES_PER_ROW), ordered, strict=False):
        with column, st.container(key=f"pane-sample-{sample.provider}"):
            ui.render(ui.sample_card(sample.provider, f"Sample {sample.provider} bill"))
            if st.button(
                "Preview masked bill",
                key=f"sample-{sample.provider}-{sample.number}",
                width="stretch",
            ):
                _open_sample(ses, sample)


def _review(ses: ui_flow.Session, holder: Any) -> None:
    upload = ses.upload
    assert upload is not None
    shown = ui_flow.current_preview(upload)
    count = shown.mask_count
    _review_callout(upload.approved, count)
    box: tuple[int, int, int, int] | None = None
    with st.container(key="review-grid"):
        left, right = st.columns([3, 2], gap="medium", vertical_alignment="top")
        with left, st.container(key="pane-preview"):
            ui.render(ui.section("Masked preview", "Drag over anything personal to hide it."))
            box = _canvas(ses, shown)
            st.caption(ui.MASKED_IMAGE_ALT)
            if box is not None:
                _draw_controls(ses, box)
        with right, st.container(key="pane-regions"):
            _region_controls(ses, count)
    run_slot = st.container(key="run-slot")  # progress or the one error, full width above the bar
    extract = _action_bar(ses, holder, box)
    retrying = ses.retry == "extract" and upload.approved
    ses.retry = None if retrying or ses.retry == "extract" else ses.retry
    if extract or retrying:
        with run_slot:
            _run_extraction(ses, holder)
    else:
        with run_slot:
            _show_failure(ses, "extract")


def _review_callout(approved: bool, count: int) -> None:
    if approved:
        ui.render(ui.banner("success", "Preview approved", "You can now extract the bill."))
    elif count:
        ui.render(ui.banner("info", "Check the masked preview.", ui.REVIEW_HINT))
    else:
        ui.render(ui.banner("warning", "Nothing was masked automatically.", ui.REVIEW_HINT_NONE))


def _canvas(ses: ui_flow.Session, shown: Any) -> tuple[int, int, int, int] | None:
    """The drawing canvas. Returns the dragged box in image pixels, or None."""
    upload = ses.upload
    assert upload is not None
    entry = upload.entry
    theme.canvas_aspect(entry.width, entry.height)
    chart = ui.mask_canvas(shown.image, (entry.width, entry.height), [r.box for r in entry.regions])
    with st.container(key="ps-canvas"):
        event = st.altair_chart(
            chart,
            width="stretch",
            height="stretch",
            on_select="rerun",
            key=f"canvas-{upload.canvas_n}",
        )
    selection = event.selection if event is not None else None
    return ui_flow.box_from_selection(selection, entry.width, entry.height)


def _draw_controls(ses: ui_flow.Session, box: tuple[int, int, int, int]) -> None:
    """What happens to the dragged box: choose a reason, then mask it or clear it."""
    x0, y0, x1, y1 = box
    with st.container(key="draw-controls"):
        ui.render(ui.callout_line("Selected area: " + ui.size_label(x1 - x0, y1 - y0)))
        reason = st.selectbox(
            "Reason",
            ui_flow.DRAW_REASONS,
            format_func=_reason_label,
            key="draw_reason",
        )
        with st.container(horizontal=True, key="draw-actions"):
            mask = st.button("Mask this area", key="mask_area", type="primary")
            clear = st.button("Clear selection", key="clear_area")
    if mask:
        try:
            ui_flow.add_region(ses, box, str(reason))
        except PearlSenseError as exc:
            ui_flow.fail(ses, "upload", exc)
        ui_flow.clear_selection(ses)
        st.rerun()
    if clear:
        ui_flow.clear_selection(ses)
        st.rerun()


def _region_controls(ses: ui_flow.Session, count: int) -> None:
    upload = ses.upload
    assert upload is not None
    regions = upload.entry.regions
    ui.render(ui.section(f"Masked areas ({count})"))
    for number, region in enumerate(regions, start=1):
        x0, y0, x1, y1 = region.box
        with st.container(horizontal=True, vertical_alignment="center", key=f"region-row-{number}"):
            ui.render(
                ui.region_row(number, _reason_label(region.reason), ui.size_label(x1 - x0, y1 - y0))
            )
            if st.button("Remove", key=f"remove_region_{number}", icon=":material/close:"):
                try:
                    ui_flow.remove_region(ses, number - 1)
                except PearlSenseError as exc:
                    ui_flow.fail(ses, "upload", exc)
                ui_flow.clear_selection(ses)
                st.rerun()
    if not regions:
        ui.render(ui.hint("Nothing is masked yet."))
    with st.expander("Enter exact coordinates (advanced)"):
        st.caption(
            "Use this form if you cannot draw with a mouse: it works with the keyboard and "
            "screen readers."
        )
        upload.grid = st.checkbox("Show coordinate grid", value=upload.grid, key="grid")
        width, height = upload.entry.width, upload.entry.height
        x0 = st.number_input("Left (x0)", 0, width, 0, key="box_x0")
        y0 = st.number_input("Top (y0)", 0, height, 0, key="box_y0")
        x1 = st.number_input("Right (x1)", 0, width, 0, key="box_x1")
        y1 = st.number_input("Bottom (y1)", 0, height, 0, key="box_y1")
        reason = st.selectbox(
            "Reason", ui_flow.DRAW_REASONS, format_func=_reason_label, key="box_reason"
        )
        if st.button("Add region", key="add_region"):
            try:
                ui_flow.add_region(ses, (int(x0), int(y0), int(x1), int(y1)), str(reason))
            except PearlSenseError as exc:
                ui_flow.fail(ses, "upload", exc)
            ui_flow.clear_selection(ses)
            st.rerun()


def _action_bar(ses: ui_flow.Session, holder: Any, box: tuple[int, int, int, int] | None) -> bool:
    """One row: remove the image on the left, exactly one primary action on the right.

    Returns True when "Extract bill" was pressed.
    """
    upload = ses.upload
    assert upload is not None
    extract = False
    with st.container(horizontal=True, horizontal_alignment="distribute", key="actionbar"):
        if st.button(
            "Remove this image", key="reset_upload", type="tertiary", icon=":material/delete:"
        ):
            ui_flow.reset_upload(ses)
            st.rerun()
        with st.container(key="main-action"):
            if upload.approved:
                lock = ui_flow.locked(ui_flow.failure_for(ses, "extract"))
                extract = st.button(
                    "Extract bill", key="extract", type="primary", disabled=bool(lock)
                )
                if lock:
                    ui.render(ui.hint(lock))
            else:
                if box is not None:
                    ui.render(ui.hint(ui.SELECTION_PENDING))
                if st.button(
                    "Approve masked preview",
                    key="approve",
                    type="primary",
                    disabled=box is not None,
                ):
                    try:
                        ui_flow.approve(ses)
                    except PearlSenseError as exc:
                        ui_flow.fail(ses, "upload", exc)
                    st.rerun()
    return extract


def _run_extraction(ses: ui_flow.Session, holder: Any) -> None:
    """Run the extraction with live progress. On failure the progress is removed and the one
    error callout takes its place; the masked preview, the regions and the approval are kept."""
    done: dict[str, ui.StepState] = {"Decode": "done", "Redact": "done", "Review": "done"}
    details = ui_flow.stepper_details(ses)
    ui.render_into(holder, ui.stepper({**done, "Extract": "active"}, details))
    slot = st.empty()
    steps: dict[str, ui.StepState] = dict.fromkeys(ui_flow.PROCESS_STEPS, "pending")
    try:
        with slot.container():
            ui.render(
                ui.banner(
                    "info", "Reading your bill", "Keep this page open: leaving it stops the run."
                )
            )
            with st.status("Reading your bill…", expanded=True):
                board = st.empty()

                def on_step(name: str) -> None:
                    reached = ui_flow.PROCESS_STEPS.index(name) if name in steps else len(steps)
                    for index, step in enumerate(steps):
                        steps[step] = (
                            "done"
                            if reached > index
                            else ("active" if index == reached else "pending")
                        )
                    ui.render_into(board, ui.process_steps(steps))

                ui.render_into(board, ui.process_steps(steps))
                ui_flow.extract(ses, on_step=on_step)
    except PearlSenseError as exc:
        slot.empty()
        ui_flow.fail(ses, "extract", exc)
        if ui_flow.locked(ui_flow.failure_for(ses, "extract")):
            st.rerun()  # show the callout again with the Extract button off and why
        ui.render_into(holder, ui.stepper({**done, "Extract": "failed"}, details))
        _show_failure(ses, "extract")
        return
    _goto("results")  # a decoded bill is shown on Results


# ------------------------------------------------------------------ Results


def _banners(result: BillResult, flagged: int) -> None:
    """What needs a look, above the figures: flags, a provider mismatch, a note."""
    if flagged:
        ui.render(
            ui.banner(
                "warning",
                "Bill extracted with flags",
                f"{flagged} check(s) flagged a difference. See the Checks tab.",
            )
        )
    if result.provider_status == "provider_mismatch":
        ui.render(
            ui.banner(
                "warning",
                "Provider needs review",
                "The provider read from the image differs from the file name.",
            )
        )
    elif result.provider_status == "not_cross_checked":
        ui.render(
            ui.banner(
                "info",
                "Provider not cross-checked",
                "There is no file name to compare, so the read value is used.",
            )
        )
    if result.error:
        ui.render(ui.banner("warning", "Note", result.error))


def _payable_kpi(bill: Any) -> str:
    """The amount due by the due date; a credit that covers the bill reads "Nothing to pay"."""
    within = bill.payable_within_due_date
    if within is not None and within.is_signed() and within:
        return ui.kpi_card(
            "Payable",
            "Nothing to pay",
            f"Credit of {ui.format_pkr(abs(within))}",
            ("check_circle", "success"),
        )
    return ui.kpi_card("Payable", ui.format_pkr(within), "Within due date", ("payments", "blue"))


def _units_text(bill: Any) -> str:
    if bill.units_consumed is not None:
        return _num(bill.units_consumed)
    return "Net metering · see History" if bill.registers else "Not printed"


def _kpis(result: BillResult) -> None:
    bill = result.extracted
    assert bill is not None
    passed, flagged = ui_flow.check_counts(result)
    ui.render(
        ui.card_grid(
            [
                _payable_kpi(bill),
                ui.kpi_card(
                    "Units",
                    _units_text(bill),
                    f"Tariff {bill.tariff or 'not shown'}",
                    ("bolt", "teal"),
                ),
                ui.kpi_card(
                    "Due date",
                    _date(bill.due_date),
                    "Late charge applies after",
                    ("calendar_month", "amber"),
                ),
                ui.kpi_card(
                    "Checks", f"{passed} passed", f"{flagged} flagged", ("task_alt", "teal")
                ),
            ]
        )
    )


def _late_tiers(result: BillResult) -> None:
    bill = result.extracted
    assert bill is not None
    if not bill.late_tiers:
        return
    ui.render(ui.section("Late-payment tiers", "Due date, then each later window."))
    rows = [
        [
            _WINDOW_TEXT[t.window],
            _date(t.date_from),
            _date(t.date_to),
            ui.format_pkr(t.surcharge),
            ui.format_pkr(t.payable),
        ]
        for t in bill.late_tiers
    ]
    ui.render(
        ui.data_table(["Window", "From", "To", "Surcharge", "Payable"], rows, right_aligned=[3, 4])
    )


# ------------------------------------------------------------------ Results (bill and questions)


def _head(title: str, purpose: str = "") -> None:
    """The page header: title and one line, with the one status pill on the right."""
    ui.render(ui.page_title(title, purpose, status_pill()))


def results() -> None:
    ses = session()
    _toast(ses)
    result = ses.result
    if result is None or result.extracted is None or result.normalized is None:
        _head("Results", "Your decoded bill.")
        _no_bill()
        return
    bill = result.extracted
    ui.render(
        ui.page_title(
            f"{bill.provider or 'Unknown provider'} bill · {ui.format_month(bill.bill_month)}",
            "",
            status_pill(),
        )
    )
    _banners(result, ui_flow.check_counts(result)[1])
    _kpis(result)
    with st.container(key="ps-tabs"):  # CSS keeps this tab bar in view while the page scrolls
        tabs = st.tabs(list(TAB_LABELS))
        with tabs[0]:
            _overview_tab(result)
        with tabs[1]:
            _questions_tab(ses)
        with tabs[2]:
            _json_tab(result)
        with tabs[3]:
            _checks_tab(result)
        with tabs[4]:
            _history_tab(result)


def _overview_tab(result: BillResult) -> None:
    wide, narrow = st.columns([2, 1], gap="medium")
    with wide, st.container(key="pane-chart"):
        _units_chart(result)
    with narrow, st.container(key="pane-charges"):
        _charge_bars(result)
    _charges_tab(result)
    _late_tiers(result)


def _charge_bars(result: BillResult) -> None:
    bill = result.extracted
    assert bill is not None
    ui.render(ui.section("Charges", "Bar length shows each line's share."))
    for share in ui_flow.charge_shares(bill.charges):
        st.progress(
            min(max(share.fraction, 0.0), 1.0),
            text=f"{ui.plain_markdown(share.label)} · {ui.format_pkr(share.amount)}",
        )


def _charges_tab(result: BillResult) -> None:
    bill = result.extracted
    assert bill is not None
    charges = [[c.label, c.type.replace("_", " "), ui.format_pkr(c.amount)] for c in bill.charges]
    charges.append(["Total charges (printed)", "", ui.format_pkr(bill.total_charges)])
    ui.render(
        ui.data_table(
            ["Label", "Type", "Amount"],
            charges,
            caption="Charges",
            right_aligned=[2],
            emphasized_rows=[len(charges) - 1],
        )
    )
    taxes = [[t.label, t.type.replace("_", " "), ui.format_pkr(t.amount)] for t in bill.taxes]
    taxes.append(["Total taxes (printed)", "", ui.format_pkr(bill.total_taxes)])
    ui.render(
        ui.data_table(
            ["Label", "Type", "Amount"],
            taxes,
            caption="Taxes",
            right_aligned=[2],
            emphasized_rows=[len(taxes) - 1],
        )
    )


def _readings_tab(result: BillResult) -> None:
    bill, norm = result.extracted, result.normalized
    assert bill is not None
    assert norm is not None
    ui.render(
        ui.card_grid(
            [
                ui.kpi_card("Bill month", ui.format_month(bill.bill_month)),
                ui.kpi_card("Reading date", _date(bill.reading_date)),
                ui.kpi_card("Issue date", _date(bill.issue_date)),
                ui.kpi_card("Due date", _date(bill.due_date)),
            ]
        )
    )
    ui.render(ui.info_card("Meter registers", _REGISTER_TEXT[norm.register_kind]))
    if bill.registers:
        rows = [
            [
                r.label or "Unlabelled",
                _num(r.previous),
                _num(r.current),
                _num(r.units),
                _num(r.multiplier),
            ]
            for r in bill.registers
        ]
        ui.render(
            ui.data_table(
                ["Register", "Previous", "Current", "Units", "Multiplier"],
                rows,
                caption="Registers",
                right_aligned=[1, 2, 3, 4],
            )
        )


def _history_rows(result: BillResult) -> list[tuple[str, MonthUsage | None, bool]]:
    norm, bill = result.normalized, result.extracted
    assert norm is not None
    assert bill is not None
    rows: list[tuple[str, MonthUsage | None, bool]] = [
        (month, norm.months.get(month), False) for month in norm.window_12
    ]
    rows.append((norm.current_month, norm.months.get(norm.current_month), True))
    return rows


def _month_units(bill: Any, usage: MonthUsage | None, current: bool) -> Decimal | None:
    """Units for a history row: this bill's own units for the current month."""
    return bill.units_consumed if current else (usage.units if usage else None)


def _units_chart(result: BillResult) -> None:
    bill = result.extracted
    assert bill is not None
    ui.render(ui.section("Units, last 12 months", "Hover a bar for the month, units and amount."))
    chart_rows = _chart_rows(result)
    if chart_rows:
        try:
            st.altair_chart(ui.consumption_chart(chart_rows), width="stretch")
        except theme.ThemeError:
            ui.render(
                ui.banner(
                    "info",
                    "Chart unavailable",
                    "The chart colours are not defined. The History tab shows the same data.",
                )
            )


def _chart_rows(result: BillResult) -> list[dict[str, Any]]:
    bill = result.extracted
    assert bill is not None
    rows = _history_rows(result)
    return [
        {
            "month": month,
            "units": float(units),
            "current": current,
            "amount": ui.format_pkr(
                bill.current_bill if current else (usage.bill if usage else None)
            ),
        }
        for month, usage, current in rows
        if (units := _month_units(bill, usage, current)) is not None
    ]


def _history_tab(result: BillResult) -> None:
    bill = result.extracted
    assert bill is not None
    rows = _history_rows(result)
    table = [
        [
            ui.format_month(month) + (" (this bill)" if current else ""),
            _num(_month_units(bill, usage, current)),
            ui.format_pkr(usage.bill if usage else None),
            _PAYMENT_TEXT[calc.classify_payment(usage)],
        ]
        for month, usage, current in rows
    ]
    ui.render(
        ui.data_table(
            ["Month", "Units", "Bill", "Payment"],
            table,
            caption="Consumption history",
            right_aligned=[1, 2],
        )
    )
    _readings_tab(result)
    _fuel_tab(result)


def _json_tab(result: BillResult) -> None:
    text = ui_flow.level1_json(result)
    ui.render(
        ui.section(
            "Level 1 JSON", "Exactly what the exporter writes. Use the copy icon on the block."
        )
    )
    st.code(text, language="json")
    st.download_button(
        "Download Level 1 JSON",
        text.encode("utf-8"),
        "level1.json",
        "application/json",
        key="download_json",
        icon=":material/download:",
    )


def _fuel_tab(result: BillResult) -> None:
    bill = result.extracted
    assert bill is not None
    fuel, total = bill.fuel_adjustment, bill.printed_totals.total_fpa
    if fuel is None and total is None:
        ui.render(
            ui.empty_state(
                "No fuel adjustment",
                "This bill prints no fuel adjustment.",
                icon="local_gas_station",
            )
        )
        return
    cards = [ui.kpi_card("Printed total", ui.format_pkr(total))]
    if fuel is not None:
        cards += [
            ui.kpi_card("Reference month", ui.format_month(fuel.reference_month)),
            ui.kpi_card("Units", _num(fuel.reference_units)),
            ui.kpi_card("Rate", _num(fuel.rate)),
        ]
    ui.render(ui.section("Fuel adjustment"))
    ui.render(ui.card_grid(cards))


def _checks_tab(result: BillResult) -> None:
    """Each check by its plain name and a plain result; the raw comparison is the tooltip."""

    def name(check: Any) -> str:
        return ui_flow.CHECK_NAMES.get(check.id, check.id)

    ran = [
        (
            name(c),
            check_text.describe(c.id, c.status, c.detail, result.extracted),
            c.status == "pass",
            f"Check {c.id}",
        )
        for c in result.checks
        if c.status != "n/a"
    ]
    skipped = [c for c in result.checks if c.status == "n/a"]
    ui.render(
        ui.section(
            "Checks",
            (
                "Checks compare the figures printed on this bill with each other. A flag means two "
                "figures disagree; values are never changed."
            ),
        )
    )
    if ran:
        ui.render(ui.checklist(ran, fail_label="Flag", fail_kind="warning"))
    if skipped:
        with st.expander(f"Not applicable ({len(skipped)})"):
            rows = [
                [
                    ui.tip(name(c), f"Check {c.id}"),
                    check_text.describe(c.id, c.status, c.detail, result.extracted),
                ]
                for c in skipped
            ]
            ui.render(ui.data_table(["Check", "Result"], rows))


# ------------------------------------------------------------------ Questions (a tab of Results)


def _questions_tab(ses: ui_flow.Session) -> None:
    try:
        texts = ui_flow.question_texts()
    except PearlSenseError as exc:
        view = ui_flow.error_view(exc)
        ui.render(ui.error_state(view.title, view.what))
        return
    lock = ui_flow.locked(ui_flow.failure_for(ses, "ask"))
    ui.render(ui.section("Standard questions", "Answered from the bill's numbers: no model."))
    _chips(ses, texts)
    ui.render(ui.caption(ui.TEXT_ONLY_NOTICE))

    question = st.chat_input(
        "Ask about this bill in your own words…",
        max_chars=MAX_QUESTION_CHARS,
        key="free_question",
        disabled=bool(lock),
    )
    if lock:
        ui.render(ui.hint(lock))
    if ses.retry == "ask" and ses.last_ask is not None:
        ses.retry = None
        kind, text = ses.last_ask
        if kind == "free":
            question = text
    if question is not None:
        ses.last_ask = ("free", question)
        try:
            with st.spinner("Asking…"):
                ui_flow.ask(ses, question)
        except PearlSenseError as exc:
            ui_flow.fail(ses, "ask", exc)
            if ui_flow.locked(ui_flow.failure_for(ses, "ask")):
                st.rerun()  # the input and pills go off, with the reason
    _show_failure(ses, "ask")
    if not ses.history:
        ui.render(
            ui.empty_state(
                "No questions yet", "Pick a question to see the answer.", icon="chat_bubble"
            )
        )
    for item in ses.history:
        with st.chat_message("user"):
            ui.render(ui.message_text(item.question))
        with st.chat_message("assistant"):
            ui.render(ui.answer_text(item.answer, source=item.source, estimate=item.estimate))


def _chips(ses: ui_flow.Session, texts: dict[str, str]) -> None:
    """The standard questions as pills; the chosen one stays selected, and a new choice asks it."""
    if not ses.history and ses.pill_seen is not None:  # a new bill: nothing asked yet
        ses.pill_seen = None
        st.session_state["std_pills"] = None
    with st.container(key="ps-pills"):
        chosen = st.pills(
            "Standard questions",
            list(texts),
            format_func=lambda qid: f"{qid} · {CHIP_LABELS.get(qid, qid)}",
            key="std_pills",
            label_visibility="collapsed",
            width="stretch",
            disabled=bool(ui_flow.locked(ui_flow.failure_for(ses, "ask"))),
        )
    if chosen is not None and chosen != ses.pill_seen:
        ses.pill_seen = chosen
        try:
            ui_flow.ask_standard(ses, chosen, texts[chosen])
        except PearlSenseError as exc:
            ui_flow.fail(ses, "ask", exc)
    elif chosen is None:
        ses.pill_seen = None


# ------------------------------------------------------------------ Batch results


_FIXED_FOLDERS_HELP = (
    "Fixed to the challenge test set so the submission files are always built from the right "
    "bills. Use the CLI for other folders."
)


def batch() -> None:
    ses = session()
    _head("Batch", "Builds both submission CSVs from the challenge test bills.")
    bills = st.text_input(
        "Bills folder",
        value=ui_flow.default_bills_dir(),
        disabled=True,
        help=_FIXED_FOLDERS_HELP,
    )
    templates = st.text_input(
        "Templates folder",
        value=ui_flow.default_templates_dir(),
        disabled=True,
        help=_FIXED_FOLDERS_HELP,
    )
    found = ui_flow.folder_status(bills)
    run = False
    with st.container(
        horizontal=True, vertical_alignment="center", gap="small", key="batch-controls"
    ):
        if found is not None:
            reviewed_tint: ui.Tint = "teal" if found[1] >= found[0] else "amber"
            ui.render(ui.chip(f"{found[0]} bills found", "blue"))
            ui.render(ui.chip(f"{found[1]} reviewed", reviewed_tint))
        elif bills.strip():
            ui.render(ui.chip("Folder not found", "amber"))
        lock = _batch_lock(ses)
        run = st.button(
            "Generate CSVs",
            key="generate_csvs",
            type="primary",
            disabled=bool(lock),
            help="Writes output/level1.csv and output/level2.csv.",
        )
    if lock:
        ui.render(ui.hint(lock))
    note, bar, listing = st.empty(), st.empty(), st.empty()
    if ses.retry == "batch":
        ses.retry, run = None, True
    if run:
        _run_batch(ses, bills, templates, (note, bar, listing))
        if _batch_lock(ses):
            st.rerun()  # Generate CSVs goes off, with the reason
    _show_failure(ses, "batch")
    outcome = ses.batch
    if outcome is None:
        if ui_flow.failure_for(ses, "batch") is None:
            _empty_card(
                "batch",
                "No batch run yet",
                "Click Generate CSVs to start.",
                "table_view",
                "amber",
                upload=False,
                sample=False,
            )
        return
    _batch_results(outcome)


def _batch_lock(ses: ui_flow.Session) -> str:
    """The helper line while a daily limit or a rejected key keeps Generate CSVs off."""
    failure = ui_flow.failure_for(ses, "batch")
    outcome = ses.batch
    if failure is None and outcome is not None:
        stop = next((r for r in outcome.rows if r.error_kind in errors.LOCKING), None)
        if stop is not None:
            when = datetime.fromtimestamp(outcome.finished_at or time.time()).astimezone()
            local, _relative = errors.format_reset(when)
            return ui_flow.locked(
                ui_flow.ErrorView(
                    "error",
                    "",
                    "",
                    kind_id=stop.error_kind,
                    reset_local=local,
                    reset_at=errors.next_quota_reset(when).timestamp(),
                )
            )
    return ui_flow.locked(failure)


def _run_batch(ses: ui_flow.Session, bills: str, templates: str, holders: tuple[Any, ...]) -> None:
    note, bar, listing = holders
    names: list[str] = []
    done: dict[str, ui_flow.BatchRow] = {}

    def show(finished: int, total: int) -> None:
        items: list[tuple[str, str, str]] = []
        for index, name in enumerate(names):
            row = done.get(name)
            if row is not None:
                items.append((name, row.provider, _BATCH_STATE.get(row.status, "ok")))
            else:
                items.append((name, "", "running" if index == finished else "queued"))
        bar.progress(finished / total if total else 0.0, text=f"{finished} of {total} bills read")
        ui.render_into(listing, ui.queue(items))

    def on_plan(ids: list[str]) -> None:
        names.extend(ids)
        show(0, len(ids))

    def on_progress(number: int, total: int, result: BillResult) -> None:
        done[result.bill_id] = ui_flow.batch_row(result)
        show(number, total)

    ui.render_into(
        note,
        ui.banner(
            "info",
            "Reading the bills",
            "Keep this page open: leaving it stops the run.",
        ),
    )
    try:
        ui_flow.run_batch(ses, bills, templates, progress=on_progress, plan=on_plan)
    except PearlSenseError as exc:
        ui_flow.fail(ses, "batch", exc)
    for holder in holders:
        holder.empty()


def _status_cell(row: ui_flow.BatchRow) -> ui.Html:
    if row.not_attempted:
        return ui.status_badge_cell("Not attempted", "neutral")
    if row.status == "failed":
        return ui.status_badge_cell("Failed", "danger")
    if row.status == "provider_mismatch":
        return ui.status_badge_cell("Provider mismatch", "warning")
    return ui.status_badge_cell("Read", "success")


def _flags_for(row: ui_flow.BatchRow) -> ui.Html:
    return ui.flags_cell(row.flag_checks, row.flags)


def _batch_stop(outcome: ui_flow.BatchOutcome) -> str | None:
    """The one callout for a batch a model failure stopped or spoiled, from the error catalogue."""
    for position, row in enumerate(outcome.rows, start=1):
        if row.status != "failed" or row.error_kind in ("", "schema", "empty", "other"):
            continue
        kind = errors.kind_of(row.error_kind)
        when = datetime.fromtimestamp(outcome.finished_at or time.time()).astimezone()
        local, _relative = errors.format_reset(when)
        summary = errors.batch_summary(kind, position, len(outcome.rows), local)
        return ui.error_state(errors.TITLES[kind], summary)
    return None


def _batch_results(outcome: ui_flow.BatchOutcome) -> None:
    counts = {s: sum(r.status == s for r in outcome.rows) for s in _BATCH_STATE}
    read = [r for r in outcome.rows if r.status != "failed"]
    flagged = sum(r.flags > 0 for r in read)
    mismatched = counts["provider_mismatch"]
    review = sum(r.flags > 0 or r.status == "provider_mismatch" for r in read)
    ui.render(
        ui.card_grid(
            [
                ui.kpi_card(
                    "Bills read", str(counts["ok"]), f"of {len(outcome.rows)}", ("task_alt", "teal")
                ),
                ui.kpi_card(
                    "Need review",
                    str(review),
                    f"{flagged} flagged · {mismatched} mismatched",
                    ("flag", "warning" if review else "blue"),
                ),
                ui.kpi_card(
                    "Failed",
                    str(counts["failed"]),
                    "could not be read",
                    ("error", "danger" if counts["failed"] > 0 else "blue"),
                ),
            ]
        )
    )
    verified = not outcome.problems and ui_flow.csv_rows_exact(outcome)
    stopped = _batch_stop(outcome)
    if stopped is not None:
        ui.render(stopped)
    elif verified and outcome.exit_code == 0:
        ui.render(ui.banner("success", "Both files verified"))
    elif verified:
        ui.render(ui.banner("warning", "Both files verified, some bills need review"))
    else:
        ui_flow.LOG.info("batch did not verify: %s", ui_flow.problems_text(outcome.problems))
        ui.render(
            ui.error_state("The files did not verify", "No CSV was produced. Please try again.")
        )
    ui.render(ui.section("Verification summary", "Checked against the organizer's templates."))
    with st.container(key="verify"):
        ui.render(
            ui.checklist(
                [
                    (
                        "Level 1 rows",
                        f"{outcome.level1_rows} of {outcome.required[0]}",
                        outcome.level1_rows == outcome.required[0],
                    ),
                    (
                        "Level 2 rows",
                        f"{outcome.level2_rows} of {outcome.required[1]}",
                        outcome.level2_rows == outcome.required[1],
                    ),
                    (
                        "Order, empty cells and JSON keys",
                        "Verified" if not outcome.problems else "Problems found",
                        not outcome.problems,
                    ),
                    (
                        "Every bill read and cross-checked",
                        f"Exit code {outcome.exit_code}",
                        outcome.exit_code == 0,
                    ),
                ]
            )
        )
        if outcome.level1 and outcome.level2:
            with st.container(horizontal=True, key="verify-actions"):
                for name, data in (("level1", outcome.level1), ("level2", outcome.level2)):
                    st.download_button(
                        f"Download {name}.csv",
                        data,
                        f"{name}.csv",
                        "text/csv",
                        key=f"download_{name}",
                        type="secondary",
                        icon=":material/download:",
                        width="content",
                    )
    ui.render(ui.section("Results"))
    cached = sum(r.cache_hit for r in outcome.rows)
    note = f"{cached} of {len(outcome.rows)} from cache · model {ui_flow.model_label()}"
    ui.render(ui.table_note(note))
    rows = [
        [r.bill_id, ui.provider_chip_cell(r.provider), _status_cell(r), _flags_for(r)]
        for r in outcome.rows
    ]
    ui.render(ui.data_table(["Bill", "Provider", "Status", "Flags"], rows))
    if outcome.review:
        ui.render(
            ui.banner(
                "warning",
                "Bills to review",
                "The provider read differs from the file name for: " + ", ".join(outcome.review),
            )
        )


# ------------------------------------------------------------------ Privacy and how it works


def privacy() -> None:
    _head(ui.PRIVACY_PAGE_TITLE, "What stays on this computer, and what is sent.")
    ui.render(ui.steps_strip(HOW_IT_WORKS))
    ui.render(
        ui.card_grid(
            [
                ui.info_card(
                    "Stays on this computer",
                    "The original image, text recognition, masking and your approval.",
                ),
                ui.info_card(
                    "Sent to Gemini", "The masked image and its prompt, or a question as text."
                ),
            ]
        )
    )
    ui.render(ui.section("Limits"))
    ui.render(ui.limits_list())


# ------------------------------------------------------------------ shell


def _to_results() -> None:
    """Old addresses (/ask, /bill-details) lead to Results."""
    _goto("results")


def ask_redirect() -> None:
    _to_results()


def details_redirect() -> None:
    _to_results()


def main() -> None:
    st.set_page_config(page_title=PAGE_TITLE, layout="wide", initial_sidebar_state="auto")
    theme.inject()
    try:
        active = load_settings(require_model=False)  # a model outside the allowlist stops here
    except ConfigError as exc:
        ui.render(ui.error_state("Configuration problem", str(exc)))
        st.stop()
    _announce_model(active.model_name)
    pages = {
        "decode": st.Page(
            decode,
            title="Decode a bill",
            url_path="decode",
            default=True,
            icon=":material/upload_file:",
        ),
        "results": st.Page(
            results, title="Results", url_path="results", icon=":material/receipt_long:"
        ),
        "batch": st.Page(batch, title="Batch", url_path="batch", icon=":material/table_view:"),
        "privacy": st.Page(
            privacy,
            title=ui.PRIVACY_PAGE_TITLE,
            url_path="privacy",
            icon=":material/shield:",
            visibility="hidden",
        ),
        "ask": st.Page(
            ask_redirect, title="Ask", url_path="ask", visibility="hidden", icon=":material/forum:"
        ),
        "details": st.Page(
            details_redirect,
            title="Bill details",
            url_path="bill-details",
            visibility="hidden",
            icon=":material/receipt_long:",
        ),
    }
    _PAGES.update(pages)
    st.logo(str(LOGO), icon_image=str(LOGO_ICON))
    with st.sidebar, st.container(key="ps-foot"):
        _label, kind = status_pill()
        ui.render(ui.sidebar_status("Masking on" if kind == "success" else "Masking: review", kind))
        _link("privacy", ui.PRIVACY_PAGE_TITLE, ":material/verified_user:")
    st.navigation(list(pages.values()), position="sidebar").run()


if __name__ == "__main__":  # Streamlit runs the script as __main__; tests import the pages
    main()
