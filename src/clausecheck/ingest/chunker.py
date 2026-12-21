"""Cut the policy text into clauses. Each clause = one rule, with an ID we can cite.

How the ID works: D.I.18 means
    D  = section D (Exclusions)
    I  = part I inside that section (Standard exclusions)
    18 = rule number 18 (Maternity)
Every heading also gets its own chunk, ending in ".title" (e.g. "D.title").

The tricky part: the PDF numbers things in two ways.
    "4." alone on a line, then a title on the next line  → a real clause
    "2. In case of admission..." inside the text          → usually a small point INSIDE a clause
Our rules:
    1. A number only starts a new clause if it is the next number (after 3 comes 4).
       Lists inside a clause that start again at "1." just stay in that clause.
    2. A "2. some text" line only counts as a new clause if no "2." alone on a line comes later.
       If it does come later, this one is just a point inside the current clause.
"""

import math
import re
from dataclasses import dataclass

from clausecheck.ingest.pdf import Line

# Patterns for the different kinds of lines (the text after # shows an example line)
SECTION = re.compile(r"^([A-Z])\.\s+(.+)$")  # "D. EXCLUSIONS"
ANNEXURE = re.compile(r"^ANNEXURE\s*-?\s*([A-Z])\b")  # "ANNEXURE A" or "ANNEXURE - B"
SUBSECTION = re.compile(r"^(I{1,3}|IV|V|VI{0,3})\.\s*(.*)$")  # "II." or "II. SPECIFIC DEFINITIONS:"
LIST_HEADING = re.compile(r"^List\s+(I{1,3}|IV|V)\s*[-–]")  # "List II - Items ..."
BARE_NUMBER = re.compile(r"^(\d+)\.$")  # "4." with nothing else on the line
BARE_ROMAN = re.compile(r"^(I{1,3}|IV|V|VI{0,3})\.$")  # "II." with nothing else on the line
INLINE_NUMBER = re.compile(r"^(\d+)\.\s+\S")  # "10. Breach of law ..." (number + text)
LIST_IDS = {"I": "L1", "II": "L2", "III": "L3", "IV": "L4", "V": "L5"}  # "List II" → "L2"


@dataclass
class Clause:
    clause_id: str  # e.g. "D.I.18"
    title: str  # e.g. "Maternity Expenses (Code - Excl18):"
    page_start: int  # page where the clause starts
    page_end: int  # page where it ends (can be later if it runs onto the next page)
    text: str  # the full text of the clause


def _heading(line: str) -> tuple[str, str] | None:
    """Is this line a heading? Returns ("section", "D"), ("sub", "I") or None if not a heading.
    The order of the checks matters, so don't reorder them."""
    if m := ANNEXURE.match(line):
        return "section", f"ANNEX-{m.group(1)}"
    if m := LIST_HEADING.match(line):
        return "sub", LIST_IDS[m.group(1)]
    # A real part heading is "II." alone, or "II." + CAPITAL LETTERS.
    # "I. Bronchial Thermoplasty" is small letters → just an item in a list, not a heading.
    if (m := SUBSECTION.match(line)) and (not m.group(2) or m.group(2).isupper()):
        return "sub", m.group(1)
    # A section heading is a letter + CAPITAL LETTERS, like "D. EXCLUSIONS"
    if (m := SECTION.match(line)) and m.group(2).isupper():
        return "section", m.group(1)
    return None


def _next_bare_numbers(lines: list[Line]) -> list[float]:
    """For every line, find the next "N." that sits alone on a line, in the same part.
    Example: in part D.I, for the line "10. Breach of law", the next alone-number is 13.
    If there is none, we use infinity (math.inf)."""
    result = [math.inf] * len(lines)
    upcoming = math.inf
    # Go through the lines from the END to the START,
    # so at each line we already know which alone-number comes after it.
    for i in range(len(lines) - 1, -1, -1):
        result[i] = upcoming
        line = lines[i][1]
        if _heading(line):
            upcoming = math.inf  # a new part starts here, so forget numbers from the next part
        elif m := BARE_NUMBER.match(line):
            upcoming = int(m.group(1))
    return result


def split_into_clauses(lines: list[Line]) -> list[Clause]:
    next_bare = _next_bare_numbers(lines)
    clauses: list[Clause] = []
    section, sub = "0", ""  # where we are now, e.g. section "D", part "I"
    last: int | None = None  # number of the last clause in this part (None = no clause yet)
    current: Clause | None = None  # the clause we are adding text to right now

    def prefix() -> str:
        # start of the ID: "D.I." (section + part), or just "D." if there is no part
        return f"{section}.{sub}." if sub else f"{section}."

    def add(clause_id: str, title: str, page: int, text: str) -> Clause:
        # make a new clause and add it to the list
        clause = Clause(clause_id, title[:100], page, page, text)
        clauses.append(clause)
        return clause

    for i, (page, line) in enumerate(lines):
        # 1) Heading line → remember the new section/part, start counting again
        if heading := _heading(line):
            kind, value = heading
            if kind == "section":
                section, sub = value, ""
            else:
                sub = value
            last = None
            # for a heading like "II." alone, the real name is on the next line
            bare_roman = BARE_ROMAN.match(line) and i + 1 < len(lines)
            title = lines[i + 1][1] if bare_roman else line
            current = add(f"{prefix()}title", title, page, line)
            continue

        # 2) Does this line start with a number? (alone like "4.", or with text like "4. ...")
        bare = BARE_NUMBER.match(line)
        inline = INLINE_NUMBER.match(line)
        number = int((bare or inline).group(1)) if (bare or inline) else None

        # Rule 1: it must be the next number (or the first number in this part)
        is_next = number is not None and (last is None or number == last + 1)
        # Rule 2: a "number + text" line only counts if the same number doesn't come later alone
        starts_clause = is_next and (bare is not None or number < next_bare[i])

        if starts_clause:
            # 3) New clause
            last = number
            # title = the next line for "4." alone, or this line's own text for "4. text"
            title_source = lines[i + 1][1] if bare and i + 1 < len(lines) else line
            title = re.sub(r"^\d+\.\s*", "", title_source)  # remove the "4. " from the front
            current = add(f"{prefix()}{number}", title, page, line)
        elif current:
            # 4) Normal line → add it to the clause we are in
            current.text += " " + line
            current.page_end = page
        else:
            # 5) Text before the first heading (the cover page)
            current = add("0.intro", line, page, line)

    return clauses
