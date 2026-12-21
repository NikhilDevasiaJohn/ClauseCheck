"""Split policy lines into clause-level chunks with citable IDs like "D.I.18".

ID = section letter . sub-section roman numeral . clause number, e.g. D.I.18 = section D
(Exclusions), sub-section I (Standard exclusions), clause 18 (Maternity). Headings get ".title".

Numbering rules (learned from the policy layout):
- A numbered line starts a clause only if it is the NEXT number (last + 1). Inner lists that
  restart at "1." stay inside the current clause.
- Some sub-sections write top-level clauses as a bare "4." line followed by a title line. There,
  an inline "10. Breach of law ..." only counts if it fills a gap before the next bare number;
  otherwise it is a sub-point ("2. In case of admission ..." inside clause 1, before bare "2.").
"""

import math
import re
from dataclasses import dataclass

from clausecheck.ingest.pdf import Line

SECTION = re.compile(r"^([A-Z])\.\s+(.+)$")  # "D. EXCLUSIONS"
ANNEXURE = re.compile(r"^ANNEXURE\s*-?\s*([A-Z])\b")  # "ANNEXURE A", "ANNEXURE - B"
SUBSECTION = re.compile(r"^(I{1,3}|IV|V|VI{0,3})\.\s*(.*)$")  # "II." or "II. SPECIFIC DEFINITIONS:"
LIST_HEADING = re.compile(r"^List\s+(I{1,3}|IV|V)\s*[-–]")  # "List II - Items ..."
BARE_NUMBER = re.compile(r"^(\d+)\.$")  # "4." alone on a line
BARE_ROMAN = re.compile(r"^(I{1,3}|IV|V|VI{0,3})\.$")  # "II." alone on a line
INLINE_NUMBER = re.compile(r"^(\d+)\.\s+\S")  # "10. Breach of law ..."
LIST_IDS = {"I": "L1", "II": "L2", "III": "L3", "IV": "L4", "V": "L5"}


@dataclass
class Clause:
    clause_id: str
    title: str
    page_start: int
    page_end: int
    text: str


def _heading(line: str) -> tuple[str, str] | None:
    """Return ("section", id), ("sub", id) or None. Checked in this order on purpose."""
    if m := ANNEXURE.match(line):
        return "section", f"ANNEX-{m.group(1)}"
    if m := LIST_HEADING.match(line):
        return "sub", LIST_IDS[m.group(1)]
    # sub-section = bare "II." or roman + UPPERCASE text; "I. Bronchial Thermoplasty" is a list item
    if (m := SUBSECTION.match(line)) and (not m.group(2) or m.group(2).isupper()):
        return "sub", m.group(1)
    if (m := SECTION.match(line)) and m.group(2).isupper():
        return "section", m.group(1)
    return None


def _next_bare_numbers(lines: list[Line]) -> list[float]:
    """For each line: the first bare-number value AFTER it in the same sub-section (inf if none)."""
    result = [math.inf] * len(lines)
    upcoming = math.inf
    for i in range(len(lines) - 1, -1, -1):  # walk backwards so we always know what comes next
        result[i] = upcoming
        line = lines[i][1]
        if _heading(line):
            upcoming = math.inf  # a new sub-section starts here; don't look past it
        elif m := BARE_NUMBER.match(line):
            upcoming = int(m.group(1))
    return result


def split_into_clauses(lines: list[Line]) -> list[Clause]:
    next_bare = _next_bare_numbers(lines)
    clauses: list[Clause] = []
    section, sub = "0", ""
    last: int | None = None  # last clause number in this sub-section (None = none yet)
    current: Clause | None = None

    def prefix() -> str:
        return f"{section}.{sub}." if sub else f"{section}."

    def add(clause_id: str, title: str, page: int, text: str) -> Clause:
        clause = Clause(clause_id, title[:100], page, page, text)
        clauses.append(clause)
        return clause

    for i, (page, line) in enumerate(lines):
        if heading := _heading(line):
            kind, value = heading
            if kind == "section":
                section, sub = value, ""
            else:
                sub = value
            last = None
            bare_roman = BARE_ROMAN.match(line) and i + 1 < len(lines)
            title = lines[i + 1][1] if bare_roman else line  # bare "II." → name is on the next line
            current = add(f"{prefix()}title", title, page, line)
            continue

        bare = BARE_NUMBER.match(line)
        inline = INLINE_NUMBER.match(line)
        number = int((bare or inline).group(1)) if (bare or inline) else None
        is_next = number is not None and (last is None or number == last + 1)
        # an inline number only counts if no bare heading with that number is coming up
        starts_clause = is_next and (bare is not None or number < next_bare[i])

        if starts_clause:
            last = number
            title_source = lines[i + 1][1] if bare and i + 1 < len(lines) else line
            title = re.sub(r"^\d+\.\s*", "", title_source)
            current = add(f"{prefix()}{number}", title, page, line)
        elif current:
            current.text += " " + line
            current.page_end = page
        else:
            current = add("0.intro", line, page, line)

    return clauses
