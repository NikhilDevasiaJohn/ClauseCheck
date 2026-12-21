"""Every expected number here was worked out by hand from the policy rules."""

from decimal import Decimal

from clausecheck.claims import Bill, Item, PolicyTerms, calculate


def test_room_above_limit_cuts_other_expenses_in_proportion():
    # SI 3L → room limit min(6,000, 5,000) = 5,000; charged 6,000 → ratio 5/6
    bill = Bill(
        room_days=4,
        room_rate=6000,
        items=[
            Item("Surgeon fees", "other", 30000),  # x 5/6 = 25,000
            Item("Medicines", "pharmacy", 10000),  # not cut
            Item("Scans", "diagnostics", 5000),  # not cut
            Item("Ambulance", "ambulance", 3000),  # capped at 2,000
            Item("Gloves", "non_payable", 500),  # 0
        ],
    )
    result = calculate(bill, PolicyTerms(sum_insured=300000))
    # 20,000 + 25,000 + 10,000 + 5,000 + 2,000 = 62,000; minus 5% co-pay 3,100
    assert result.claimed == Decimal("72500.00")
    assert result.payable == Decimal("58900.00")
    assert result.steps[-1].clause_id == "E.II.27"


def test_within_limits_only_copay_applies():
    bill = Bill(room_days=2, room_rate=4000, items=[Item("Surgery", "other", 20000)])
    assert calculate(bill, PolicyTerms(sum_insured=500000)).payable == Decimal("26600.00")


def test_icu_above_limit_also_triggers_proportion():
    # SI 1L → ICU limit min(5,000, 10,000) = 5,000; charged 8,000 → ratio 0.625
    bill = Bill(icu_days=2, icu_rate=8000, items=[Item("Doctor", "other", 10000)])
    # 10,000 + 6,250 = 16,250; minus 812.50
    assert calculate(bill, PolicyTerms(sum_insured=100000)).payable == Decimal("15437.50")


def test_no_differential_billing_means_no_proportional_cut():
    bill = Bill(
        room_days=1,
        room_rate=6000,
        items=[Item("Doctor", "other", 12000)],
        differential_billing=False,
    )
    # room still capped at 5,000; doctor paid in full → 17,000 - 850
    assert calculate(bill, PolicyTerms(sum_insured=300000)).payable == Decimal("16150.00")


def test_cataract_capped_per_eye():
    # SI 1L → min(25,000, 40,000) = 25,000 per eye
    bill = Bill(items=[Item("Cataract surgery", "other", 60000)], procedure="cataract")
    result = calculate(bill, PolicyTerms(sum_insured=100000))
    assert result.payable == Decimal("23750.00")
    assert any(s.clause_id == "C.I.3" for s in result.steps)


def test_modern_treatment_capped_at_half_sum_insured():
    bill = Bill(items=[Item("Robotic surgery", "other", 80000)], procedure="modern_treatment")
    assert calculate(bill, PolicyTerms(sum_insured=100000)).payable == Decimal("47500.00")


def test_never_pays_more_than_sum_insured_left():
    bill = Bill(items=[Item("Surgery", "other", 50000)])
    result = calculate(bill, PolicyTerms(sum_insured=300000), si_left=10000)
    assert result.payable == Decimal("9500.00")


def test_decimal_maths_has_no_float_errors():
    bill = Bill(items=[Item("Tablets", "pharmacy", "0.10"), Item("Syrup", "pharmacy", "0.20")])
    result = calculate(bill, PolicyTerms(sum_insured=100000))
    assert result.claimed == Decimal("0.30")  # with floats this would be 0.30000000000000004
