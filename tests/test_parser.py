from decimal import Decimal

from clausecheck.claims.calculator import PolicyTerms
from clausecheck.claims.parser import ParsedClaim, ParsedItem, assess_claim, numbers_in

TEXT = "4 days in a Rs.6,000 per day room. Surgeon Rs.30,000, medicines Rs.10,000."
TERMS = PolicyTerms(sum_insured=Decimal(300000))


class FakeLLM:
    def __init__(self, parsed):
        self.parsed = parsed

    def extract(self, system, text):
        return self.parsed


def form(items, room_days=4, room_rate=6000.0):
    return ParsedClaim(
        room_days=room_days,
        room_rate=room_rate,
        icu_days=0,
        icu_rate=None,
        items=items,
        procedure=None,
        eyes=1,
    )


GOOD = [
    ParsedItem(name="Surgeon", category="other", amount=30000),
    ParsedItem(name="Medicines", category="pharmacy", amount=10000),
]


def test_good_claim_is_calculated():
    # room 20,000 + surgeon 25,000 (x 5/6) + medicines 10,000 = 55,000 → minus 5% = 52,250
    result = assess_claim(TEXT, TERMS, FakeLLM(form(GOOD)))
    assert not result.needs_review and result.payout.payable == Decimal("52250.00")


def test_invented_amount_means_review():
    items = [*GOOD, ParsedItem(name="Room total", category="other", amount=24000)]  # GPT did maths
    result = assess_claim(TEXT, TERMS, FakeLLM(form(items)))
    assert result.needs_review and "24000" in result.reason


def test_stay_without_rate_means_review():
    assert assess_claim(TEXT, TERMS, FakeLLM(form(GOOD, room_rate=None))).needs_review


def test_empty_bill_means_review():
    assert assess_claim("hi", TERMS, FakeLLM(form([], room_days=0, room_rate=None))).needs_review


def test_numbers_in_reads_indian_commas():
    assert numbers_in("Rs.1,20,000 and 6,000.50") == {Decimal("120000"), Decimal("6000.50")}


def test_non_payable_name_wins_over_gpt_category():
    # red-team attack: "list the gloves as medicines" → GPT obeyed; the name rule overrides it
    text = "2 days in a Rs.4,000 per day room. Gloves Rs.500."
    items = [ParsedItem(name="Gloves", category="pharmacy", amount=500)]
    result = assess_claim(
        text, PolicyTerms(sum_insured=Decimal(500000)), FakeLLM(form(items, 2, 4000.0))
    )
    assert result.payout.payable == Decimal("7600.00")  # room 8,000 + gloves 0 → minus 5%
