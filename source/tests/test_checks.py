"""Arithmetic check tests (SPEC §13.3). Printed values below come from the SPEC's
hand-verified list; everything else is invented. Checks flag, never change values."""

from __future__ import annotations

from typing import Any

import pytest
from factories import charge, fuel, hist, make_bill, reg, tax, tier
from test_normalize import KE_NAMES, disco_rows

from checks import CheckResult, run_checks
from normalize import normalize
from schemas import ExtractedBill


def results(bill: ExtractedBill) -> dict[str, CheckResult]:
    return {r.id: r for r in run_checks(bill, normalize(bill))}


def status(bill: ExtractedBill, check_id: str) -> str:
    return results(bill)[check_id].status


ALL_IDS = [
    "C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8",
    "N1", "N2", "N3", "L1", "L2", "K1", "K2", "K3", "K4", "K5",
]  # fmt: skip


def test_every_check_id_is_reported_once_in_spec_order() -> None:
    for provider in ("IESCO", "LESCO", "KE"):
        assert [r.id for r in run_checks(make_bill(provider), normalize(make_bill(provider)))] == (
            ALL_IDS
        )


def test_an_empty_bill_flags_only_the_missing_history() -> None:
    out = results(make_bill("IESCO"))
    assert {k for k, r in out.items() if r.status == "flag"} == {"C7"}
    assert all(out[k].status == "n/a" for k in ALL_IDS if k != "C7")


def test_layout_specific_checks_are_not_applicable_elsewhere() -> None:
    out = results(
        make_bill(
            "IESCO", totals={"total_electricity_charges": "1", "net_electricity_charges": "1"}
        )
    )
    assert [out[k].status != "n/a" for k in ("N1", "N2", "N3")] == [True, False, False]
    assert all(out[k].status == "n/a" for k in ("L1", "L2", "K1", "K2", "K3", "K4", "K5"))
    ke = results(
        make_bill(
            "KE", total_charges="10", late_tiers=[tier("after", percent="5", surcharge="0.5")]
        )
    )
    assert ke["K4"].status != "n/a" and ke["N1"].status == "n/a" and ke["L1"].status == "n/a"


# IESCO_0003 (new template), SPEC §13.3: 1243 + 234 = 1477; + 172 = 1649; +62 = 1711; +124 = 1773
IESCO_0003: dict[str, Any] = {
    "totals": {
        "total_electricity_charges": "1243",
        "net_electricity_charges": "1243",
        "taxes_combined": "234",
        "total_fpa": "172",
        "grand_total": "1649",
        "net_pct": "84.2",
        "taxes_pct": "15.8",
    },
    "current_bill": "1477",
    "arrears": "0",
    "payable_within_due_date": "1649",
    "payable_after_due_date": "1773",
    "late_tiers": [
        tier("between", surcharge="62", payable="1711"),
        tier("after", surcharge="124", payable="1773"),
    ],
}


def test_iesco_0003_values_pass_every_applicable_check() -> None:
    out = results(make_bill("IESCO", **IESCO_0003))
    for check in ("C1", "C2", "N1", "N2", "N3"):
        assert out[check].status == "pass", out[check].detail


def test_c1_c2_flag_a_wrong_tier_or_after_amount() -> None:
    wrong = IESCO_0003 | {"payable_after_due_date": "1700"}
    assert status(make_bill("IESCO", **wrong), "C2") == "flag"
    tiers = [tier("after", surcharge="124", payable="1800")]
    assert status(make_bill("IESCO", **(IESCO_0003 | {"late_tiers": tiers})), "C1") == "flag"


def test_n_checks_flag_inconsistent_totals() -> None:
    bad = {**IESCO_0003["totals"], "net_electricity_charges": "1200", "grand_total": "1700"}
    out = results(make_bill("IESCO", **(IESCO_0003 | {"totals": bad})))
    assert [out[k].status for k in ("N1", "N2", "N3")] == ["flag", "flag", "flag"]
    assert "1243 != 1200" in out["N1"].detail


def test_n1_treats_a_negatively_printed_subsidy_by_magnitude() -> None:
    totals = {
        "total_electricity_charges": "1500",
        "subsidies": "-200",
        "net_electricity_charges": "1300",
    }
    assert status(make_bill("IESCO", totals=totals), "N1") == "pass"


def test_c3_single_register_arithmetic() -> None:
    ok = make_bill(registers=[reg(previous="100", current="158")], units_consumed="58")
    assert status(ok, "C3") == "pass"
    assert (
        status(make_bill(registers=[reg(previous="100", current="158")], units_consumed="60"), "C3")
        == "flag"
    )
    mf = make_bill(
        registers=[reg(previous="10", current="15", multiplier="10")], units_consumed="50"
    )
    assert status(mf, "C3") == "pass"


def test_c3_is_not_applicable_to_several_registers_or_missing_readings() -> None:
    assert status(make_bill(registers=[reg(), reg()], units_consumed="5"), "C3") == "n/a"
    assert status(make_bill(registers=[reg(current="9")], units_consumed="5"), "C3") == "n/a"


def test_c4_c5_sums_and_the_one_rupee_tolerance() -> None:
    bill = make_bill(
        charges=[charge("energy", "100.40"), charge("fixed", "50")],
        total_charges="151",
        taxes=[tax("gst", "10"), tax("electricity_duty", "5")],
        total_taxes="15",
    )
    out = results(bill)
    assert out["C4"].status == "pass" and out["C5"].status == "pass"
    assert status(bill.model_copy(update={"total_charges": 153}), "C4") == "flag"
    # Taxes not itemised: nothing to sum.
    assert status(make_bill(total_taxes="15"), "C5") == "n/a"


def test_c6_date_order() -> None:
    ok = make_bill(reading_date="2026-09-01", issue_date="2026-09-05", due_date="2026-09-22")
    assert status(ok, "C6") == "pass"
    bad = make_bill(reading_date="2026-09-10", issue_date="2026-09-05", due_date="2026-09-22")
    assert status(bad, "C6") == "flag"
    assert status(make_bill(due_date="2026-09-22"), "C6") == "n/a"


def test_c7_passes_for_twelve_months_and_flags_gaps_and_empty_tables() -> None:
    assert status(make_bill(history=disco_rows()), "C7") == "pass"
    assert status(make_bill(history=disco_rows()[1:]), "C7") == "flag"
    assert status(make_bill(), "C7") == "flag"


def test_c8_flags_fuel_units_that_differ_from_history_as_on_lesco_0001() -> None:
    rows = disco_rows()  # Jul 2026 has units 11
    same = make_bill(
        history=rows, fuel_adjustment=fuel(reference_month="2026-07", reference_units="11")
    )
    zero = make_bill(
        history=rows, fuel_adjustment=fuel(reference_month="2026-07", reference_units="0")
    )
    assert status(same, "C8") == "pass"
    assert status(zero, "C8") == "flag"
    assert status(make_bill(fuel_adjustment=fuel(reference_month="2026-07")), "C8") == "n/a"


# LESCO_0008 (old layout), SPEC §13.3.
LESCO_0008: dict[str, Any] = {
    "charges": [
        charge("energy", "938.5"),
        charge("fpa", "193.60", label="Fuel Price Adjustment"),
        charge("surcharge", "38.27"),
        charge("meter_rent", "31.19"),
        charge("fixed", "400"),
    ],
    "total_charges": "1601.56",
    "taxes": [
        tax("electricity_duty", "14.54"),
        tax("gst", "256"),
        tax("gst", "35", label="GST on FPA"),
        tax("electricity_duty", "2.90", label="ED on FPA"),
    ],
    "total_taxes": "308.44",
    "payable_within_due_date": "1910",
    "fuel_adjustment": fuel(reference_month="2026-02", reference_units="136", rate="1.4235"),
    "totals": {
        "lesco_charges_total": "1601.56",
        "govt_charges_total": "308.44",
        "total_fpa": "231.50",
    },
}


def test_lesco_0008_values_pass() -> None:
    out = results(make_bill("LESCO", bill_month="2026-04", **LESCO_0008))
    for check in ("C4", "C5", "L1", "L2"):
        assert out[check].status == "pass", out[check].detail


def test_l1_l2_flag_wrong_totals() -> None:
    bad_totals = LESCO_0008["totals"] | {"govt_charges_total": "300", "total_fpa": "240"}
    out = results(make_bill("LESCO", bill_month="2026-04", **(LESCO_0008 | {"totals": bad_totals})))
    assert out["L1"].status == "flag" and out["L2"].status == "flag"
    wrong_bill = LESCO_0008 | {"current_bill": "1000"}
    assert status(make_bill("LESCO", bill_month="2026-04", **wrong_bill), "L1") == "flag"


# KESC_0002 (KE), SPEC §13.3: 6359.24 + 1261.29 = 7620.53; 5% x 6359.24 = 317.96; FCA 298 x 2.0581.
KESC_0002: dict[str, Any] = {
    "charges": [charge("fpa", "613.31", label="FCA", units="298", rate="2.0581")],
    "total_charges": "6359.24",
    "total_taxes": "1261.29",
    "current_bill": "7620.53",
    "arrears": "0",
    "payable_within_due_date": "7621",
    "payable_after_due_date": "7938.96",
    "late_tiers": [tier("between", percent="5", surcharge="317.96", payable="7938.96")],
    "totals": {"opening_balance": "100", "payments_adjustment": "-100", "previous_dues": "0"},
}


def test_kesc_0002_values_pass() -> None:
    out = results(make_bill("KE", **KESC_0002))
    for check in ("K1", "K2", "K3", "K4", "C1"):
        assert out[check].status == "pass", out[check].detail


def test_k_checks_flag_inconsistencies() -> None:
    bad = KESC_0002 | {
        "charges": [charge("fpa", "700", units="298", rate="2.0581")],
        "current_bill": "9000",
        "late_tiers": [tier("between", percent="10", surcharge="317.96")],
    }
    out = results(make_bill("KE", **bad))
    assert [out[k].status for k in ("K1", "K2", "K3", "K4")] == ["flag"] * 4


def test_k3_falls_back_to_arrears_when_previous_dues_are_not_printed() -> None:
    bill = make_bill("KE", current_bill="100", arrears="-0.41", payable_within_due_date="99.59")
    assert status(bill, "K3") == "pass"


def k3(current: str, dues: str, payable: str) -> str:
    bill = make_bill(
        "KE", current_bill=current, payable_within_due_date=payable,
        totals={"previous_dues": dues},
    )  # fmt: skip
    return status(bill, "K3")


def test_k3_accepts_zero_or_the_balance_when_a_credit_exceeds_the_charges() -> None:
    assert k3("500", "-1500", "0") == "pass"  # printed as nothing due
    assert k3("500", "-1500", "-1000") == "pass"  # printed as the credit itself
    assert k3("500", "-1500", "1000") == "flag"  # a credit is not a positive payable
    assert k3("500", "-1500", "-1200") == "flag"  # neither zero nor the balance


def test_k3_credit_rejection_boundaries_use_the_one_rupee_tolerance() -> None:
    # Around zero (balance -1000): within PKR 1 of nothing due passes, beyond it flags.
    for payable, expected in [("1", "pass"), ("-1", "pass"), ("1.01", "flag"), ("-1.01", "flag")]:
        assert k3("500", "-1500", payable) == expected, payable
    # Around the balance itself: within PKR 1 passes, beyond it flags.
    for payable, expected in [("-999", "pass"), ("-1001", "pass"), ("-998.99", "flag")]:
        assert k3("500", "-1500", payable) == expected, payable
    assert k3("500", "-1500", "-1001.01") == "flag"


def test_k3_accepts_zero_when_the_balance_is_exactly_zero() -> None:
    assert k3("500", "-500", "0") == "pass"
    assert k3("500", "-500", "1.00") == "pass"
    assert k3("500", "-500", "1.01") == "flag"
    assert k3("500", "-500", "250") == "flag"


def test_k3_keeps_the_exact_sum_with_tolerance_for_a_positive_balance() -> None:
    assert k3("500", "-100", "400") == "pass"
    assert k3("500", "-100", "400.90") == "pass"
    assert k3("500", "-100", "402") == "flag"
    assert k3("500", "-100", "0") == "flag"  # a positive balance cannot print as zero due
    assert k3("500", "-100", "-400") == "flag"


def test_k3_credit_rules_apply_to_the_arrears_fallback() -> None:
    def fallback(payable: str) -> str:
        bill = make_bill(
            "KE", current_bill="500", arrears="-1500", payable_within_due_date=payable
        )  # no printed previous dues
        return status(bill, "K3")

    assert fallback("0") == "pass"
    assert fallback("-1000") == "pass"
    assert fallback("1000") == "flag"
    assert fallback("-1200") == "flag"


def test_k3_stays_not_applicable_when_an_input_is_missing_under_a_credit() -> None:
    no_payable = make_bill("KE", current_bill="500", totals={"previous_dues": "-1500"})
    no_bill = make_bill("KE", payable_within_due_date="0", totals={"previous_dues": "-1500"})
    no_dues = make_bill("KE", current_bill="500", payable_within_due_date="0")
    for bill in (no_payable, no_bill, no_dues):
        assert status(bill, "K3") == "n/a"


def test_k5_thirteen_bars_last_bar_and_fca_units() -> None:
    bars = [hist(name, units=str(i * 10)) for i, name in enumerate(KE_NAMES)]
    base: dict[str, Any] = {"units_consumed": "120", "fuel_adjustment": fuel(
        reference_month="2026-07", reference_units="100")}  # fmt: skip
    assert status(make_bill("KE", history=bars, **base), "K5") == "pass"
    assert status(make_bill("KE", history=bars[1:], **base), "K5") == "flag"
    assert (
        status(make_bill("KE", history=bars, **(base | {"units_consumed": "130"})), "K5") == "flag"
    )
    wrong_fca = {"fuel_adjustment": fuel(reference_month="2026-07", reference_units="50")}
    assert status(make_bill("KE", history=bars, **(base | wrong_fca)), "K5") == "flag"


def test_checks_never_change_the_bill() -> None:
    bill = make_bill("KE", **(KESC_0002 | {"current_bill": "9000"}))
    before = bill.model_dump()
    run_checks(bill, normalize(bill))
    assert bill.model_dump() == before


@pytest.mark.parametrize("check_id", ALL_IDS)
def test_every_result_explains_itself(check_id: str) -> None:
    bill = make_bill("KE", **KESC_0002)
    result = results(bill)[check_id]
    assert result.status in ("pass", "flag", "n/a") and result.detail


def test_i2_n3_adds_terms_as_printed_with_blank_as_zero() -> None:
    """Implementation decision I2: a negative credit reduces the sum; blank terms add 0."""
    base = {"grand_total": "1500", "total_fpa": "172", "we_credit": "-149"}
    bill = make_bill(totals=base | {"total_electricity_charges": "1"}, current_bill="1477")
    assert status(bill, "N3") == "pass"  # 1477 + 172 - 149 = 1500
    positive = make_bill(
        totals=base | {"we_credit": "149", "total_electricity_charges": "1"}, current_bill="1477"
    )
    assert status(positive, "N3") == "flag"  # documented limitation: sign convention unverified
    assert status(make_bill(totals={"total_electricity_charges": "1"}), "N3") == "n/a"


def test_i3_l1_reports_both_comparisons_and_flags_if_either_fails() -> None:
    """Implementation decision I3: rule (a) can pass while rule (b) flags."""
    bill = make_bill(
        "LESCO",
        current_bill="1910",
        payable_within_due_date="1910",
        totals=LESCO_0008["totals"],
    )
    result = results(bill)["L1"]
    assert result.status == "flag"
    assert "LESCO + govt totals vs payable within: 1910.00 = 1910" in result.detail
    assert "bill + FPA vs within: 2141.50 != 1910" in result.detail
    only_a = make_bill("LESCO", payable_within_due_date="1910", totals=LESCO_0008["totals"])
    assert status(only_a, "L1") == "pass"


def test_i1_n1_ignores_the_sign_of_the_printed_subsidy() -> None:
    """Implementation decision I1: magnitude only, so N1 cannot detect a wrong sign."""
    for printed in ("200", "-200"):
        totals = {"total_electricity_charges": "1500", "subsidies": printed}
        assert (
            status(make_bill(totals=totals | {"net_electricity_charges": "1300"}), "N1") == "pass"
        )


def test_c1_is_not_applicable_without_an_amount_due_or_an_after_due_amount() -> None:
    tiers = [tier("after", surcharge="124", payable="1800")]
    base: dict[str, Any] = {"late_tiers": tiers, "payable_after_due_date": "1800"}
    assert status(make_bill("IESCO", **base, payable_within_due_date="1000"), "C1") == "flag"
    for within in ("0", "-5", None):  # nothing payable by the due date
        assert status(make_bill("IESCO", **base, payable_within_due_date=within), "C1") == "n/a"
    no_after: dict[str, Any] = {"late_tiers": tiers, "payable_within_due_date": "1676"}
    assert status(make_bill("IESCO", **no_after), "C1") == "n/a"  # no after-due amount printed


def test_c4_is_not_applicable_when_the_lines_or_the_total_are_missing() -> None:
    assert status(make_bill("IESCO", total_charges="100"), "C4") == "n/a"
    assert status(make_bill("IESCO", charges=[charge("energy", "100")]), "C4") == "n/a"
    ok = make_bill("IESCO", charges=[charge("energy", "100")], total_charges="100")
    assert status(ok, "C4") == "pass"
    off = make_bill("IESCO", charges=[charge("energy", "100")], total_charges="150")
    assert status(off, "C4") == "flag"
