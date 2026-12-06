"""Level 2 answer tests (SPEC §12, §18.2): every question on synthetic bills. No model, no I/O."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Any

import pytest
from factories import fuel, hist, make_bill, reg, tax, tier

import answers
import calculations as calc
from answers import QUESTION_IDS, answer, answer_all
from normalize import add_months, normalize
from schemas import ExtractedBill

NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def label(key: str) -> str:
    return f"{NAMES[int(key[5:]) - 1]}{key[2:4]}"


def rows(
    units: list[str | None] | None = None,
    bills: list[str | None] | None = None,
    pay: Mapping[int, tuple[str, str | None]] | None = None,
    month: str = "2026-09",
) -> list[dict[str, Any]]:
    """12 DISCO history rows for ``month - 12 .. month - 1``; ``pay`` maps an index to a cell."""
    out = []
    for i in range(12):
        key = add_months(month, -12 + i)
        cell, payment = (pay or {}).get(i, ("blank", None))
        out.append(
            hist(
                label(key),
                units=(units or [str(i + 1) for i in range(12)])[i],
                bill=(bills or [str((i + 1) * 100) for i in range(12)])[i],
                payment_cell=cell,
                payment=payment,
            )
        )
    return out


def ask(qid: str, **fields: Any) -> str:
    bill = make_bill(**fields)
    return answer(qid, bill, normalize(bill))


def disco(**fields: Any) -> ExtractedBill:
    fields.setdefault("history", rows())
    fields.setdefault("units_consumed", "20")
    fields.setdefault("current_bill", "2000")
    return make_bill(**fields)


# ------------------------------------------------------------------ helpers


def test_every_question_id_has_an_answer_on_an_empty_bill() -> None:
    bill = make_bill()
    result = answer_all(bill, normalize(bill))
    assert list(result) == list(QUESTION_IDS) and len(QUESTION_IDS) == 12
    assert all(text.strip() for text in result.values())
    for qid in ("Q10", "Q11", "Q12"):
        assert result[qid].startswith("Estimate:")


def test_answers_are_deterministic_and_use_no_model() -> None:
    bill = disco()
    norm = normalize(bill)
    assert answer_all(bill, norm) == answer_all(bill, norm)
    assert "google" not in answers.__dict__ and "gemini_client" not in answers.__dict__


def test_unreadable_answers_cover_all_twelve() -> None:
    result = answers.unreadable_answers()
    assert list(result) == list(QUESTION_IDS)
    assert all(text == answers.UNREADABLE for text in result.values())


def test_formatting_helpers() -> None:
    assert answers.pkr(Decimal("1234.50")) == "PKR 1,234.50"
    assert answers.pkr(Decimal("-0.41")) == "PKR -0.41"
    assert answers.units(Decimal(1)) == "1 unit" and answers.units(Decimal(1000)) == "1,000 units"
    assert answers.percent(Decimal("16.6149")) == "16.6%"
    assert calc.month_text("2025-09") == "September 2025"
    assert answers.listing(["a", "b", "c"]) == "a, b and c"


# ------------------------------------------------------------------ Q1


def test_q1_standard_connection_states_what_is_absent() -> None:
    text = ask("Q1", customer_type="STAR", registers=[reg(label=None)])
    assert text.startswith("This appears to be a standard connection")
    assert "single meter register" in text and "STAR" in text and "not NM" in text


def test_q1_net_metering_from_any_strong_evidence() -> None:
    text = ask(
        "Q1",
        customer_type="NM",
        net_metering_evidence=["net_metering_benefit_line"],
        totals={"net_metering_benefit": "-114640.13"},
    )
    assert text.startswith("This is a net-metered (solar) connection")
    assert "customer type is printed as NM" in text and "benefit line" in text
    assert "PKR -114,640.13" in text


def test_q1_weak_evidence_and_time_of_use_are_not_net_metering() -> None:
    regs = [reg(label="Energy - Off Peak"), reg(label="Energy - Peak")]
    text = ask(
        "Q1", registers=regs, net_metering_evidence=["credit_cr_amount", "negative_history_units"]
    )
    assert text.startswith("This appears to be a standard connection")
    assert "time-of-use" in text and "not net metering" in text


def test_q1_import_export_registers_count() -> None:
    regs = [reg(label="Import Energy"), reg(label="Export Energy")]
    assert ask("Q1", registers=regs).startswith("This is a net-metered")


def test_q1_never_claims_a_hidden_meter_area() -> None:
    # The area_redacted note does not say which area was masked, so the answer must not either.
    text = ask("Q1", notes=["area_redacted"])
    assert "hidden" not in text and "meter area" not in text
    assert text.startswith("This appears to be a standard connection")


def test_q1_import_only_registers_do_not_claim_an_export_register() -> None:
    regs = [reg(label="Import Energy"), reg(label="Reactive Energy")]
    text = ask("Q1", registers=regs)
    assert text.startswith("This is a net-metered")  # the verdict is unchanged
    assert "an import meter register is printed" in text
    assert "export" not in text and "import and export" not in text


def test_q1_registers_are_evidence_only_when_the_evidence_lists_them() -> None:
    regs = [reg(label="Import Energy"), reg(label="Export Energy")]
    beside = ask(
        "Q1", registers=regs, customer_type="NM", net_metering_evidence=["net_metering_label"]
    )
    assert beside.startswith("This is a net-metered")
    assert "customer type is printed as NM" in beside and "net-metering label" in beside
    assert "registers" not in beside  # not asserted beside other evidence
    listed = ask("Q1", registers=regs, net_metering_evidence=["import_export_registers"])
    assert "import and export meter registers are printed" in listed


# ------------------------------------------------------------------ Q2


def test_q2_reports_the_highest_month_and_the_current_month() -> None:
    text = ask("Q2", history=rows(), units_consumed="20")
    assert "12 units, in August 2026" in text
    assert "20 units, which would be higher" in text


def test_q2_lists_every_month_on_a_tie_and_names_unusable_months() -> None:
    units: list[str | None] = ["5", "9", "9", None, "1", "1", "1", "1", "1", "1", "1", "1"]
    text = ask("Q2", history=rows(units), units_consumed="3")
    assert "9 units, in October 2025 and November 2025 (a tie)" in text
    assert "No usable value is shown for December 2025" in text
    assert "which doesn't change this" in text


def test_q2_missing_current_units_uses_the_missing_data_wording() -> None:
    text = ask("Q2", history=rows(), units_consumed=None)
    assert text.endswith(
        "The bill doesn't show units for the current month (September 2026), so it can't be "
        "compared with the highest month."
    )


def test_q2_without_any_usable_month() -> None:
    assert "doesn't show units for any of the last 12 months" in ask("Q2")


# ------------------------------------------------------------------ Q3


def test_q3_lists_fuel_figures_with_both_month_meanings() -> None:
    bill = disco(
        charges=[
            {"type": "fpa", "label": "FCA", "amount": "370.76", "units": "100", "rate": "3.7076"}
        ],
        taxes=[tax("gst", "7.00", "GST on FPA")],
        totals={"total_fpa": "377.76"},
        fuel_adjustment=fuel(reference_month="2026-07", reference_units="9", source="both"),
    )
    text = answer("Q3", bill, normalize(bill))
    assert "FCA: PKR 370.76 (100 units at 3.7076)" in text and "Total FPA: PKR 377.76" in text
    assert "GST on FPA (itemised tax): PKR 7.00" in text
    assert "fuel used in July 2026 (the reference month)" in text
    assert "charged on the September 2026 bill" in text and "Urdu note" in text
    assert "differ from the units in July 2026 in the history (11)" in text


def test_q3_without_a_fuel_amount_or_reference_month() -> None:
    assert "doesn't show a fuel adjustment" in ask("Q3")
    text = ask("Q3", totals={"total_fpa": "5"})
    assert "doesn't print the month" in text and "September 2026" in text


# ------------------------------------------------------------------ Q4


DUE = {"due_date": "2026-10-05", "payable_within_due_date": "1000"}


def test_q4_leads_with_the_amount_due_by_the_due_date_then_lists_later_tiers() -> None:
    tiers = [
        tier("until", date_to="2026-10-05", payable="1000"),
        tier(
            "between", date_from="2026-10-06", date_to="2026-10-20", surcharge="50", payable="1050"
        ),
        tier("after", date_from="2026-10-21", surcharge="100", percent="10", payable="1100"),
    ]
    text = ask("Q4", late_tiers=tiers, **DUE)
    assert text.startswith("By 5 October 2026: pay PKR 1,000, no surcharge.")
    assert "from 6 October 2026 to 20 October 2026: pay PKR 1,050 (surcharge PKR 50)" in text
    assert "after 21 October 2026: pay PKR 1,100 (surcharge PKR 100)" in text
    assert "up to" not in text and "payable PKR" not in text


def test_q4_surcharge_is_the_payable_minus_the_amount_due_and_a_mismatch_is_noted() -> None:
    tiers = [tier("after", date_from="2026-10-21", surcharge="70", payable="1100")]
    text = ask("Q4", late_tiers=tiers, **DUE)
    assert "pay PKR 1,100 (surcharge PKR 100)" in text  # 1,100 - 1,000, not the printed 70
    assert "printed surcharge is PKR 70" in text and "printed figure differs" in text
    same = ask(
        "Q4",
        late_tiers=[tier("after", date_from="2026-10-21", surcharge="100", payable="1100")],
        **DUE,
    )
    assert "differs" not in same


def test_q4_drops_tiers_on_or_before_the_due_date_and_tiers_with_conflicting_dates() -> None:
    tiers = [
        tier(
            "between", date_from="2026-10-01", date_to="2026-10-05", surcharge="9", payable="1009"
        ),
        tier(
            "between", date_from="2026-10-20", date_to="2026-10-10", surcharge="8", payable="1008"
        ),
        tier("after", date_from="2026-10-21", surcharge="100", payable="1100"),
    ]
    text = ask("Q4", late_tiers=tiers, **DUE)
    assert "1,009" not in text and "1,008" not in text and "PKR 1,100" in text


def test_q4_with_no_later_tier_is_only_the_first_line() -> None:
    text = ask("Q4", late_tiers=[tier("until", date_to="2026-10-05", payable="1000")], **DUE)
    assert text == "By 5 October 2026: pay PKR 1,000, no surcharge."


def test_q4_without_the_due_date_or_the_amount_lists_the_tiers_as_printed() -> None:
    text = ask("Q4", late_tiers=[tier("between", surcharge="50", payable="1050")])
    assert "doesn't show both the due date" in text
    assert "the date isn't legible on the bill, surcharge PKR 50, payable PKR 1,050" in text
    assert ask("Q4") == "The bill shows no late payment surcharge."


# ------------------------------------------------------------------ Q5


def test_q5_compares_with_the_same_month_last_year() -> None:
    text = ask("Q5", history=rows(), units_consumed="20")
    assert text.startswith("Yes. September 2026 has 20 units and September 2025 had 1 unit")
    assert "19 units more" in text and "1,900.0% higher" in text


def test_q5_fewer_and_equal() -> None:
    units: list[str | None] = ["40", *["1"] * 11]
    assert ask("Q5", history=rows(units), units_consumed="30").startswith("No.")
    assert "no difference" in ask("Q5", history=rows(units), units_consumed="40")


@pytest.mark.parametrize("baseline", ["0", "-5"])
def test_q5_gives_no_percentage_for_a_zero_or_negative_baseline(baseline: str) -> None:
    units: list[str | None] = [baseline, *["1"] * 11]
    text = ask("Q5", history=rows(units), units_consumed="30")
    assert "%" not in text and "a percentage isn't given" in text


def test_q5_missing_values_are_unavailable() -> None:
    units: list[str | None] = [None, *["1"] * 11]
    assert "units for September 2025" in ask("Q5", history=rows(units), units_consumed="5")
    assert "doesn't show the units for September 2026" in ask("Q5", history=rows())


# ------------------------------------------------------------------ Q6


def test_q6_average_and_comparison_exclude_the_current_month() -> None:
    text = ask("Q6", history=rows(), units_consumed="26")
    assert "12 months before this one is 6.5 units" in text
    assert "26 units, which is 19.5 units more (300.0%) than the average" in text
    assert "not part of the average" in text


def test_q6_partial_history_states_n_and_equal_comparison() -> None:
    units: list[str | None] = ["10", "20", *[None] * 10]
    text = ask("Q6", history=rows(units), units_consumed="15")
    assert "the 2 of the previous 12 months shown is 15.0 units" in text
    assert "the same as the average" in text
    assert "no average" in ask("Q6")


# ------------------------------------------------------------------ Q7


def test_q7_totals_and_averages_for_complete_seasons() -> None:
    text = ask("Q7", history=rows())
    assert "June 2026, July 2026 and August 2026; total 33 units, average 11.0 units" in text
    assert (
        "December 2025, January 2026 and February 2026; total 15 units, average 5.0 units" in text
    )
    assert "summer has 18 units more in total" in text
    assert "6.0 units more per month on average" in text


def test_q7_fewer_in_summer() -> None:
    units: list[str | None] = [*["5"] * 3, *["9"] * 3, *["5"] * 3, *["1"] * 3]
    assert "fewer in total" in ask("Q7", history=rows(units))


def test_q7_partial_season_compares_averages_only() -> None:
    units: list[str | None] = [str(i + 1) for i in range(12)]
    units[9] = None  # June 2026
    text = ask("Q7", history=rows(units))
    assert "No usable value is shown for June 2026" in text and "only the monthly averages" in text


def test_q7_months_used_lists_only_months_in_the_total_and_average() -> None:
    units: list[str | None] = [str(i + 1) for i in range(12)]
    units[9] = None  # June 2026: one summer month without a usable value
    text = ask("Q7", history=rows(units))
    summer = text.split("Winter")[0]
    assert "months used: July 2026 and August 2026; total 23 units, average 11.5 units" in summer
    assert "June 2026" not in summer
    assert "No usable value is shown for June 2026" in text


def test_q7_a_missing_season_is_unavailable() -> None:
    units: list[str | None] = [str(i + 1) for i in range(12)]
    units[5:8] = [None, None, None]  # three summer months of the window (Jun, Jul, Aug 2026)
    units[9:12] = [None, None, None]
    text = ask("Q7", history=rows(units))
    assert "doesn't show usable units for summer" in text


# ------------------------------------------------------------------ Q8


def test_q8_all_paid_or_nothing_due_is_yes() -> None:
    pay = {i: ("amount", str((i + 1) * 100)) for i in range(12)}
    bills: list[str | None] = [str((i + 1) * 100) for i in range(12)]
    bills[0] = "0"
    text = ask("Q8", history=rows(bills=bills, pay=pay))
    assert text.startswith("Yes, every month shown is paid")
    assert "nothing due: September 2025" in text and "doesn't show whether a later payment" in text


def test_q8_distinguishes_printed_zero_blank_unreadable_and_partial() -> None:
    pay = {
        0: ("amount", "0"),
        1: ("blank", None),
        2: ("unreadable", None),
        3: ("amount", "150"),
        4: ("amount", "499.5"),  # within PKR 1 of the 500 bill
    }
    text = ask("Q8", history=rows(pay=pay))
    assert text.startswith("No, not every bill is shown as paid")
    assert "the bill shows a payment of PKR 0 for September 2025" in text
    assert "only PKR 150 is shown as paid for December 2025" in text
    assert "no payment amount is printed for October 2025, " in text
    assert "the payment is not legible for November 2025" in text
    assert "paid: January 2026" in text and "past due dates aren't printed" in text


def test_q8_a_legible_payment_beside_an_unreadable_bill_amount() -> None:
    bills: list[str | None] = [*[None], *["500"] * 11]
    text = ask("Q8", history=rows(bills=bills, pay={0: ("amount", "3600")}))
    assert "the bill amount for September 2025 isn't legible" in text
    assert "payment of PKR 3,600 shown can't be compared with it" in text
    assert "payment is not legible" not in text  # the payment is legible; the bill is not


def test_q8_blank_cells_alone_cannot_be_confirmed() -> None:
    text = ask("Q8", history=rows())
    assert text.startswith("I can't confirm that every bill was paid")
    assert "no payment amount is printed for September 2025" in text


def test_q8_ke_judges_only_its_three_payment_rows() -> None:
    bill = make_bill(
        provider="KE",
        bill_month="2026-09",
        payment_history=[
            {"label": f"0{m}/26", "billed": "100", "paid_on": f"2026-0{m}-20", "payment": "100"}
            for m in (6, 7, 8)
        ],
    )
    text = answer("Q8", bill, normalize(bill))
    assert text.startswith("Yes") and "prints only 3 payment rows" in text


# ------------------------------------------------------------------ Q9


def test_q9_mixed_trend_is_down_overall() -> None:
    units: list[str | None] = [*["1"] * 10, "70", "49"]
    text = ask("Q9", history=rows(units), units_consumed="58")
    assert "units are down from July 2026 to September 2026 (mixed" in text
    assert "August 2026 down to 49 units from 70 units" in text
    assert "September 2026 up to 58 units from 49 units" in text


def test_q9_missing_month_uses_the_remaining_pair() -> None:
    units: list[str | None] = [*["1"] * 10, None, "49"]
    text = ask("Q9", history=rows(units), units_consumed="58")
    assert "remaining pair" in text and "units are up from August 2026" in text
    only_one = ask("Q9", history=rows([*[None] * 11, "5"]), units_consumed=None)
    assert "no trend" in only_one


# ------------------------------------------------------------------ Q10


def test_q10_uses_the_same_month_last_year_with_a_cross_check() -> None:
    text = ask("Q10", history=rows(), units_consumed="20")
    assert text.startswith("Estimate: about 2 units for October 2026")
    assert "same month last year, October 2025" in text
    assert "average of the last 3 months is 14.3 units" in text and "more" in text


def test_q10_falls_back_to_the_recent_average_and_can_be_unavailable() -> None:
    units: list[str | None] = [str(i + 1) for i in range(12)]
    units[1] = None  # October 2025
    text = ask("Q10", history=rows(units), units_consumed="20")
    assert "Method: the average of the 3 recent months" in text
    empty = ask("Q10")
    assert empty.startswith("Estimate:") and "can't be estimated" in empty


# ------------------------------------------------------------------ Q11


def test_q11_averages_printed_bills_and_excludes_the_current_bill() -> None:
    text = ask("Q11", history=rows())
    assert "about PKR 650 per month" in text.replace("650.00", "650")
    assert "12 printed bill amounts" in text and "current bill is not included" in text


def test_q11_mentions_zero_bills_and_carried_balances() -> None:
    bills: list[str | None] = ["0", *[str((i + 1) * 100) for i in range(1, 12)]]
    pay = {1: ("amount", "50")}
    text = ask("Q11", history=rows(bills=bills, pay=pay))
    assert "Zero or negative bills are included as printed (September 2025)" in text
    assert "carried balances" in text
    assert "carried balances" in ask("Q11", history=rows(), arrears="500")


def test_q11_ke_discloses_its_short_seasonal_window_and_no_bills_is_unavailable() -> None:
    bill = make_bill(
        provider="KE",
        payment_history=[
            {"label": "08/26", "billed": "300", "paid_on": "2026-08-20", "payment": "300"}
        ],
    )
    text = answer("Q11", bill, normalize(bill))
    assert "may be seasonal" in text and "1 printed bill amounts" in text
    assert "no monthly figure can be given" in ask("Q11")


# ------------------------------------------------------------------ Q12


def test_q12_answers_both_meanings_and_explains_the_gap() -> None:
    text = ask(
        "Q12",
        history=rows(),
        current_bill="2000",
        arrears="300",
        payable_within_due_date="2500",
        totals={"installment": "200"},
    )
    assert text.startswith("Estimate: if 'last month' means this bill's month (September 2026)")
    assert "roughly PKR 2,000" in text
    assert "difference from the current bill is PKR 500" in text
    assert "arrears PKR 300 and installment PKR 200" in text
    assert "don't fully explain" not in text and "an installment may recur" in text
    assert "you used 12 units and were billed PKR 1,200" in text


def test_q12_flags_components_that_do_not_explain_the_gap() -> None:
    text = ask("Q12", history=rows(), current_bill="2000", payable_within_due_date="2500")
    assert "no printed component explains it" in text
    assert "no other printed components" not in text and "don't fully explain" not in text
    assert "an installment may recur" in text  # the rest of the answer is unchanged


def test_q12_components_that_only_partly_explain_the_gap_keep_the_old_wording() -> None:
    text = ask(
        "Q12",
        history=rows(),
        current_bill="2000",
        payable_within_due_date="2500",
        arrears="100",
    )
    assert "the printed components are arrears PKR 100." in text
    assert "These components don't fully explain the difference." in text


def test_q12_unavailable_previous_month_still_answers_the_current_one() -> None:
    units: list[str | None] = [*["1"] * 11, None]
    text = ask("Q12", history=rows(units), current_bill="2000")
    assert "roughly PKR 2,000" in text and "isn't available" in text


def test_q12_ke_uses_previous_dues() -> None:
    bill = make_bill(
        provider="KE", current_bill="1000", payable_within_due_date="1250",
        totals={"previous_dues": "250"},
    )  # fmt: skip
    text = answer("Q12", bill, normalize(bill))
    assert "previous dues PKR 250" in text and "don't fully explain" not in text


# ------------------------------------------------------------------ audit regressions


def test_q4_never_hides_a_printed_surcharge_behind_a_null_payable() -> None:
    text = ask("Q4", late_tiers=[tier("after", date_from="2026-10-21", surcharge="100")])
    assert "no late payment surcharge" not in text
    assert "after 21 October 2026, surcharge PKR 100" in text


def test_q8_a_missing_history_row_does_not_claim_the_bill_prints_no_payment() -> None:
    pay = {i: ("amount", str((i + 1) * 100)) for i in range(12)}
    history = rows(pay=pay)
    del history[3]  # December 2025 has no usable row
    text = ask("Q8", history=history)
    assert "there is no usable history row for December 2025" in text
    assert "no payment amount is printed for December 2025" not in text
    assert text.startswith("I can't confirm that every bill was paid")


# ------------------------------------------------------------------ negative units (SPEC §10)

_NEGATIVE = "printed as negative figures"
_NM_NEGATIVE = "printed as negative figures on this net-metering bill"


def _negative_rows() -> list[str | None]:
    return ["-5", "10", "-20", "30", "40", "50", "60", "70", "80", "90", "100", "-8"]


def test_negative_units_are_kept_as_printed_and_qualified_on_a_net_metering_bill() -> None:
    kwargs = {"history": rows(_negative_rows()), "net_metering_evidence": ["net_metering_label"]}
    q6 = ask("Q6", units_consumed=None, **kwargs)
    assert "average monthly units over the 12 months before this one is 41.4 units" in q6
    for qid in ("Q6", "Q7", "Q9", "Q10", "Q12"):
        text = ask(qid, current_bill="2000", units_consumed="20", **kwargs)
        assert _NM_NEGATIVE in text and "gross electricity consumption" in text, qid
        assert "exceed" not in text and "exported" not in text, qid  # no cause is asserted


def test_the_negative_qualification_is_absent_without_negative_units_and_not_nm_when_not_nm() -> (
    None
):
    for qid in ("Q6", "Q7", "Q9", "Q10", "Q12"):
        assert _NEGATIVE not in ask(qid, history=rows(), units_consumed="20", current_bill="2000")
    text = ask("Q6", history=rows(_negative_rows()), units_consumed="20")
    assert _NEGATIVE in text and "net-metering" not in text


# ------------------------------------------------------------------ stage 10e: wording


def test_q3_repeats_nothing_and_leaves_out_zero_lines() -> None:
    bill = disco(
        charges=[
            {"type": "fpa", "label": "FCA", "amount": "370.76", "units": None, "rate": None},
            {"type": "fpa", "label": "FCA", "amount": "370.76", "units": None, "rate": None},
            {"type": "fpa", "label": "Old FPA", "amount": "0", "units": None, "rate": None},
        ],
        taxes=[tax("gst", "0", "GST on FPA")],
        totals={"total_fpa": "0"},
    )
    text = answer("Q3", bill, normalize(bill))
    assert text.count("FCA: PKR 370.76") == 1
    assert "Old FPA" not in text and "Total FPA" not in text and "GST on FPA" not in text


def test_q3_with_only_zero_amounts_says_there_is_nothing_to_state() -> None:
    bill = disco(
        charges=[{"type": "fpa", "label": "FCA", "amount": "0", "units": None, "rate": None}]
    )
    assert "above 0" in answer("Q3", bill, normalize(bill))


@pytest.mark.parametrize("printed", ["0", None])
def test_q3_skips_the_reference_units_sentence_when_they_are_zero_or_missing(
    printed: str | None,
) -> None:
    bill = disco(
        totals={"total_fpa": "377.76"},
        fuel_adjustment=fuel(reference_month="2026-07", reference_units=printed, source="both"),
    )
    text = answer("Q3", bill, normalize(bill))
    assert "reference month" in text and "reference units" not in text


def test_q12_leaves_out_the_components_sentence_when_the_difference_is_zero() -> None:
    text = ask("Q12", history=rows(), current_bill="2000", payable_within_due_date="2000")
    assert "difference from the current bill" not in text and "printed component" not in text
    assert "roughly PKR 2,000" in text
    other = ask("Q12", history=rows(), current_bill="2000", payable_within_due_date="2500")
    assert "difference from the current bill is PKR 500" in other


def test_one_excluded_month_reads_it_is_and_several_read_they_are() -> None:
    one: list[str | None] = [None, *["10"] * 11]
    assert "so it is excluded" in ask("Q2", history=rows(one))
    two: list[str | None] = [None, None, *["10"] * 10]
    assert "so they are excluded" in ask("Q2", history=rows(two))


def test_pkr_shows_two_places_units_and_percentages_one_and_printed_digits_are_kept() -> None:
    assert answers.pkr(Decimal("10.5")) == "PKR 10.50"
    assert answers.pkr(Decimal("7.00")) == "PKR 7.00" and answers.pkr(Decimal(7)) == "PKR 7"
    assert answers.number(Decimal("3.7076")) == "3.7076"
    assert answers.computed_units(Decimal("6.5")) == "6.5 units"
    assert answers.percent(Decimal("10")) == "10.0%"


def test_q4_tier_without_a_printed_surcharge_has_no_differs_note() -> None:
    from datetime import date

    from schemas import LateTier

    tier = LateTier(
        window="after",
        date_from=date(2026, 9, 26),
        date_to=None,
        percent=None,
        payable=Decimal("8257"),
        surcharge=None,
    )
    line = answers._later_line(tier, Decimal("7621"))
    assert line is not None and "surcharge PKR 636" in line and "differs" not in line


def test_q4_zero_payable_means_no_late_surcharge() -> None:
    tiers = [tier("after", date_from="2026-10-21", payable="0")]
    text = ask("Q4", late_tiers=tiers, due_date="2026-10-05", payable_within_due_date="0")
    assert text == "No late payment surcharge applies, because the payable amounts are not above 0."
    only_tiers = ask("Q4", late_tiers=tiers, due_date="2026-10-05", payable_within_due_date=None)
    assert "not above 0" in only_tiers


def test_q4_negative_payable_is_a_credit_with_nothing_to_pay() -> None:
    tiers = [tier("until", date_to="2026-10-08", surcharge="0", payable="0")]
    text = ask("Q4", late_tiers=tiers, due_date="2026-10-05", payable_within_due_date="-54770")
    assert text == (
        "This bill is in credit by PKR 54,770; there is nothing to pay, so no late surcharge "
        "applies."
    )
    assert "-" not in text


def test_q4_a_tier_with_only_an_end_date_reads_up_to_that_date() -> None:
    tiers = [tier("between", date_to="2026-10-14", surcharge="176", payable="1176")]
    text = ask("Q4", late_tiers=tiers, **DUE)
    assert "up to 14 October 2026: pay PKR 1,176 (surcharge PKR 176)" in text
    assert "legible" not in text
