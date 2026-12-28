"""The two kinds of open document: a BRF file and a Unicode document. Each is one page of the
notebook with one multi-line text field, so the screen reader reads it as an ordinary edit field."""
from __future__ import annotations

import logging
import re
from pathlib import Path

import wx

from .. import brf, brl, documents, lou, speech
from ..sixkey import ChordEngine, WordBuffer
from ..translator import Translator
from . import ctxmenu

log = logging.getLogger(__name__)

PAGE_MARK = "§ page {}"                     # § page 2: shown where a form feed is
PAGE_MARK_RX = re.compile(r"^§ page \d+\s*$")
NAV_KEYS = {wx.WXK_UP, wx.WXK_DOWN, wx.WXK_PAGEUP, wx.WXK_PAGEDOWN, wx.WXK_HOME, wx.WXK_END,
            wx.WXK_NUMPAD_UP, wx.WXK_NUMPAD_DOWN, wx.WXK_NUMPAD_PAGEUP, wx.WXK_NUMPAD_PAGEDOWN}


def key_name(evt) -> str:
    """The character of a key event for six-key input ("F", " ", ";")."""
    code = evt.GetKeyCode()
    if code == wx.WXK_SPACE:
        return " "
    uni = evt.GetUnicodeKey()
    if uni not in (wx.WXK_NONE, 0):
        return chr(uni).upper()
    if 32 < code < 127:
        return chr(code).upper()
    return ""


EDIT_KEYS = {wx.WXK_BACK, wx.WXK_DELETE, wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER, wx.WXK_NUMPAD_DELETE}


def is_typing_key(evt) -> bool:
    """A key that would change the text: a character, space, backspace, delete or enter."""
    if evt.GetKeyCode() in EDIT_KEYS:
        return True
    k = key_name(evt)
    return bool(k) and k.isprintable()


class DocTab(wx.Panel):
    """Base: a text field, a file path, a language and page settings of its own."""
    kind = "doc"

    def __init__(self, parent, frame, path: Path | None = None):
        super().__init__(parent)
        self.frame = frame
        self.settings = frame.settings
        self.path = Path(path) if path else None
        self.language = self.settings["language"]
        self.page = self.settings.page()
        self._translator: Translator | None = None
        self.untitled_name = ""
        style = wx.TE_MULTILINE | wx.TE_RICH2 | wx.TE_NOHIDESEL | wx.HSCROLL
        self.text = wx.TextCtrl(self, style=style, name=self.label_for_reader())
        font = wx.Font(12, wx.FONTFAMILY_MODERN, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL)
        self.text.SetFont(font)
        s = wx.BoxSizer(wx.VERTICAL)
        s.Add(self.text, 1, wx.EXPAND)
        self.SetSizer(s)
        self.modified = False
        self._loading = False
        self.engine = ChordEngine()
        self.configure_sixkey()
        self.sixkey = bool(self.settings["sixkey"]["enabled_at_start"])
        self.text.Bind(wx.EVT_TEXT, self.on_text)
        self.text.Bind(wx.EVT_KEY_DOWN, self.on_key_down)
        self.text.Bind(wx.EVT_KEY_UP, self.on_key_up)
        self.text.Bind(wx.EVT_CHAR, self.on_char)
        ctxmenu.bind(self.text, frame.text_menu)
        self.text.Bind(wx.EVT_LEFT_UP, lambda e: (e.Skip(), wx.CallAfter(self.frame.update_status)))
        self._last_line = -1

    # common ---------------------------------------------------------------
    def label_for_reader(self) -> str:
        return "Braille" if self.kind == "brf" else "Document"

    def configure_sixkey(self) -> None:
        sk = self.settings["sixkey"]
        self.engine.configure(sk["keys"], sk["backspace_key"], sk["enter_key"])

    @property
    def translator(self) -> Translator:
        if self._translator is None or self._translator.lang.key != self.language \
                or self._translator.digits != self.settings["digits"]:
            self._translator = Translator(self.language, self.settings["digits"], self.settings["skip_danda_space"])
        return self._translator

    def set_language(self, key: str) -> None:
        self.language = key
        self._translator = None

    def title(self) -> str:
        name = self.path.name if self.path else (self.untitled_name or "Untitled")
        return ("*" if self.modified else "") + name

    def on_text(self, evt):
        if not self._loading and not self.modified:
            self.modified = True
            self.frame.update_titles()
        evt.Skip()

    def set_text(self, value: str) -> None:
        self._loading = True
        try:
            self.text.SetValue(value)
        finally:
            self._loading = False

    def caret_line(self) -> int:
        ok, col, line = self.text.PositionToXY(self.text.GetInsertionPoint())
        return line if ok else 0

    def caret_col(self) -> int:
        ok, col, line = self.text.PositionToXY(self.text.GetInsertionPoint())
        return col if ok else 0

    def line_text(self, n: int) -> str:
        return self.text.GetLineText(n)

    def goto_line(self, n: int) -> None:
        n = max(0, min(n, self.text.GetNumberOfLines() - 1))
        pos = self.text.XYToPosition(0, n)
        if pos >= 0:
            self.text.SetInsertionPoint(pos)
            self.text.ShowPosition(pos)
        self._last_line = n

    # six-key input --------------------------------------------------------
    def sixkey_allowed(self) -> bool:
        return self.sixkey and self.text.IsEditable()

    def on_key_down(self, evt):
        code = evt.GetKeyCode()
        if (code in NAV_KEYS or code in (wx.WXK_LEFT, wx.WXK_RIGHT)) and getattr(self, "word", None):
            self.flush_word()                       # the typed word goes where it was typed
        if self.sixkey_allowed() and not (evt.ControlDown() or evt.AltDown() or evt.CmdDown()):
            k = key_name(evt)
            if k and self.engine.key_down(k):
                return                              # swallow: the cell is entered on key up
        evt.Skip()

    def on_char(self, evt):
        if self.sixkey_allowed() and not (evt.ControlDown() or evt.AltDown()):
            k = key_name(evt)
            if k and self.engine.handles(k):
                return
        evt.Skip()

    def on_key_up(self, evt):
        if self.sixkey_allowed():
            k = key_name(evt)
            if k:
                res = self.engine.key_up(k)
                if res:
                    self.sixkey_event(*res)
                    return
        evt.Skip()
        code = evt.GetKeyCode()
        if code in NAV_KEYS or code in (wx.WXK_LEFT, wx.WXK_RIGHT):
            wx.CallAfter(self.after_move, code in NAV_KEYS)
        elif not (evt.ControlDown() or evt.AltDown()) and is_typing_key(evt):
            wx.CallAfter(self.after_typing)

    def after_typing(self) -> None:
        """Called after a key that changed the text."""
        self.frame.update_status()

    def after_move(self, line_keys: bool) -> None:
        self.frame.update_status()

    def sixkey_event(self, what: str, mask: int) -> None:
        raise NotImplementedError

    def insert(self, s: str) -> None:
        self.text.WriteText(s)

    def delete_before(self) -> str:
        pos = self.text.GetInsertionPoint()
        if pos <= 0:
            return ""
        ch = self.text.GetRange(pos - 1, pos)
        self.text.Remove(pos - 1, pos)
        return ch

    # find -----------------------------------------------------------------
    def find(self, what: str, case: bool, backwards: bool) -> bool:
        value = self.text.GetValue()
        hay, needle = (value, what) if case else (value.lower(), what.lower())
        start, end = self.text.GetSelection()
        if backwards:
            i = hay.rfind(needle, 0, start)
        else:
            i = hay.find(needle, end if end > start else self.text.GetInsertionPoint())
        if i < 0:
            return False
        self.text.SetSelection(i, i + len(what))
        self.text.ShowPosition(i)
        return True


class UnicodeTab(DocTab):
    """A Unicode document (.txt .md .docx .rtf ...). Six-key input types braille that is
    back-translated word by word into the language."""
    kind = "doc"

    def __init__(self, parent, frame, path: Path | None = None, text: str = ""):
        super().__init__(parent, frame, path)
        self.word = WordBuffer()
        self.save_as_ext = ".txt"
        self.paragraphs = ""                          # what Enter means: "" is the setting for plain text
        if path:
            ext = Path(path).suffix.lower()
            if ext in (".txt", ".md", ".markdown"):
                body = documents.read_text_file(path)
            else:
                if ext in (".rtf", ".docx"):
                    self.paragraphs = "line"          # as in Word: every line is a paragraph
                body = documents.blocks_to_text(documents.open_document(path), self.paragraphs or "enter")
            self.set_text(body)
            if ext in documents.SAVE_EXTENSIONS and ext not in (".rtf", ".docx"):
                self.save_as_ext = ext
            elif ext in (".rtf", ".docx"):
                self.save_as_ext = ext
            else:
                self.path = None                      # html, epub...: saved as a new file
                self.untitled_name = Path(path).stem + ".txt"
        else:
            self.set_text(text)
        self.text.SetInsertionPoint(0)

    def sixkey_event(self, what, mask):
        if what == "cell":
            self.word.add(mask)
            if self.settings["speak_typed_cells"]:
                speech.speak(brl.describe_cell(chr(0x2800 + mask)))
            self.frame.update_status()
            return
        if what == "backspace":
            if self.word.backspace():
                speech.speak("deleted cell")
            else:
                ch = self.delete_before()
                speech.speak("deleted " + (ch if ch.strip() else "space"))
            return
        word = self.flush_word()
        if what == "space":
            self.insert(" ")
            if not word:
                speech.speak("space")
        elif what == "enter":
            self.insert("\n")
            speech.speak("new line" if not word else word + ", new line")
        self.frame.update_status()

    def flush_word(self) -> str:
        if not self.word:
            return ""
        cells = self.word.take()
        try:
            text = self.translator.to_text(cells)
        except lou.LouisError as e:
            speech.speak(str(e))
            return ""
        self.insert(text)
        speech.speak(text)
        return text

    def pending_braille(self) -> str:
        return self.word.unicode()

    def blocks(self):
        return documents.text_to_blocks(self.text.GetValue(), self.paragraphs or self.settings["text_paragraphs"],
                                        markdown=True)

    def to_braille(self) -> brf.BrfDocument:
        return brf.layout(self.blocks(), self.translator.to_cells, self.page)

    def save(self, path: Path) -> None:
        documents.save_document(path, self.text.GetValue(), self.paragraphs or self.settings["text_paragraphs"])
        self.path = Path(path)
        self.modified = False

    def status(self) -> str:
        line = self.caret_line() + 1
        total = self.text.GetNumberOfLines()
        pending = self.word.unicode()
        s = f"Line {line} of {total}, column {self.caret_col() + 1}"
        if pending:
            s += f", typing {brl.unicode_to_ascii(pending)}"
        return s


class BrfTab(DocTab):
    """A BRF file. Three views of the same braille: Braille ASCII (as in the file), Unicode
    braille dots, and the language text (back-translated, line for line, read only)."""
    kind = "brf"

    def __init__(self, parent, frame, path: Path | None = None, doc: brf.BrfDocument | None = None):
        super().__init__(parent, frame, path)
        if path:
            self.doc = brf.read_brf(path)
        else:
            self.doc = doc or brf.BrfDocument([[]])
        self.view = self.settings["view"]
        if self.view == "translated" and (not lou.available() or (not path and doc is None)):
            self.view = "ascii"                  # a new, empty file is for typing: the language view is read only
        self._translated_cache: dict = {}
        self._marks_cache = None
        self.render()
        self.text.SetInsertionPoint(0)

    # typing in the read-only language view --------------------------------
    def on_key_down(self, evt):
        if self.view == "translated" and not (evt.ControlDown() or evt.AltDown() or evt.CmdDown()) \
                and is_typing_key(evt):
            self.leave_language_view()
            return                                  # the key is not typed: the view has just changed
        super().on_key_down(evt)

    def leave_language_view(self) -> None:
        """The language text cannot be edited: go to Braille ASCII and say so."""
        self.engine.reset()
        self.set_view("ascii")
        self.frame.update_titles()
        self.frame.update_status()
        speech.speak("The language text view is read only. Now in Braille ASCII: type here. "
                     "Control 3 goes back to the language text.")

    # views ------------------------------------------------------------------
    def render(self, keep_line: int | None = None) -> None:
        lines = []
        case = self.page.get("letter_case", "lower")
        tr = self.translator if self.view == "translated" else None
        for i, page in enumerate(self.doc.pages):
            if i > 0:
                lines.append(PAGE_MARK.format(i + 1))
            for line in page:
                if self.view == "ascii":
                    lines.append(brl.unicode_to_ascii(line, case).rstrip())
                elif self.view == "dots":
                    lines.append(line.rstrip(brl.BLANK))
                else:
                    lines.append(self._translate_line(tr, line))
        self.set_text("\n".join(lines))
        self._marks_cache = None
        self.text.SetEditable(self.view != "translated")
        if keep_line is not None:
            self.goto_line(keep_line)

    def _translate_line(self, tr, line: str) -> str:
        key = (tr.lang.key, tr.digits, line)
        res = self._translated_cache.get(key)
        if res is None:
            lead = len(line) - len(line.lstrip(brl.BLANK))
            try:
                res = " " * lead + tr.to_text(line.strip(brl.BLANK)) if line.strip(brl.BLANK) else ""
            except lou.LouisError:
                res = brl.unicode_to_ascii(line)
            self._translated_cache[key] = res
        return res

    def sync_from_text(self) -> None:
        """Take the edited text back into the document (not in the read-only language view)."""
        if self.view == "translated":
            return
        pages: list[list[str]] = [[]]
        for line in self.text.GetValue().split("\n"):
            if PAGE_MARK_RX.match(line):
                pages.append([])
                continue
            pages[-1].append(brf.to_cells(line.rstrip(), self.typed_text_translator()))
        self.doc = brf.BrfDocument(pages)

    def typed_text_translator(self):
        """Translates text of the language typed into a braille view (None without liblouis)."""
        if not lou.available():
            return None
        return self.translator.to_cells

    def convert_line(self, n: int) -> bool:
        """Text of the language typed on line n of a braille view becomes braille, in place."""
        if self.view == "translated" or n < 0 or n >= self.text.GetNumberOfLines() \
                or not self.settings.get("translate_typed_text", True):
            return False
        t = self.line_text(n)
        if PAGE_MARK_RX.match(t) or not brf.has_text_to_translate(t):
            return False
        cells = brf.to_cells(t, self.typed_text_translator()).rstrip(brl.BLANK)
        new = cells if self.view == "dots" else brl.unicode_to_ascii(cells, self.page.get("letter_case", "lower"))
        start = self.text.XYToPosition(0, n)
        if start < 0:
            return False
        caret_line = self.caret_line()
        caret = self.text.GetInsertionPoint()
        self.text.Replace(start, start + len(t), new)
        if caret_line == n:
            self.text.SetInsertionPoint(start + len(new))
        else:
            self.text.SetInsertionPoint(caret + (len(new) - len(t) if caret_line > n else 0))
        speech.speak("Translated into braille: " + brl.unicode_to_ascii(cells), interrupt=False)
        return True

    def set_view(self, view: str) -> None:
        if view == self.view:
            return
        line = self.caret_line()
        self.sync_from_text()
        self.view = view
        self.render(keep_line=line)

    def set_language(self, key: str) -> None:
        super().set_language(key)
        if self.view == "translated":
            self.render(keep_line=self.caret_line())

    # positions --------------------------------------------------------------
    def _marks(self) -> list[int]:
        """Text line numbers of the page marks (cached until the text changes)."""
        if self._marks_cache is None:
            self._marks_cache = [i for i, t in enumerate(self.text.GetValue().split("\n")) if PAGE_MARK_RX.match(t)]
        return self._marks_cache

    def on_text(self, evt):
        self._marks_cache = None
        super().on_text(evt)

    def position(self) -> tuple[int, int, int]:
        """(page, line on page, total pages) of the caret, counted from 1; line 0 is a page mark."""
        import bisect
        n = self.caret_line()
        marks = self._marks()
        k = bisect.bisect_right(marks, n)          # marks at or before n
        total = len(marks) + 1
        if k and marks[k - 1] == n:
            return k + 1, 0, total
        start = marks[k - 1] + 1 if k else 0
        return k + 1, n - start + 1, total

    def braille_line(self, n: int) -> str:
        """Unicode braille of text line n (whatever the view)."""
        t = self.line_text(n)
        if PAGE_MARK_RX.match(t):
            return ""
        if self.view != "translated":
            return brl.ascii_to_unicode(t).replace(" ", brl.BLANK)
        idx = 0
        for i, page in enumerate(self.doc.pages):
            if i > 0:
                if idx == n:
                    return ""
                idx += 1
            for line in page:
                if idx == n:
                    return line
                idx += 1
        return ""

    def goto_page(self, page: int) -> bool:
        if page == 1:
            self.goto_line(0)
            return True
        marks = self._marks()
        if 2 <= page <= len(marks) + 1:
            self.goto_line(marks[page - 2] + 1)
            return True
        return False

    def status(self) -> str:
        page, line, total = self.position()
        if line == 0:
            return f"Page break before page {page} of {total}"
        s = f"Page {page} of {total}, line {line}, cell {self.caret_col() + 1}"
        if self.view == "translated":
            s += ", read only (Ctrl+1 to edit)"
        return s

    # reading aloud ------------------------------------------------------------
    def after_move(self, line_keys: bool) -> None:
        self.leave_edit_line()
        super().after_move(line_keys)
        n = self.caret_line()
        if not line_keys:
            if self.view != "translated":
                said = []
                if self.settings.get("speak_letter_on_move", True) and lou.available():
                    said.append(self.letter_at_caret())
                if self.settings.get("speak_cell_on_move"):
                    said.append(self.cell_at_caret())
                said = [x for i, x in enumerate(said) if x and x not in said[:i]]
                if said:
                    speech.speak(", ".join(said))
            return
        if n == self._last_line:
            return
        self._last_line = n
        if self.view != "translated" and self.settings["speak_line_translation"] and lou.available():
            self.speak_line(n)

    def leave_edit_line(self) -> None:
        """When the caret has left the line being typed, its text of the language becomes braille."""
        n = self.caret_line()
        old = getattr(self, "_edit_line", None)
        if old is not None and old != n:
            self.convert_line(old)
        self._edit_line = n

    def after_typing(self) -> None:
        self.leave_edit_line()
        super().after_typing()
        if self.view == "translated":
            return
        n = self.caret_line()
        width = int(self.page.get("cells_per_line", 40))
        t = self.line_text(n)
        if PAGE_MARK_RX.match(t) or brf.has_text_to_translate(t):
            return
        if len(t.rstrip()) > width:
            if getattr(self, "_warned_line", None) != n:
                self._warned_line = n
                wx.Bell()
                speech.speak(f"Line longer than {width} cells", interrupt=False)
        elif getattr(self, "_warned_line", None) == n:
            self._warned_line = None

    def speak_line(self, n: int | None = None) -> None:
        n = self.caret_line() if n is None else n
        t = self.line_text(n)
        if PAGE_MARK_RX.match(t):
            speech.speak(t.replace("§", "").strip())
            return
        cells = self.braille_line(n)
        if not cells.strip(brl.BLANK):
            speech.speak("blank")
            return
        try:
            speech.speak(self.translator.to_text(cells.strip(brl.BLANK)))
        except lou.LouisError as e:
            speech.speak(str(e))

    def word_at_caret(self) -> str:
        n, col = self.caret_line(), self.caret_col()
        cells = self.braille_line(n)
        if self.view == "translated":
            t = self.line_text(n)
            a = t.rfind(" ", 0, col) + 1
            b = t.find(" ", col)
            return t[a: b if b >= 0 else len(t)]
        if col >= len(cells):
            col = len(cells) - 1
        if col < 0 or not cells[col].strip(brl.BLANK):
            return ""
        a = cells.rfind(brl.BLANK, 0, col) + 1
        b = cells.find(brl.BLANK, col)
        word = cells[a: b if b >= 0 else len(cells)]
        return self.translator.to_text(word)

    def letter_at_caret(self, col: int | None = None) -> str:
        """The letter of the language that the cell at the caret (or at col) stands for."""
        n = self.caret_line()
        col = self.caret_col() if col is None else col
        if self.view == "translated":
            t = self.line_text(n)
            return t[col] if 0 <= col < len(t) else "end of line"
        cells = self.braille_line(n)
        if col >= len(cells):
            return "end of line"
        if col < 0:
            return ""
        if not cells[col].strip(brl.BLANK):
            return "space"
        a = cells.rfind(brl.BLANK, 0, col) + 1
        b = cells.find(brl.BLANK, col)
        try:
            return self.translator.letter_at(cells[a: b if b >= 0 else len(cells)], col - a)
        except lou.LouisError as e:
            return str(e)

    def cell_at_caret(self) -> str:
        n, col = self.caret_line(), self.caret_col()
        if self.view == "translated":
            return ""
        t = self.line_text(n)
        if col >= len(t):
            return "end of line"
        return brl.describe_cell(t[col]) or t[col]

    # six-key ------------------------------------------------------------------
    def sixkey_event(self, what, mask):
        if what == "cell":
            ch = brl.mask_to_unicode(mask) if self.view == "dots" else brl.mask_to_ascii(
                mask, self.page.get("letter_case", "lower"))
            self.insert(ch)
            said = []
            if self.settings.get("speak_typed_letter", True) and lou.available():
                said.append(self.letter_at_caret(self.caret_col() - 1))
            if self.settings["speak_typed_cells"]:
                said.append(brl.describe_cell(chr(0x2800 + mask)))
            if any(said):
                speech.speak(", ".join(x for x in said if x))
        elif what == "space":
            self.insert(brl.BLANK if self.view == "dots" else " ")
            speech.speak("space")
        elif what == "backspace":
            ch = self.delete_before()
            speech.speak("deleted " + (brl.describe_cell(ch) or "line end"))
        elif what == "enter":
            self.insert("\n")
            speech.speak("new line")
        self.frame.update_status()

    # text of the language put into braille ------------------------------------------
    def braille_for_text(self, text: str, wrap: bool = True) -> list[str]:
        """Lines of Unicode braille for text of the language, wrapped to the page width.  Enter means what it means
        in a document; the first line starts at the margin, because it goes where the cursor is."""
        width = int(self.page.get("cells_per_line", 40))
        first, runover = int(self.page.get("paragraph_indent", 2)), int(self.page.get("runover_indent", 0))
        out: list[str] = []
        for b in documents.text_to_blocks(text, self.settings["text_paragraphs"], markdown=False):
            cells = self.translator.to_cells(b.text)
            if not cells:
                continue
            new = b.kind == "para" and bool(out)
            if new and self.page.get("blank_line_between_paragraphs"):
                out.append("")
            indent = first if new else 0
            out.extend(brf.wrap_cells(cells, width, indent, runover) if wrap else [brl.BLANK * indent + cells])
        return out

    def insert_braille_lines(self, lines: list[str]) -> None:
        case = self.page.get("letter_case", "lower")
        shown = [l if self.view == "dots" else brl.unicode_to_ascii(l, case) for l in lines]
        prefix = "\n" if self.caret_col() > 0 else ""
        self.text.WriteText(prefix + "\n".join(shown))
        self.modified = True
        self.frame.update_titles()

    # saving ---------------------------------------------------------------------
    def save(self, path: Path, fmt: str | None = None) -> None:
        typed_text = self.view != "translated" and brf.has_text_to_translate(self.text.GetValue())
        self.sync_from_text()
        if typed_text:
            self.render(keep_line=self.caret_line())    # show the braille that is saved
        brf.write(self.doc, path, fmt, self.page, title=Path(path).stem)
        if fmt in (None, "brf", "brl", "unicode"):
            self.path = Path(path)
            self.modified = False

    def translated_text(self) -> str:
        """The whole file back-translated: a line for each line that was ended with Enter, a blank line between
        paragraphs, and a centred line as a heading ("# ...")."""
        self.sync_from_text()
        tr = self.translator
        blocks = [documents.Block(b.kind, tr.to_text(b.text), b.level) for b in brf.paragraphs(self.doc)]
        return documents.blocks_to_text(blocks, "enter") + "\n"
