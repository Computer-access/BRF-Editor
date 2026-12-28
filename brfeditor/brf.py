"""BRF files: reading, page layout of translated documents, and writing BRF, PEF and Unicode
braille.

A BRF (Braille Ready Format) file is North American Braille ASCII, one line of braille per
line, CR LF line ends and a form feed after each page.  Duxbury DBT opens it as a braille
file and embosses it page for page, so the layout made here (cells per line, lines per page,
page numbers) is exactly what comes out of the embosser.
"""
from __future__ import annotations

import datetime
import html
import logging
import os
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from . import brl
from .config import APP_NAME, PAGE_DEFAULTS
from .documents import Block

BLANK = brl.BLANK
log = logging.getLogger(__name__)

EXPORT_FORMATS = [
    # key, label, extension
    ("brf", "BRF - Braille Ready Format (Duxbury, embossers, notetakers)", ".brf"),
    ("brl", "BRL - braille ASCII with the .brl extension", ".brl"),
    ("unicode", "Unicode braille text (⠃⠗⠇), UTF-8", ".txt"),
    ("pef", "PEF - Portable Embosser Format (XML)", ".pef"),
]
FORMAT_EXT = {k: ext for k, _, ext in EXPORT_FORMATS}


@dataclass
class BrfDocument:
    """Pages of braille lines; each line is Unicode braille (U+2800..) so all views share one form."""
    pages: list[list[str]] = field(default_factory=lambda: [[]])

    @property
    def line_count(self) -> int:
        return sum(len(p) for p in self.pages)

    def is_empty(self) -> bool:
        return not any(any(l.strip(BLANK + " ") for l in p) for p in self.pages)

    def all_lines(self) -> list[str]:
        return [l for p in self.pages for l in p]


# ----------------------------------------------------------------------
# reading and writing BRF
# ----------------------------------------------------------------------
def parse_brf(text: str) -> BrfDocument:
    """BRF text (braille ASCII or Unicode braille) -> pages of Unicode braille lines."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    raw_pages = text.split("\f")
    if len(raw_pages) > 1 and not raw_pages[-1].strip("\n"):
        raw_pages.pop()                              # the form feed after the last page
    pages = []
    for i, rp in enumerate(raw_pages):
        if i > 0 and rp.startswith("\n"):
            rp = rp[1:]                              # "\f\n" between pages
        lines = rp.split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        pages.append([to_cells(l.rstrip()) for l in lines])
    return BrfDocument(pages or [[]])


def read_brf(path) -> BrfDocument:
    """A BRF or BRL file, Unicode braille text (.txt) or a PEF file."""
    if Path(path).suffix.lower() == ".pef":
        return read_pef(path)
    data = Path(path).read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = data.decode("utf-16")
    elif data.startswith(b"\xef\xbb\xbf"):
        text = data[3:].decode("utf-8", "replace")
    else:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
    return parse_brf(text)


def read_pef(path) -> BrfDocument:
    """Pages and rows of a PEF file (all volumes and sections, one after another)."""
    import xml.etree.ElementTree as ET
    try:
        root = ET.parse(str(path)).getroot()
    except ET.ParseError as e:
        raise ValueError(f"This is not a valid PEF file: {e}") from None
    pages = []
    for el in root.iter():
        if el.tag.rsplit("}", 1)[-1] == "page":
            rows = [(r.text or "") for r in el if r.tag.rsplit("}", 1)[-1] == "row"]
            pages.append([to_cells(r) for r in rows])
    return BrfDocument(pages or [[]])


def looks_like_braille(text: str) -> bool:
    """True when most letters of the text are Unicode braille cells (a braille .txt file)."""
    sample = [c for c in text[:4000] if not c.isspace()]
    if not sample:
        return False
    return sum(1 for c in sample if brl.is_unicode_braille(c)) > len(sample) / 2


def _typed_text(line: str) -> list[tuple[bool, str]]:
    """A typed line in parts: (text of the language, part).  The brackets, marks and digits that belong to the
    text are read with it and not as Braille ASCII: the words that hold a letter of the language go whole, and
    the line goes whole when it has no word of Braille ASCII letters or of braille cells."""
    words = re.split(r"([ \t]+)", line)

    def is_text(w):
        return has_text_to_translate(w) and not re.search(r"[A-Za-z`@$\u2800-\u28ff]", w)

    def is_neutral(w):                       # 50% - 2026
        return not re.search(r"[A-Za-z\u2800-\u28ff]", w) and not has_text_to_translate(w)

    whole = all(is_text(w) or is_neutral(w) for w in words)
    parts: list[tuple[bool, str]] = []
    for w in words:
        text = is_text(w) or whole and bool(w.strip())
        if parts and (parts[-1][0] == text or not w.strip()):
            parts[-1] = (parts[-1][0], parts[-1][1] + w)
        else:
            parts.append((text, w))
    return parts


def to_cells(line: str, translate=None) -> str:
    """A line typed or read in a braille view -> Unicode braille.  Braille ASCII and Unicode
    braille stay as they are and a tab is a blank cell.  Text of another script (Kannada typed on
    a Kannada keyboard, for example) is translated into braille with translate(text) when it is
    given, otherwise it becomes blank cells, so nothing that is not braille gets into a BRF file."""
    if translate is not None and has_text_to_translate(line):
        out = []
        for is_text, part in _typed_text(line):
            cells = None
            if is_text:
                core = part.strip(" \t")
                try:
                    cells = translate(core)
                except Exception:                       # liblouis missing or the table failed
                    log.exception("typed text was not translated")
                if cells:
                    lead = len(part) - len(part.lstrip(" \t"))
                    cells = BLANK * lead + cells + BLANK * (len(part) - lead - len(core))
            out.append(cells or _to_cells(part, translate))
        return "".join(out)
    return _to_cells(line, translate)


def _to_cells(line: str, translate=None) -> str:
    out: list[str] = []
    run: list[str] = []

    def flush():
        if not run:
            return
        text = "".join(run)
        tail = len(text) - len(text.rstrip(" "))
        text = text.rstrip(" ")
        cells = ""
        if translate is not None and text:
            try:
                cells = translate(text)
            except Exception:                       # liblouis missing or the table failed
                cells = ""
        out.append(cells or BLANK * len(text))
        out.append(BLANK * tail)
        run.clear()

    for i, ch in enumerate(line):
        o = ord(ch)
        if 0x2800 <= o <= 0x28FF:
            flush()
            out.append(chr(0x2800 + ((o - 0x2800) & 0x3F)) if o > 0x283F else ch)
        elif ch == " " and run:
            run.append(ch)                          # a space between words of the other script
        elif ch == "\t":
            flush()
            out.append(BLANK)
        elif 0x20 <= o < 0x7F:
            flush()
            out.append(brl.ascii_to_unicode(ch).replace(" ", BLANK))
        elif o < 0x20:
            flush()
        else:
            run.append(ch)
    flush()
    return "".join(out)


def has_text_to_translate(line: str) -> bool:
    """True when a typed line holds characters that are neither braille nor ASCII."""
    return any(ord(c) >= 0x7F and not 0x2800 <= ord(c) <= 0x28FF for c in line)


def check_layout(doc: BrfDocument, page: dict | None = None) -> list[str]:
    """Problems that make an embosser or Duxbury page differ from the file: lines longer than a
    braille line and pages with more lines than a braille page.  Each problem is one sentence."""
    page = dict(PAGE_DEFAULTS, **(page or {}))
    width, height = page["cells_per_line"], page["lines_per_page"]
    problems = []
    long_lines = [(pi + 1, li + 1, len(l.rstrip(BLANK + " ")))
                  for pi, p in enumerate(doc.pages) for li, l in enumerate(p) if len(l.rstrip(BLANK + " ")) > width]
    long_pages = [(pi + 1, len(p)) for pi, p in enumerate(doc.pages) if len(p) > height]
    if long_lines:
        pg, ln, n = long_lines[0]
        more = f" and {len(long_lines) - 1} more" if len(long_lines) > 1 else ""
        problems.append(f"Page {pg}, line {ln} has {n} cells; a line holds {width}{more}.")
    if long_pages:
        pg, n = long_pages[0]
        more = f" and {len(long_pages) - 1} more pages" if len(long_pages) > 1 else ""
        problems.append(f"Page {pg} has {n} lines; a page holds {height}{more}.")
    return problems


def to_brf_text(doc: BrfDocument, case: str = "lower", line_ending: str = "crlf",
                form_feed_at_end: bool = True) -> str:
    nl = "\r\n" if line_ending == "crlf" else "\n"
    out = []
    for i, page in enumerate(doc.pages):
        lines = [brl.unicode_to_ascii(to_cells(l), case).rstrip() for l in page]
        out.append(nl.join(lines) + (nl if lines else ""))
        if i < len(doc.pages) - 1 or form_feed_at_end:
            out.append("\f")
    return "".join(out)


def to_unicode_text(doc: BrfDocument) -> str:
    out = []
    for i, page in enumerate(doc.pages):
        out.append("\n".join(l.rstrip(BLANK + " ") for l in page) + "\n")
        if i < len(doc.pages) - 1:
            out.append("\f")
    return "".join(out)


def to_pef(doc: BrfDocument, title: str = "", cols: int = 40, rows: int = 25) -> str:
    rows = max(rows, max((len(p) for p in doc.pages), default=0))
    cols = max(cols, max((len(l.rstrip(BLANK)) for p in doc.pages for l in p), default=0))
    today = datetime.date.today().isoformat()
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<pef version="2008-1" xmlns="http://www.daisy.org/ns/2008/pef">',
             '<head><meta xmlns:dc="http://purl.org/dc/elements/1.1/">',
             '<dc:format>application/x-pef+xml</dc:format>',
             f'<dc:identifier>urn:uuid:{uuid.uuid4()}</dc:identifier>',
             f'<dc:title>{html.escape(title or "Untitled")}</dc:title>',
             f'<dc:date>{today}</dc:date>',
             f'<dc:publisher>{html.escape(APP_NAME)}</dc:publisher>',
             '</meta></head><body>',
             f'<volume cols="{cols}" rows="{rows}" rowgap="0" duplex="false"><section>']
    for page in doc.pages:
        parts.append("<page>")
        for line in page:
            cells = line.replace(" ", BLANK).rstrip(BLANK)
            parts.append(f"<row>{cells}</row>")
        parts.append("</page>")
    parts.append("</section></volume></body></pef>")
    return "\n".join(parts) + "\n"


def write(doc: BrfDocument, path, fmt: str | None = None, page: dict | None = None, title: str = "") -> None:
    """Save in a format chosen by fmt or by the file extension."""
    page = dict(PAGE_DEFAULTS, **(page or {}))
    path = Path(path)
    fmt = fmt or {".pef": "pef", ".txt": "unicode", ".brl": "brl"}.get(path.suffix.lower(), "brf")
    if fmt == "pef":
        data = to_pef(doc, title or path.stem, page["cells_per_line"], page["lines_per_page"]).encode("utf-8")
    elif fmt == "unicode":
        data = to_unicode_text(doc).replace("\n", "\r\n").encode("utf-8")
    else:
        data = to_brf_text(doc, page["letter_case"], page["line_ending"],
                           page["form_feed_at_end"]).encode("ascii", "replace")
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


# ----------------------------------------------------------------------
# page layout
# ----------------------------------------------------------------------
def _number_cells(n: int) -> str:
    return brl.ascii_to_unicode(brl.number_to_ascii(n, "upper"))


def wrap_cells(cells: str, width: int, first_indent: int = 0, runover_indent: int = 0) -> list[str]:
    """Wrap a paragraph of braille at blank cells; a word longer than a line is split."""
    words = [w for w in cells.split(BLANK) if w]
    lines: list[str] = []
    cur = BLANK * first_indent
    indent_now = first_indent
    for word in words:
        while True:
            sep = "" if len(cur) == indent_now else BLANK
            if len(cur) + len(sep) + len(word) <= width:
                cur += sep + word
                break
            if len(cur) > indent_now:                       # line has words: start a new line
                lines.append(cur)
                cur = BLANK * runover_indent
                indent_now = runover_indent
                continue
            room = width - len(cur)                          # word longer than the line
            if room <= 0:
                lines.append(cur)
                cur, indent_now = BLANK * runover_indent, runover_indent
                continue
            cur += word[:room]
            word = word[room:]
            lines.append(cur)
            cur, indent_now = BLANK * runover_indent, runover_indent
            if not word:
                break
    if len(cur) > indent_now or not lines:
        lines.append(cur)
    return lines


class Paginator:
    """Puts braille lines on pages with the braille page number at the bottom or top right."""

    def __init__(self, page: dict):
        self.p = dict(PAGE_DEFAULTS, **(page or {}))
        self.width = max(10, int(self.p["cells_per_line"]))
        self.height = max(3, int(self.p["lines_per_page"]))
        self.pages: list[list[str]] = []
        self.cur: list[str] = []
        self.number = int(self.p.get("first_page_number") or 1)

    def _numbered(self) -> bool:
        if self.p["page_numbers"] == "none":
            return False
        return bool(self.p["number_first_page"]) or len(self.pages) > 0

    def _number_line_room(self) -> int:
        return self.width - len(_number_cells(self.number)) - 3

    def _capacity(self) -> int:
        return self.height

    def _room_left(self) -> int:
        return self.height - len(self.cur)

    def _start_line_ok(self, line: str) -> bool:
        """Can this line go as the next line of the current page?"""
        if len(self.cur) >= self.height:
            return False
        if not self._numbered():
            return True
        idx = len(self.cur)
        num_row = self.height - 1 if self.p["page_numbers"] == "bottom" else 0
        if idx == num_row:
            return len(line.rstrip(BLANK)) <= self._number_line_room()
        return True

    def add_line(self, line: str) -> None:
        if self._numbered() and self.p["page_numbers"] == "top" and not self.cur:
            self.cur.append("")                              # the number line; filled in later
            if len(line.rstrip(BLANK)) <= self._number_line_room():
                self.cur[0] = line
                return
        while not self._start_line_ok(line):
            if len(self.cur) >= self.height:
                self.new_page()
                if self._numbered() and self.p["page_numbers"] == "top":
                    self.cur.append("")
                    if len(line.rstrip(BLANK)) <= self._number_line_room():
                        self.cur[0] = line
                        return
            else:
                self.cur.append("")                          # skip the number line
        self.cur.append(line)

    def add_blank(self) -> None:
        """A blank line, not at the top of a page and not twice."""
        if not self.cur or (len(self.cur) == 1 and self.p["page_numbers"] == "top" and not self.cur[0]):
            return
        if self.cur and not self.cur[-1].strip(BLANK):
            return
        if len(self.cur) >= self.height - 1:
            return
        self.cur.append("")

    def lines_left(self) -> int:
        return self.height - len(self.cur)

    def new_page(self) -> None:
        self._finish_page()
        self.cur = []

    def _finish_page(self) -> None:
        lines = list(self.cur)
        while lines and not lines[-1].strip(BLANK) and not (
                self._numbered() and self.p["page_numbers"] == "bottom"):
            lines.pop()
        if self._numbered():
            num = _number_cells(self.number)
            if self.p["page_numbers"] == "bottom":
                lines += [""] * (self.height - len(lines))
                row = self.height - 1
            else:
                if not lines:
                    lines = [""]
                row = 0
            text = lines[row].rstrip(BLANK)
            lines[row] = text + BLANK * (self.width - len(text) - len(num)) + num
        self.pages.append(lines)
        self.number += 1

    def finish(self) -> list[list[str]]:
        if self.cur and any(l.strip(BLANK) for l in self.cur) or not self.pages:
            self._finish_page()
        self.cur = []
        return self.pages


def layout(blocks: list[Block], translate, page: dict | None = None) -> BrfDocument:
    """Blocks -> braille pages. translate(text) gives Unicode braille for one paragraph."""
    p = dict(PAGE_DEFAULTS, **(page or {}))
    pg = Paginator(p)
    width = pg.width
    pi, ri = int(p["paragraph_indent"]), int(p["runover_indent"])
    first = True
    for b in blocks:
        if b.kind == "page":
            if p["keep_page_breaks"] and pg.cur and any(l.strip(BLANK) for l in pg.cur):
                pg.new_page()
            continue
        cells = translate(b.text) if b.text.strip() else ""
        if not cells.strip(BLANK):
            continue
        if b.kind == "heading":
            style = p["headings"]
            lvl = b.level
            if style == "left":
                lines = wrap_cells(cells, width, 0, 0)
            elif style == "centred" or (style == "bana" and lvl <= 1):
                lines = [_centre(l, width) for l in wrap_cells(cells, width - 6 if width > 20 else width)]
            else:
                ind = 4 if lvl == 2 else 6
                lines = wrap_cells(cells, width, ind, ind)
            if p["blank_line_around_headings"] and not first:
                pg.add_blank()
            if pg.lines_left() < len(lines) + 2 and pg.cur and any(l.strip(BLANK) for l in pg.cur):
                pg.new_page()                                 # keep a heading with its text
            for line in lines:
                pg.add_line(line)
            if p["blank_line_around_headings"] and (style == "centred" or (style == "bana" and lvl <= 1)):
                pg.add_blank()
        elif b.kind == "item":
            ind = 2 * b.level
            for line in wrap_cells(cells, width, ind, ind + 2):
                pg.add_line(line)
        elif b.kind == "line":                               # Enter inside a paragraph: a new line at the margin
            for line in wrap_cells(cells, width, 0, ri):
                pg.add_line(line)
        else:
            if p["blank_line_between_paragraphs"] and not first:
                pg.add_blank()
            for line in wrap_cells(cells, width, pi, ri):
                pg.add_line(line)
        first = False
    return BrfDocument(pg.finish())


def _centre(line: str, width: int) -> str:
    text = line.strip(BLANK)
    pad = max(0, (width - len(text)) // 2)
    return BLANK * pad + text


PAGE_NUMBER_RX = re.compile("\u2800{3,}\u283c[\u2801\u2803\u2809\u2819\u2811\u280b\u281b\u2813\u280a\u281a]+$")


def paragraphs(doc: BrfDocument) -> list[Block]:
    """Braille paragraphs of a laid-out BRF file: braille page numbers at the end of the first
    or last line of a page are removed; a new paragraph starts at an indented line or after a
    blank line; a line indented 8 cells or more stands alone (a centred heading).  A line that ends
    although the next word had room on it was ended with Enter: what follows is a "line" block."""
    paras: list[Block] = []
    cur: list[str] = []
    kind = "para"
    room = 0                     # cells that were free after the last line
    width = max((len(l.replace(" ", BLANK).rstrip(BLANK)) for p in doc.pages for l in p), default=0)

    def flush(next_kind="para"):
        nonlocal kind
        if cur:
            paras.append(Block(kind, BLANK.join(cur)))
            cur.clear()
        kind = next_kind

    for page_lines in doc.pages:
        n = len(page_lines)
        for i, line in enumerate(page_lines):
            line = line.replace(" ", BLANK)
            full = width
            if i in (0, n - 1):
                without = PAGE_NUMBER_RX.sub("", line)
                if without != line and not without.strip(BLANK):
                    continue                           # a line with only the page number
                if without != line:
                    full -= len(line[len(without):].lstrip(BLANK)) + 3        # the number and the blanks before it
                line = without
            stripped = line.strip(BLANK)
            if not stripped:
                flush()
                continue
            lead = len(line) - len(line.lstrip(BLANK))
            if lead > 0:
                flush()
            if lead >= 8:
                paras.append(Block("heading", stripped, 1))
                continue
            if cur and len(stripped.split(BLANK, 1)[0]) + 1 <= room:
                flush("line")
            cur.append(stripped)
            room = full - len(line.rstrip(BLANK))
    flush()
    return paras


def reflow(doc: BrfDocument, page: dict | None = None) -> BrfDocument:
    """Lay an existing BRF out again with other page settings (see paragraphs())."""
    return layout(paragraphs(doc), lambda cells: cells, page)
