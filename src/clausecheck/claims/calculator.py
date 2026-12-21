"""Payable amount for a hospital claim: plain Python maths, never the LLM.

The numbers are from the Arogya Sanjeevani (Go Digit) wording, and every step cites its clause.
Order: room/ICU caps → proportional deduction → item rules → procedure cap → sum insured → co-pay.
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

ItemCategory = Literal["pharmacy", "implants", "diagnostics", "ambulance", "non_payable", "other"]
NOT_PROPORTIONAL = {"pharmacy", "implants", "diagnostics"}  # C.I.1 note 2 (a)-(c)


def D(x) -> Decimal:
    return Decimal(str(x))  # via str, so 0.1 stays exactly 0.1


def money(x) -> Decimal:
    return D(x).quantize(Decimal("0.01"), ROUND_HALF_UP)


@dataclass(frozen=True)
class PolicyTerms:
    sum_insured: Decimal
    room_pct: Decimal = D("0.02")  # C.I.1: 2% of SI per day ...
    room_cap: Decimal = D(5000)  # ... max Rs.5,000
    icu_pct: Decimal = D("0.05")  # C.I.1: 5% of SI per day ...
    icu_cap: Decimal = D(10000)  # ... max Rs.10,000
    ambulance_cap: Decimal = D(2000)  # C.I.1: per hospitalisation
    cataract_pct: Decimal = D("0.25")  # C.I.3: 25% of SI or Rs.40,000, lower, per eye
    cataract_cap: Decimal = D(40000)
    modern_pct: Decimal = D("0.50")  # C.I.6: modern treatments up to 50% of SI
    copay_pct: Decimal = D("0.05")  # E.II.27: 5% co-pay on every claim


@dataclass
class Item:
    name: str
    category: ItemCategory
    amount: Decimal


@dataclass
class Bill:
    room_days: int = 0
    room_rate: Decimal = D(0)  # charged per day
    icu_days: int = 0
    icu_rate: Decimal = D(0)
    items: list[Item] = field(default_factory=list)
    procedure: Literal["cataract", "modern_treatment"] | None = None
    eyes: int = 1  # cataract only
    differential_billing: bool = True  # C.I.1 note 3: False → no proportional deduction


@dataclass
class Step:
    what: str
    amount: Decimal  # amount after this step (or the line amount)
    clause_id: str


@dataclass
class Payout:
    claimed: Decimal
    payable: Decimal
    steps: list[Step]


def calculate(bill: Bill, terms: PolicyTerms, si_left: Decimal | None = None) -> Payout:
    """si_left: sum insured still unused this policy year (default: all of it)."""
    si = D(terms.sum_insured)
    steps: list[Step] = []

    def step(what: str, amount, clause_id: str) -> Decimal:
        steps.append(Step(what, money(amount), clause_id))
        return money(amount)

    # 1) room and ICU: pay up to the per-day limit
    room_limit = min(terms.room_pct * si, terms.room_cap)
    icu_limit = min(terms.icu_pct * si, terms.icu_cap)
    total = D(0)
    stays = [
        ("Room", bill.room_days, D(bill.room_rate), room_limit),
        ("ICU", bill.icu_days, D(bill.icu_rate), icu_limit),
    ]
    for name, days, rate, limit in stays:
        if days:
            total += step(
                f"{name}: {days} days x min(Rs.{rate} charged, Rs.{money(limit)} limit)",
                days * min(rate, limit),
                "C.I.1",
            )

    # 2) a dearer room than allowed → most other expenses paid in the same ratio
    ratios = [limit / rate for _, days, rate, limit in stays if days and rate > limit]
    ratio = min(ratios, default=D(1)) if bill.differential_billing else D(1)

    # 3) bill items
    for item in bill.items:
        amount = D(item.amount)
        if item.category == "non_payable":
            total += step(f"{item.name}: not payable", 0, "ANNEX-A")
        elif item.category == "ambulance":
            total += step(
                f"{item.name}: max Rs.{terms.ambulance_cap}",
                min(amount, terms.ambulance_cap),
                "C.I.1",
            )
        elif item.category in NOT_PROPORTIONAL or ratio == 1:
            total += step(f"{item.name}: paid in full", amount, "C.I.1")
        else:
            total += step(f"{item.name}: x {ratio:.4f} (room above limit)", amount * ratio, "C.I.1")

    # 4) procedure sub-limits
    if bill.procedure == "cataract":
        cap = min(terms.cataract_pct * si, terms.cataract_cap) * bill.eyes
        if total > cap:
            total = step(f"Cataract limit: Rs.{money(cap)} for {bill.eyes} eye(s)", cap, "C.I.3")
    elif bill.procedure == "modern_treatment":
        cap = terms.modern_pct * si
        if total > cap:
            total = step(f"Modern treatment limit: 50% of SI = Rs.{money(cap)}", cap, "C.I.6")

    # 5) never more than the sum insured left this year
    limit = si if si_left is None else D(si_left)
    if total > limit:
        total = step(f"Capped at sum insured left: Rs.{money(limit)}", limit, "A.title")

    # 6) co-payment comes off the admissible amount, last
    copay = total * terms.copay_pct
    payable = step(
        f"Co-payment {terms.copay_pct * 100:.0f}%: minus Rs.{money(copay)}",
        total - copay,
        "E.II.27",
    )

    claimed = bill.room_days * D(bill.room_rate) + bill.icu_days * D(bill.icu_rate)
    claimed += sum((D(i.amount) for i in bill.items), D(0))
    return Payout(claimed=money(claimed), payable=payable, steps=steps)
