"""Every check has plain Pass, Flag and Not applicable text, and none shows a raw expression."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import check_text
import ui_flow
from schemas import LateTier

EN = "\N{EN DASH}"
FORBIDDEN = ("=", "!=", "payable -", "within:", "tier ", "FPA", "<", ">", "[")


def clean(text: str) -> None:
    assert text and not any(bad in text for bad in FORBIDDEN), text


def test_every_check_id_has_pass_flag_and_not_applicable_text() -> None:
    assert set(check_text.CHECK_TEXT) == set(ui_flow.CHECK_NAMES)
    for check_id, spec in check_text.CHECK_TEXT.items():
        assert spec["passed"] and spec["na"] and spec["na_layout"] and spec["flag"], check_id
        for status, detail in (("pass", "x"), ("n/a", "x"), ("n/a", check_text.LAYOUT_DETAIL)):
            clean(check_text.describe(check_id, status, detail))
        clean(check_text.describe(check_id, "flag", "unmatched detail"))
        clean(spec["flag_other"])
        for _pattern, _kind, sentence in spec["flag"]:
            clean(sentence.replace("{", "").replace("}", ""))


FLAGS = {
    "C1": "tier after payable - within: 987 != 1987",
    "C2": "payable after vs highest tier: 5000 != 5500",
    "C3": "register units: 400 != 417",
    "C4": "sum of charges: 14250.5 != 14300",
    "C5": "sum of taxes: 100 != 120",
    "C6": "date order: 2026-10-02 <= 2026-10-01 <= 2026-10-10",
    "C7": "missing ['2026-01', '2026-02']; flags none",
    "C8": "FPA units vs 2026-08: 300 != 310",
    "N1": "total - subsidies vs net: 900 != 950",
    "N2": "net % + taxes %: 99.5 != 100",
    "N3": "grand total vs payable within: 3000 != 3100",
    "L1": "bill + FPA vs within: 2000 != 2100",
    "L2": "rate x units vs FPA: 50 != 60",
    "K1": "Energy charge: units x rate: 1000 != 1100",
    "K2": "charges + taxes vs current bill: 1000 != 1100",
    "K3": "credit balance -500: payable within 300 is neither 0 nor the balance",
    "K4": "5% of charges vs surcharge: 500 != 550",
    "K5": "12 bars of 13",
}


def test_flag_sentences_state_the_disagreement_in_plain_words() -> None:
    assert set(FLAGS) <= set(check_text.CHECK_TEXT)
    for check_id, detail in FLAGS.items():
        clean(check_text.describe(check_id, "flag", detail))
    assert check_text.describe("C4", "flag", FLAGS["C4"]) == (
        "Adding the charge lines gives PKR 14,250.50, but the bill prints a total of PKR 14,300."
    )
    assert check_text.describe("C3", "flag", FLAGS["C3"]) == (
        "The meter readings give 400 units, but the bill prints 417 units used."
    )


def test_a_late_surcharge_flag_names_its_dates_and_shows_only_failing_parts() -> None:
    tier = LateTier(
        window="after",
        date_from=date(2026, 9, 28),
        date_to=None,
        surcharge=Decimal(1987),
        percent=None,
        payable=Decimal(9000),
    )
    bill = type("B", (), {"late_tiers": [tier]})()
    detail = "tier between payable - within: 100 = 100; tier after payable - within: 987 != 1987"
    assert check_text.describe("C1", "flag", detail, bill) == (
        "The late surcharge after 28 Sep 2026 is printed as PKR 1,987, "
        "but the amounts work out to PKR 987."
    )
    assert check_text.day_range(date(2026, 9, 29), date(2026, 10, 1)) == f"29 Sep{EN}1 Oct 2026"
    assert check_text.day_range(date(2026, 9, 29), date(2026, 9, 30)) == f"29{EN}30 Sep 2026"
