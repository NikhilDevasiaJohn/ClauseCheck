"""Read a policy PDF into (page, line) pairs."""

from pathlib import Path

import pymupdf

Line = tuple[int, str]  # (page number starting at 1, one line of text)


def read_lines(pdf_path: str | Path, header_lines: int = 3) -> list[Line]:
    """Return every non-empty line with its page number, skipping the repeated page header."""
    lines: list[Line] = []
    with pymupdf.open(pdf_path) as doc:
        for page_index, page in enumerate(doc):
            # the first lines of every page are the same header → skip them
            body = page.get_text().split("\n")[header_lines:]
            for text in body:
                text = text.strip()
                if text:
                    lines.append((page_index + 1, text))
    return lines
