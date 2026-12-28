"""Reading and writing ordinary (Unicode) documents.

A document is a list of Blocks: headings, paragraphs, list items and page breaks. In the
program a Unicode document is edited as plain text with a light Markdown mark-up, so the
structure survives editing:  "# Heading", "## Heading 2", "- list item", and a line with
only "\\f" or "---page---" for a page break.

What Enter means depends on where the text comes from (the paragraphs argument):
  "enter"  plain text and text typed here: a new line in the same paragraph, at the margin; a blank
           line starts a new paragraph
  "line"   Word and RTF documents: every line is a paragraph, as in Word; a line that follows one with
           two spaces at its end is a line break inside the paragraph (Shift+Enter in Word)
  "blank"  lines are joined until a blank line

Opened: .txt .md .markdown .rtf .docx .odt .html .htm .xhtml .epub
Saved:  .txt .md .rtf .docx
"""
from __future__ import annotations

import html
import html.parser
import io
import posixpath
import re
import urllib.parse
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

OPEN_EXTENSIONS = [".txt", ".md", ".markdown", ".rtf", ".docx", ".odt", ".html", ".htm", ".xhtml", ".epub"]
SAVE_EXTENSIONS = [".txt", ".md", ".rtf", ".docx"]
PAGE_BREAK_MARK = "---page---"
LINE_BREAK = "  "        # two spaces at the end of a line, as in Markdown


@dataclass
class Block:
    kind: str            # heading, para, line (a new line inside the paragraph before it), item, page
    text: str = ""
    level: int = 0       # heading level 1-6; list nesting 0-

    def __repr__(self):
        return f"Block({self.kind!r}, {self.text!r}, {self.level})"


class DocumentError(RuntimeError):
    pass


# ----------------------------------------------------------------------
# blocks <-> the editing text
# ----------------------------------------------------------------------
def blocks_to_text(blocks: list[Block], paragraphs: str = "enter") -> str:
    lines = []
    for i, b in enumerate(blocks):
        if b.kind == "line" and paragraphs == "line" and lines:
            lines[-1] += LINE_BREAK
        elif b.kind == "para" and paragraphs != "line" and i and blocks[i - 1].kind in ("para", "line"):
            lines.append("")
        if b.kind == "heading":
            lines.append("#" * max(1, min(6, b.level)) + " " + b.text)
        elif b.kind == "item":
            lines.append("  " * b.level + "- " + b.text)
        elif b.kind == "page":
            lines.append(PAGE_BREAK_MARK)
        elif b.kind == "blank":
            lines.append("")
        else:
            lines.append(b.text)
    return "\n".join(lines)


_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_ITEM = re.compile(r"^(\s*)(?:[-*+•]\s+(.*)|(\d{1,3}[.)]\s+.*))$")       # a number stays in the text of the item
_MD_INLINE = [
    (re.compile(r"!\[([^\]]*)\]\([^)]*\)"), r"\1"),        # images: alt text
    (re.compile(r"\[([^\]]+)\]\([^)]*\)"), r"\1"),         # links: their text
    (re.compile(r"(\*\*|__)(.+?)\1"), r"\2"),
    (re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\w)"), r"\1"),
    (re.compile(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?!\w)"), r"\1"),
    (re.compile(r"`([^`]+)`"), r"\1"),
]


def strip_inline_markdown(text: str) -> str:
    for rx, rep in _MD_INLINE:
        text = rx.sub(rep, text)
    return text


def text_to_blocks(text: str, paragraphs: str = "enter", markdown: bool = True) -> list[Block]:
    """The editing text -> blocks.  paragraphs: what Enter means, see the top of this file."""
    blocks: list[Block] = []
    pending: list[str] = []
    in_paragraph = False         # the line before belongs to a paragraph that this line can go on with
    broken = False               # the line before ended with LINE_BREAK

    def flush():
        nonlocal in_paragraph
        in_paragraph = False
        if pending:
            blocks.append(Block("para", " ".join(s.strip() for s in pending)))
            pending.clear()

    def add_line(text_: str, after_break: bool):
        nonlocal in_paragraph
        goes_on = in_paragraph and (paragraphs == "enter" or after_break)
        blocks.append(Block("line" if goes_on else "para", text_.strip()))
        in_paragraph = True

    in_code = False
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.rstrip(" \t")
        after_break, broken = broken, raw.endswith(LINE_BREAK) and bool(line.strip())
        if line.strip(" \t") in (PAGE_BREAK_MARK, "\f"):
            flush()
            blocks.append(Block("page"))
            continue
        if "\f" in line:
            parts = line.split("\f")
            for i, part in enumerate(parts):
                if i:
                    flush()
                    blocks.append(Block("page"))
                if part.strip():
                    blocks.extend(text_to_blocks(part, paragraphs, markdown))
            continue
        if markdown and line.strip().startswith("```"):
            in_code = not in_code
            continue
        if not line.strip():
            flush()
            continue
        if markdown and not in_code:
            m = _HEADING.match(line)
            if m:
                flush()
                blocks.append(Block("heading", strip_inline_markdown(m.group(2)), len(m.group(1))))
                continue
            m = _ITEM.match(line)
            if m:
                flush()
                level = len(m.group(1).replace("\t", "  ")) // 2
                blocks.append(Block("item", strip_inline_markdown(m.group(2) or m.group(3)), level))
                continue
            if re.match(r"^\s*>\s?", line):
                line = re.sub(r"^\s*>\s?", "", line)
            if re.match(r"^\s*\|.*\|\s*$", line):              # table row
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                    continue
                line = ", ".join(c for c in cells if c)
            line = strip_inline_markdown(line)
        if paragraphs != "blank":
            add_line(line, after_break)
        else:
            pending.append(line)
    flush()
    return blocks


# ----------------------------------------------------------------------
# opening
# ----------------------------------------------------------------------
def read_text_file(path: Path) -> str:
    data = Path(path).read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", "replace")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def open_document(path, paragraphs: str = "enter") -> list[Block]:
    """Any supported document -> blocks.  paragraphs is for the plain text files (.txt, .md)."""
    path = Path(path)
    ext = path.suffix.lower()
    try:
        if ext == ".docx":
            return read_docx(path)
        if ext == ".rtf":
            return text_to_blocks(rtf_to_text(read_text_file(path)), "line", markdown=False)
        if ext in (".html", ".htm", ".xhtml"):
            return html_to_blocks(read_text_file(path))
        if ext == ".odt":
            return read_odt(path)
        if ext == ".epub":
            return read_epub(path)
        if ext in (".md", ".markdown"):
            return text_to_blocks(read_text_file(path), paragraphs, markdown=True)
        return text_to_blocks(read_text_file(path), paragraphs, markdown=False)
    except (OSError, zipfile.BadZipFile, ET.ParseError, KeyError, ValueError) as e:
        raise DocumentError(f"{path.name} could not be read: {e}") from e


def read_docx(path: Path) -> list[Block]:
    """Word document: headings (Heading n / Title styles, outline level), lists, tables, page breaks."""
    W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
        styles = {}
        try:
            sroot = ET.fromstring(z.read("word/styles.xml"))
            for st in sroot.iter(W + "style"):
                sid = st.get(W + "styleId")
                name_el = st.find(W + "name")
                name = (name_el.get(W + "val") if name_el is not None else sid) or ""
                lvl_el = st.find(f"{W}pPr/{W}outlineLvl")
                lvl = int(lvl_el.get(W + "val")) + 1 if lvl_el is not None else 0
                styles[sid] = (name.lower(), lvl)
        except KeyError:
            pass
    body = root.find(W + "body")
    blocks: list[Block] = []

    numbering = _DocxNumbers(path, W)

    def para_text(p) -> str:
        """The text of a paragraph: \n for a line break, \f for a page break."""
        parts = []

        def walk_runs(parent):
            for el in parent:
                tag = el.tag
                if tag == W + "t":
                    parts.append(el.text or "")
                elif tag == W + "tab":
                    parts.append("\t")
                elif tag == W + "noBreakHyphen":
                    parts.append("-")
                elif tag in (W + "br", W + "cr"):
                    kind = el.get(W + "type")
                    parts.append("\f" if kind == "page" else " " if kind == "column" else "\n")
                elif not tag.endswith("}Fallback") and tag != W + "pPr":    # Fallback repeats a text box
                    walk_runs(el)

        walk_runs(p)
        return "".join(parts)

    def add_para(p):
        text = para_text(p)
        ppr = p.find(W + "pPr")
        sid, lvl, is_list, number = "", 0, False, ""
        if ppr is not None:
            ps = ppr.find(W + "pStyle")
            if ps is not None:
                sid = ps.get(W + "val") or ""
            ol = ppr.find(W + "outlineLvl")
            if ol is not None:
                lvl = int(ol.get(W + "val")) + 1
            num = ppr.find(W + "numPr")
            if num is not None:
                is_list = True
                il = num.find(W + "ilvl")
                list_level = int(il.get(W + "val")) if il is not None else 0
                nid = num.find(W + "numId")
                nid = nid.get(W + "val") if nid is not None else ""
                is_list = nid != "0"                       # 0 takes the number of the style away
                if is_list and text.strip():
                    number = numbering.next(nid, list_level)
            before = ppr.find(W + "pageBreakBefore")
            if before is not None and before.get(W + "val") not in ("0", "false") and blocks:
                blocks.append(Block("page"))
        name, slvl = styles.get(sid, (sid.lower(), 0))
        m = re.match(r"heading\s*(\d)", name)
        if m:
            lvl = int(m.group(1))
        elif name == "title":
            lvl = 1
        elif slvl and not lvl:
            lvl = slvl
        if "list" in name and not is_list:
            is_list, list_level = True, 0
        kind, level = ("heading", lvl) if lvl and lvl <= 6 else ("item", list_level) if is_list else ("para", 0)
        for i, part in enumerate(text.split("\f")):
            if i:
                blocks.append(Block("page"))
            _add_with_breaks(blocks, kind, part, level, number)
            number = "" if part.strip() else number

    def walk(parent):
        for el in parent:
            if el.tag == W + "p":
                add_para(el)
            elif el.tag == W + "tbl":
                for tr in el.iter(W + "tr"):
                    cells = []
                    for tc in tr.findall(W + "tc"):
                        cells.append(" ".join(" ".join(para_text(p).split()) for p in tc.iter(W + "p")).strip())
                    row = ", ".join(c for c in cells if c)
                    if row:
                        blocks.append(Block("para", row))
            elif el.tag == W + "sdt":
                content = el.find(W + "sdtContent")
                if content is not None:
                    walk(content)

    if body is not None:
        walk(body)
    return blocks


def _add_with_breaks(blocks: list[Block], kind: str, text: str, level: int = 0, number: str = "") -> None:
    """A paragraph, heading or list item whose text can hold line breaks (\\n).  In a paragraph each one starts a
    new line; a heading and an item stay in one piece."""
    if kind != "para":
        text = " ".join(s.strip() for s in text.split("\n") if s.strip())
        if text:
            blocks.append(Block(kind, (number + " " + text) if number else text, level))
        return
    first = True
    for s in text.split("\n"):
        if s.strip():
            blocks.append(Block("para" if first else "line", s.strip()))
        first = first and not s.strip() or not s.strip()       # an empty line inside starts a new paragraph


class _DocxNumbers:
    """The numbers of the numbered lists of a Word document, which are not in its text."""

    def __init__(self, path: Path, W: str):
        self.levels: dict = {}          # numId -> {level: (format, text, start)}
        self.count: dict = {}
        try:
            with zipfile.ZipFile(path) as z:
                root = ET.fromstring(z.read("word/numbering.xml"))
        except KeyError:
            return

        def value(el, name, default):
            child = el.find(W + name)
            return child.get(W + "val", default) if child is not None else default

        def read_level(lv):
            return (value(lv, "numFmt", "decimal"), value(lv, "lvlText", ""), int(value(lv, "start", "1") or 1))

        abstract = {a.get(W + "abstractNumId"): {int(lv.get(W + "ilvl", "0")): read_level(lv) for lv in a.findall(W + "lvl")}
                    for a in root.findall(W + "abstractNum")}
        for num in root.findall(W + "num"):
            levels = dict(abstract.get(value(num, "abstractNumId", ""), {}))
            for over in num.findall(W + "lvlOverride"):
                i = int(over.get(W + "ilvl", "0"))
                fmt, text, start = levels.get(i, ("decimal", f"%{i + 1}.", 1))
                levels[i] = (fmt, text, int(value(over, "startOverride", str(start))))
            self.levels[num.get(W + "numId")] = levels

    def next(self, num_id: str, level: int) -> str:
        """The number of the next paragraph of the list ("2.", "b)"), or "" for a bullet."""
        levels = self.levels.get(num_id)
        if not levels or level not in levels:
            return ""
        count = self.count.setdefault(num_id, {})
        count[level] = count.get(level, levels[level][2] - 1) + 1
        for deeper in [k for k in count if k > level]:
            del count[deeper]
        fmt, text, _start = levels[level]
        if fmt in ("bullet", "none"):
            return ""

        def part(m):
            i = int(m.group(1)) - 1
            f, _t, start = levels.get(i, ("decimal", "", 1))
            return _count_as(count.get(i, start), "decimal" if i != level and f == "bullet" else f)
        return re.sub(r"%(\d)", part, text).strip()


def _count_as(n: int, fmt: str) -> str:
    if fmt in ("lowerLetter", "upperLetter") and n > 0:
        s = chr(ord("a") + (n - 1) % 26) * ((n - 1) // 26 + 1)
        return s if fmt == "lowerLetter" else s.upper()
    if fmt in ("lowerRoman", "upperRoman") and 0 < n < 4000:
        s = ""
        for v, r in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"), (40, "xl"),
                     (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
            s += r * (n // v)
            n %= v
        return s if fmt == "lowerRoman" else s.upper()
    return str(n)


def read_odt(path: Path) -> list[Block]:
    T = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("content.xml"))

    def text_of(el) -> str:
        parts = [el.text or ""]
        for child in el:
            if child.tag == T + "s":
                parts.append(" " * int(child.get(T + "c", "1")))
            elif child.tag == T + "line-break":
                parts.append("\n")
            elif child.tag == T + "tab":
                parts.append(" ")
            else:
                parts.append(text_of(child))
            parts.append(child.tail or "")
        return "".join(parts)

    blocks: list[Block] = []

    def walk(el, list_level=-1):
        for child in el:
            if child.tag == T + "h":
                _add_with_breaks(blocks, "heading", text_of(child), int(child.get(T + "outline-level", "1")))
            elif child.tag == T + "p":
                _add_with_breaks(blocks, "item" if list_level >= 0 else "para", text_of(child), max(0, list_level))
            elif child.tag == T + "list":
                walk(child, list_level + 1)
            else:
                walk(child, list_level)

    walk(root)
    return blocks


class _HtmlBlocks(html.parser.HTMLParser):
    BLOCK = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "br", "blockquote",
             "section", "article", "dd", "dt", "pre", "td", "th", "title"} - {"br"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks: list[Block] = []
        self.buf: list[str] = []
        self.kind = ("para", 0)
        self.skip = 0
        self.list_depth = -1
        self.counters: list[int | None] = []       # one for each open list: the last number, None for bullets
        self.item_open = False
        self.row: list[str] | None = None

    def _flush(self):
        # "\0" stands for a <br>
        text = "\n".join(re.sub(r"\s+", " ", s).strip() for s in "".join(self.buf).split("\0"))
        self.buf = []
        if not text.strip():
            return
        if self.row is not None:
            self.row.append(" ".join(text.split()))
            return
        kind, level = self.kind
        number = ""
        if kind == "item" and self.counters and self.counters[-1] is not None and self.item_open:
            number = f"{self.counters[-1]}."
        self.item_open = False
        _add_with_breaks(self.blocks, kind, text, level, number)

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.skip += 1
            return
        if tag == "br":
            self.buf.append("\0")
            return
        if tag in ("ul", "ol"):
            self._flush()
            self.list_depth += 1
            start = dict(attrs).get("start") or "1"
            self.counters.append(int(start) - 1 if tag == "ol" and start.isdigit() else 0 if tag == "ol" else None)
        if tag == "tr":
            self._flush()
            self.row = []
            return
        if tag in self.BLOCK:
            self._flush()
            if tag[0] == "h" and tag[1:].isdigit():
                self.kind = ("heading", int(tag[1]))
            elif tag == "li":
                self.kind = ("item", max(0, self.list_depth))
                self.item_open = True
                if self.counters and self.counters[-1] is not None:
                    self.counters[-1] += 1
            elif not (tag in ("p", "div") and self.item_open):   # <li><p>text</p></li> stays an item
                self.kind = ("para", 0)
        if tag == "img":
            alt = dict(attrs).get("alt")
            if alt:
                self.buf.append(alt)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.skip = max(0, self.skip - 1)
            return
        if tag in ("td", "th"):
            self._flush()
            return
        if tag == "tr":
            self._flush()
            if self.row:
                self.blocks.append(Block("para", ", ".join(self.row)))
            self.row = None
            return
        if tag in self.BLOCK:
            self._flush()
            self.kind = ("para", 0)
        if tag in ("ul", "ol"):
            self._flush()
            self.list_depth = max(-1, self.list_depth - 1)
            if self.counters:
                self.counters.pop()

    def handle_data(self, data):
        if not self.skip:
            self.buf.append(data)

    def close(self):
        super().close()
        self._flush()


def html_to_blocks(text: str) -> list[Block]:
    p = _HtmlBlocks()
    p.feed(text)
    p.close()
    return p.blocks


def read_epub(path: Path) -> list[Block]:
    """EPUB: the documents of the spine in reading order."""
    with zipfile.ZipFile(path) as z:
        container = ET.fromstring(z.read("META-INF/container.xml"))
        rootfile = next(el.get("full-path") for el in container.iter() if el.tag.endswith("rootfile"))
        opf = ET.fromstring(z.read(rootfile))
        base = rootfile.rsplit("/", 1)[0] + "/" if "/" in rootfile else ""
        items = {el.get("id"): el.get("href") for el in opf.iter() if el.tag.endswith("item")}
        blocks: list[Block] = []
        for ref in (el for el in opf.iter() if el.tag.endswith("itemref")):
            href = items.get(ref.get("idref"))
            if not href:
                continue
            try:
                name = posixpath.normpath(base + urllib.parse.unquote(href.split("#")[0]))
                data = z.read(name).decode("utf-8", "replace")
            except KeyError:
                continue
            part = html_to_blocks(data)
            if part and blocks:
                blocks.append(Block("page"))
            blocks.extend(part)
    return blocks


# ----------------------------------------------------------------------
# RTF
# ----------------------------------------------------------------------
_RTF_SKIP = {"fonttbl", "colortbl", "stylesheet", "info", "pict", "header", "footer", "headerl",
             "headerr", "footerl", "footerr", "headerf", "footerf", "xmlnstbl", "listtable",
             "listoverridetable", "rsidtbl", "generator", "themedata", "colorschememapping",
             "latentstyles", "datastore", "fldinst", "object", "filetbl", "revtbl", "pgdsctbl"}
_RTF_QUOTES = {"lquote": "\u2018", "rquote": "\u2019", "ldblquote": "\u201c", "rdblquote": "\u201d"}
_RTF_TOKEN = re.compile(r"\\([a-zA-Z]+)(-?\d+)? ?|\\'([0-9a-fA-F]{2})|\\([^a-zA-Z])|([{}])|[\r\n]+|([^\\{}\r\n]+)")


def rtf_to_text(rtf: str) -> str:
    """RTF -> plain text: paragraphs, tabs, Unicode (\\uN) and code page (\\'xx) characters,
    page breaks (\\page) as form feeds."""
    out: list[str] = []
    stack: list[tuple[bool, int, str]] = []
    skip = False
    uc = 1
    pending_skip = 0
    codepage = "cp1252"
    star = False
    for m in _RTF_TOKEN.finditer(rtf):
        word, arg, hexch, sym, brace, text = m.groups()
        if brace == "{":
            stack.append((skip, uc, codepage))
            star = False
            continue
        if brace == "}":
            if stack:
                skip, uc, codepage = stack.pop()
            continue
        if pending_skip and (hexch or text or sym):
            if text:
                n = min(pending_skip, len(text))
                text = text[n:]
                pending_skip -= n
                if not text:
                    continue
            else:
                pending_skip -= 1
                continue
        if sym:
            if sym == "*":
                star = True
                skip = True if star else skip
            elif not skip:
                if sym == "~":
                    out.append("\u00a0")
                elif sym == "_":
                    out.append("-")
                elif sym in "\\{}":
                    out.append(sym)
                elif sym == "\n" or sym == "\r":
                    out.append("\n")
            continue
        if word:
            if word in _RTF_SKIP:
                skip = True
                continue
            if skip:
                continue
            if word == "ansicpg" and arg:
                codepage = f"cp{arg}"
            elif word in ("par", "sect"):
                out.append("\n")
            elif word == "line":
                out.append(LINE_BREAK + "\n")
            elif word == "page":
                out.append("\n\f\n")
            elif word == "tab":
                out.append("\t")
            elif word == "cell":
                out.append(", ")
            elif word == "row":
                out.append("\n")
            elif word == "uc":
                uc = int(arg or 1)
            elif word == "u":
                n = int(arg or 0)
                if n < 0:
                    n += 65536
                out.append(chr(n))
                pending_skip = uc
            elif word in ("emdash",):
                out.append("\u2014")
            elif word in ("endash",):
                out.append("\u2013")
            elif word in _RTF_QUOTES:
                out.append(_RTF_QUOTES[word])
            elif word == "bullet":
                out.append("\u2022")
            continue
        if hexch and not skip:
            try:
                out.append(bytes([int(hexch, 16)]).decode(codepage, "replace"))
            except LookupError:
                out.append(bytes([int(hexch, 16)]).decode("cp1252", "replace"))
            continue
        if text and not skip:
            out.append(text)
    result = "".join(out).encode("utf-16", "surrogatepass").decode("utf-16")   # pairs of \\u
    result = re.sub(r"(, )+\n", "\n", result)
    return result.strip("\n") + "\n"


def _rtf_escape(text: str) -> str:
    out = []
    for ch in text:
        o = ord(ch)
        if ch in "\\{}":
            out.append("\\" + ch)
        elif ch == "\t":
            out.append("\\tab ")
        elif o < 128:
            out.append(ch)
        elif o > 0xFFFF:
            for unit in ch.encode("utf-16-le").hex(" ", 2).split():
                v = int.from_bytes(bytes.fromhex(unit), "little")
                out.append(f"\\u{v - 65536 if v > 32767 else v}?")
        else:
            out.append(f"\\u{o - 65536 if o > 32767 else o}?")
    return "".join(out)


# ----------------------------------------------------------------------
# saving
# ----------------------------------------------------------------------
def save_document(path, text: str, paragraphs: str = "enter") -> None:
    """Save the editing text as .txt (UTF-8), .md, .rtf or .docx."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext in (".txt", ".md", ".markdown", ""):
        data = text.replace("\r\n", "\n")
        if ext == ".txt":
            data = data.replace("\n", "\r\n")
        _atomic_write(path, data.encode("utf-8"))
        return
    blocks = text_to_blocks(text, paragraphs, markdown=True)
    if ext == ".rtf":
        parts = [r"{\rtf1\ansi\ansicpg1252\deff0\uc1{\fonttbl{\f0\fnil Nirmala UI;}}\f0\fs24 "]
        sizes = {1: 36, 2: 32, 3: 28}
        for b in blocks:
            if b.kind == "line" and parts[-1].endswith("\\par}\n"):
                parts[-1] = parts[-1][:-len("\\par}\n")] + f"\\line {_rtf_escape(b.text)}\\par}}\n"
            elif b.kind == "page":
                parts.append("\\page\n")
            elif b.kind == "heading":
                parts.append(f"{{\\pard\\outlinelevel{b.level - 1}\\b\\fs{sizes.get(b.level, 26)} {_rtf_escape(b.text)}\\par}}\n")
            elif b.kind == "item":
                bullet = "" if _NUMBERED.match(b.text) else "\\bullet\\tab "
                parts.append(f"{{\\pard\\li{360 * (b.level + 1)}\\fi-360 {bullet}{_rtf_escape(b.text)}\\par}}\n")
            else:
                parts.append(f"{{\\pard {_rtf_escape(b.text)}\\par}}\n")
        parts.append("}")
        _atomic_write(path, "".join(parts).encode("ascii"))
        return
    if ext == ".docx":
        import docx
        from docx.enum.text import WD_BREAK
        d = docx.Document()
        last = None
        for b in blocks:
            if b.kind == "line" and last is not None:
                run = last.add_run()
                run.add_break()
                run.add_text(b.text)
            elif b.kind == "page":
                d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            elif b.kind == "heading":
                d.add_heading(b.text, level=min(b.level, 9))
            elif b.kind == "item":
                style = "List" if _NUMBERED.match(b.text) else "List Bullet"
                style += "" if b.level == 0 else f" {min(b.level + 1, 3)}"
                d.add_paragraph(b.text, style=style)
            else:
                last = d.add_paragraph(b.text)
                continue
            last = last if b.kind == "line" else None
        buf = io.BytesIO()
        d.save(buf)
        _atomic_write(path, buf.getvalue())
        return
    raise DocumentError(f"{ext} files cannot be saved; use .txt, .md, .rtf or .docx")


_NUMBERED = re.compile(r"\w{1,5}[.)]\s")          # an item that has its number in its text


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    import os
    os.replace(tmp, path)


def html_escape(s: str) -> str:
    return html.escape(s, quote=True)
