"""Step 2: read questions from a Word file, a text file or pasted text.

Handles the two layouts PICT/SPPU papers use:
- paragraphs: "Q1. a) Define a process. [2]" or "1) ... (6 Marks)"
- tables:     Q.No | Question | Marks | CO | BL  (any column order)
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import Optional

# "Q1", "Q.1", "Q 1)", "1.", "1)", "a)", "(a)", "i)", "Q1 a)" at the start of a line
_START = re.compile(
    r"""^\s*(?:
        (?P<q>Q\.?\s*(?P<qnum>\d{1,2}))[\s.):-]*(?:\(?[a-hA-H]\)|[a-hA-H][.)])?
      | (?P<num>\d{1,2})\s*[.)]
      | \(?(?P<sub>[a-hA-H]|i{1,3}|iv|v|vi{0,3})\)
      | (?P<sub2>[a-hA-H])\.(?=\s)
    )\s*""",
    re.VERBOSE,
)
# [6], (6), [6M], (6 Marks), 6 marks, [06]  at the end of the question
_MARKS = re.compile(
    r"""[\[(]\s*(?P<a>\d{1,2})\s*(?:m|marks?)?\s*[\])]\s*$
      | (?P<b>\d{1,2})\s*(?:m|marks)\s*\.?\s*$""",
    re.VERBOSE | re.IGNORECASE,
)
# trailing CO / BL tags some papers print, e.g. "CO3 L4" or "[CO2][BL3]"
_TAGS = re.compile(r"(?:[\[(]?\s*(?:CO\s*\d|B?L\s*\d)\s*[\])]?\s*)+$", re.IGNORECASE)
_SKIP = re.compile(
    r"^(instructions?|note|time|max(imum)?\s*marks|total\s*marks|seat\s*no|"
    r"attempt|answer\s+any|solve\s+any|all\s+questions|figures\s+to\s+the\s+right|"
    r"neat\s+diagrams|assume\s+suitable|use\s+of\s+(calculator|logarithm)|\[\s*\d+\s*\]\s*$)",
    re.IGNORECASE,
)
_OR = re.compile(r"^\s*(or|\(or\)|-+\s*or\s*-+)\s*$", re.IGNORECASE)


@dataclass
class ParsedQuestion:
    text: str
    marks: Optional[int]
    number: Optional[int] = None  # the "Q3" number, when printed


def _clean(text: str) -> tuple[str, Optional[int]]:
    text = re.sub(r"\s+", " ", text).strip()
    text = _TAGS.sub("", text).strip()
    marks = None
    m = _MARKS.search(text)
    if m:
        marks = int(m.group("a") or m.group("b"))
        text = text[: m.start()].strip()
    text = _TAGS.sub("", text).strip(" -–:")
    return text, marks


def parse_text(raw: str) -> list[ParsedQuestion]:
    out: list[ParsedQuestion] = []
    current: list[str] = []
    current_num: Optional[int] = None
    last_q: Optional[int] = None

    def flush():
        nonlocal current
        if current:
            text, marks = _clean(" ".join(current))
            if len(text) >= 8:
                out.append(ParsedQuestion(text, marks, current_num))
        current = []

    # Questions pasted on one line ("... [2] Q2. ...") still start on their own line.
    raw = re.sub(r"[ \t]+(?=Q\.?\s*\d{1,2}\s*[.):])", "\n", raw)
    for line in raw.splitlines():
        line = line.strip()
        if not line or _OR.match(line):
            flush()
            continue
        m = _START.match(line)
        if m:
            flush()
            if m.group("qnum"):
                last_q = int(m.group("qnum"))
            elif m.group("num"):
                last_q = int(m.group("num"))
            current_num = last_q
            rest = line[m.end():].strip()
            if rest:
                current.append(rest)
            continue
        if not current and _SKIP.match(line):
            continue
        if current:
            current.append(line)
        elif out or last_q is not None:
            current.append(line)  # wrapped text right after a bare "Q1"
    flush()

    if not out:  # no numbering at all: one question per non-empty line
        for line in raw.splitlines():
            if line.strip() and not _SKIP.match(line.strip()):
                text, marks = _clean(line)
                if len(text) >= 8:
                    out.append(ParsedQuestion(text, marks))
    return out


def _parse_tables(doc) -> list[ParsedQuestion]:
    out: list[ParsedQuestion] = []
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            # merged cells repeat; keep order but drop duplicates
            seen, uniq = set(), []
            for c in cells:
                if c not in seen:
                    seen.add(c)
                    uniq.append(c)
            if not uniq:
                continue
            text = max(uniq, key=len)
            if len(text) < 15 or text.lower().startswith(("question", "q. no", "q.no")):
                continue
            # A number before the question text is its Q number; after it, the marks.
            marks = None
            number = None
            pos = uniq.index(text)
            for i, c in enumerate(uniq):
                if i == pos:
                    continue
                q = re.fullmatch(r"Q\.?\s*(\d{1,2})\s*\(?[a-h]?\)?", c, re.IGNORECASE)
                if q:
                    number = int(q.group(1))
                elif re.fullmatch(r"\d{1,2}", c):
                    if i < pos and number is None:
                        number = int(c)
                    elif i > pos and marks is None:
                        marks = int(c)
            clean, inline = _clean(text)
            out.append(ParsedQuestion(clean, marks or inline, number))
    return out


def parse_docx(data: bytes) -> list[ParsedQuestion]:
    from docx import Document

    doc = Document(io.BytesIO(data))
    from_tables = _parse_tables(doc)
    paragraphs = "\n".join(p.text for p in doc.paragraphs)
    from_text = parse_text(paragraphs)
    return from_tables if len(from_tables) > len(from_text) else from_text


def parse_upload(filename: str, data: bytes) -> list[ParsedQuestion]:
    name = filename.lower()
    if name.endswith(".docx"):
        return parse_docx(data)
    if name.endswith((".txt", ".md")):
        return parse_text(data.decode("utf-8", errors="replace"))
    raise ValueError("Upload a .docx, .txt or .md file, or paste the questions.")
