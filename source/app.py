"""PearlSense AI: Streamlit app shell (SPEC §15.3, stage 9a).

This file only composes ``theme``, ``components`` and Streamlit primitives. The four
destinations show their empty states; the functional screens are stage 9b. No page makes a
model call, reads an image or extracts anything: that happens only when a user triggers it.
"""

from __future__ import annotations

import os

import streamlit as st

import components as ui
import redaction
import theme

PAGE_TITLE = "PearlSense AI"


def status_chips() -> list[tuple[str, ui.BadgeKind]]:
    """Model, redaction configuration and cache chips (SPEC §15.3). Fails closed."""
    model = os.environ.get("MODEL_NAME", "").strip()
    chips: list[tuple[str, ui.BadgeKind]] = [
        (f"Model: {model}", "info") if model else ("Model: not configured", "warning")
    ]
    try:
        reviewed, pending = redaction.load_config().counts()
    except Exception:  # the registry must load; otherwise say so and show nothing else
        chips.append(("Redaction: unavailable", "danger"))
    else:
        chips.append(
            ("Redaction: all reviewed", "success")
            if pending == 0 and reviewed
            else (f"Redaction: {pending} pending", "warning")
        )
    chips.append(("Cache: on", "neutral"))
    return chips


def dashboard() -> None:
    ui.render(ui.page_title("Dashboard", "Upload an electricity bill to read it and check it."))
    ui.render(
        ui.empty_state(
            "No bill yet",
            "Nothing has been processed in this session.",
            "Upload a bill to start.",
        )
    )
    ui.render(ui.stepper())


def bill_details() -> None:
    ui.render(
        ui.page_title("Bill details", "Charges, readings, history, fuel adjustment and checks.")
    )
    ui.render(
        ui.empty_state(
            "No bill loaded", "Process a bill on the Dashboard first.", "Go to Dashboard."
        )
    )


def ask() -> None:
    ui.render(ui.page_title("Ask about this bill", "Standard questions and your own."))
    ui.render(
        ui.empty_state(
            "No bill loaded", "Process a bill on the Dashboard first.", "Go to Dashboard."
        )
    )


def batch() -> None:
    ui.render(ui.page_title("Batch results", "Generate the two CSV files for a folder of bills."))
    ui.render(ui.empty_state("No batch run yet", "Nothing has been generated in this session.", ""))


def main() -> None:
    st.set_page_config(page_title=PAGE_TITLE, layout="wide", initial_sidebar_state="auto")
    theme.inject()
    ui.render(ui.app_header(status_chips()))
    pages = [
        st.Page(dashboard, title="Dashboard", url_path="dashboard", default=True),
        st.Page(bill_details, title="Bill details", url_path="bill-details"),
        st.Page(ask, title="Ask about this bill", url_path="ask"),
        st.Page(batch, title="Batch results", url_path="batch"),
    ]
    with st.sidebar:
        ui.render(ui.privacy_notice(compact=True))
    st.navigation(pages).run()


if __name__ == "__main__":  # Streamlit runs the script as __main__; tests import the pages
    main()
