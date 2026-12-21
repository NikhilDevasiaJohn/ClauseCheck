from pathlib import Path

import pytest

from clausecheck.ingest import load_clauses, split_into_clauses


def ids(clauses):
    return [c.clause_id for c in clauses]


def by_id(clauses):
    return {c.clause_id: c for c in clauses}


def test_section_and_subsection_ids():
    lines = [(1, "B. DEFINITIONS"), (1, "I."), (1, "1. Accident means ..."), (1, "2. Any One ...")]
    assert ids(split_into_clauses(lines)) == ["B.title", "B.I.title", "B.I.1", "B.I.2"]


def test_inner_list_restarting_at_1_stays_in_clause():
    lines = [
        (1, "D. EXCLUSIONS"),
        (1, "I."),
        (1, "1. Rule one"),
        (1, "2. Rule two"),
        (1, "1. inner point"),
        (1, "2. inner point"),
        (1, "3. Rule three"),
    ]
    clauses = by_id(split_into_clauses(lines))
    assert "1. inner point" in clauses["D.I.2"].text
    assert "D.I.3" in clauses


def test_bare_number_headings_with_inline_sub_points():
    # C.I layout: bare "1." + title, inline "2." is a sub-point, the real clause 2 is the bare "2."
    lines = [
        (6, "C. BENEFITS COVERED"),
        (6, "I."),
        (6, "1."),
        (6, "Hospitalization"),
        (6, "2. In case of admission to a room above the limits ..."),
        (6, "3. Proportionate deductions ..."),
        (6, "2."),
        (6, "AYUSH Treatment"),
        (6, "3."),
        (6, "Cataract Treatment"),
    ]
    clauses = by_id(split_into_clauses(lines))
    assert clauses["C.I.1"].title == "Hospitalization"
    assert "In case of admission" in clauses["C.I.1"].text
    assert clauses["C.I.2"].title == "AYUSH Treatment"
    assert clauses["C.I.3"].title == "Cataract Treatment"


def test_inline_number_filling_a_gap_between_bare_numbers():
    # D.I layout: bare 9, inline 10-12, bare 13
    lines = [
        (10, "D. EXCLUSIONS"),
        (10, "I."),
        (10, "9."),
        (10, "Adventure sports"),
        (10, "10. Breach of law"),
        (10, "11. Excluded providers"),
        (10, "12. Alcoholism"),
        (10, "13."),
        (10, "Health hydros"),
    ]
    assert ids(split_into_clauses(lines))[2:] == ["D.I.9", "D.I.10", "D.I.11", "D.I.12", "D.I.13"]


def test_numbering_can_start_above_1():
    lines = [
        (5, "B. DEFINITIONS"),
        (5, "II. SPECIFIC DEFINITIONS:"),
        (5, "43. Age means ..."),
        (5, "44. Family means ..."),
    ]
    assert ids(split_into_clauses(lines))[-2:] == ["B.II.43", "B.II.44"]


def test_roman_list_item_is_not_a_subsection():
    lines = [
        (7, "C. BENEFITS"),
        (7, "I."),
        (7, "6. Procedures:"),
        (7, "H. Stereotactic"),
        (7, "I. Bronchial Thermoplasty"),
        (7, "7. Next clause"),
    ]
    clauses = split_into_clauses(lines)
    assert ids(clauses) == ["C.title", "C.I.title", "C.I.6", "C.I.7"]
    assert "Bronchial Thermoplasty" in by_id(clauses)["C.I.6"].text


def test_annexure_lists():
    lines = [
        (20, "ANNEXURE A"),
        (20, "List I – Optional Items"),
        (20, "1."),
        (20, "BABY FOOD (Not Payable)"),
        (20, "2."),
        (20, "LAUNDRY (Not Payable)"),
    ]
    clauses = by_id(split_into_clauses(lines))
    assert clauses["ANNEX-A.L1.2"].title == "LAUNDRY (Not Payable)"


def test_clause_spanning_pages():
    lines = [(8, "D. EXCLUSIONS"), (8, "I."), (8, "1. Pre-existing ..."), (9, "continued text")]
    clause = by_id(split_into_clauses(lines))["D.I.1"]
    assert (clause.page_start, clause.page_end) == (8, 9)


# --- real policy (skipped when the PDF isn't downloaded, e.g. in CI) ---
PDF = Path(__file__).resolve().parents[1] / "data/raw/arogya_sanjeevani_godigit.pdf"


@pytest.mark.skipif(not PDF.exists(), reason="policy PDF not downloaded")
def test_real_policy_chunking():
    clauses = load_clauses(PDF)
    found = by_id(clauses)
    assert len(ids(clauses)) == len(set(ids(clauses))), "duplicate clause IDs"
    assert found["C.I.3"].title.startswith("Cataract")
    assert found["D.I.18"].title.startswith("Maternity")  # each exclusion is its own clause
    assert found["D.I.8"].title.startswith("Cosmetic")
    assert "Rs.40,000" in found["C.I.3"].text
