"""Dialogs: settings, page setup, language, find, go to, batch conversion.

Every control has a text label just before it, so screen readers announce its name, and
every dialog closes with Escape and accepts with Enter.
"""
from __future__ import annotations


import wx

from .. import brf, documents, translator
from ..config import APP_NAME, PAGE_DEFAULTS
from . import ctxmenu

PAGE_PRESETS = [
    ("40 cells x 25 lines (standard, 11 x 11.5 inch paper)", 40, 25),
    ("40 cells x 28 lines", 40, 28),
    ("42 cells x 27 lines", 42, 27),
    ("38 cells x 25 lines", 38, 25),
    ("34 cells x 27 lines (A4)", 34, 27),
    ("32 cells x 25 lines", 32, 25),
    ("30 cells x 27 lines", 30, 27),
]
PAGE_NUMBER_CHOICES = [("top", "Top right"), ("bottom", "Bottom right"), ("none", "No page numbers")]
HEADING_CHOICES = [("bana", "Braille standard: level 1 centred, level 2 at cell 5, others at cell 7"),
                   ("centred", "All headings centred"), ("left", "All headings at the margin")]
CASE_CHOICES = [("lower", "Lower case letters (a b c)"), ("upper", "Capital letters (A B C)")]
LINE_END_CHOICES = [("crlf", "Windows (CR LF), best for Duxbury"), ("lf", "LF only")]
VIEW_CHOICES = [("translated", "Language text (back-translated)"), ("ascii", "Braille ASCII (BRF characters)"),
                ("dots", "Braille dots (Unicode braille)")]
DIGIT_CHOICES = [("western", "Western digits 0-9"), ("native", "Digits of the language (೦-೯, ०-९)")]
PARAGRAPH_CHOICES = [("enter", "Starts a new line; a blank line starts a paragraph"), ("line", "Starts a paragraph"),
                     ("blank", "Nothing: lines are joined until a blank line")]
OUTPUT_CHOICES = [("same", "In the same folder as the document"), ("subfolder", "In a subfolder of the document's folder"),
                  ("folder", "In one folder I choose")]


def _choice(parent, sizer, label, choices, value):
    sizer.Add(wx.StaticText(parent, label=label), 0, wx.TOP | wx.LEFT | wx.RIGHT, 6)
    ctrl = wx.Choice(parent, choices=[c[1] for c in choices], name=label.rstrip(":"))
    keys = [c[0] for c in choices]
    ctrl.SetSelection(keys.index(value) if value in keys else 0)
    ctrl.keys = keys
    sizer.Add(ctrl, 0, wx.EXPAND | wx.ALL, 6)
    return ctrl


def _value(ctrl):
    i = ctrl.GetSelection()
    return ctrl.keys[i] if i >= 0 else ctrl.keys[0]


def _spin(parent, sizer, label, value, lo, hi):
    sizer.Add(wx.StaticText(parent, label=label), 0, wx.TOP | wx.LEFT | wx.RIGHT, 6)
    ctrl = wx.SpinCtrl(parent, min=lo, max=hi, initial=int(value), name=label.rstrip(":"))
    sizer.Add(ctrl, 0, wx.ALL, 6)
    return ctrl


def _check(parent, sizer, label, value):
    ctrl = wx.CheckBox(parent, label=label)
    ctrl.SetValue(bool(value))
    sizer.Add(ctrl, 0, wx.ALL, 6)
    return ctrl


def _text(parent, sizer, label, value, width=-1):
    sizer.Add(wx.StaticText(parent, label=label), 0, wx.TOP | wx.LEFT | wx.RIGHT, 6)
    ctrl = wx.TextCtrl(parent, value=str(value), size=(width, -1), name=label.rstrip(":"))
    sizer.Add(ctrl, 0, wx.EXPAND | wx.ALL, 6)
    return ctrl


def _buttons(dlg, sizer):
    btns = dlg.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)
    sizer.Add(btns, 0, wx.ALL | wx.ALIGN_RIGHT, 8)


class PagePanel(wx.ScrolledWindow):
    """Page settings: used in Settings and in File > Page setup."""

    def __init__(self, parent, page: dict):
        super().__init__(parent, style=wx.VSCROLL | wx.TAB_TRAVERSAL)
        self.SetScrollRate(0, 20)
        p = dict(PAGE_DEFAULTS, **(page or {}))
        s = wx.BoxSizer(wx.VERTICAL)
        preset_labels = [("custom", "Custom (the numbers below)")] + [(f"{c}x{r}", t) for t, c, r in PAGE_PRESETS]
        cur = f"{p['cells_per_line']}x{p['lines_per_page']}"
        self.preset = _choice(self, s, "Paper size &preset:", preset_labels,
                              cur if any(k == cur for k, _ in preset_labels) else "custom")
        self.preset.Bind(wx.EVT_CHOICE, self.on_preset)
        self.cells = _spin(self, s, "&Cells per line:", p["cells_per_line"], 10, 100)
        self.lines = _spin(self, s, "&Lines per page:", p["lines_per_page"], 3, 100)
        self.numbers = _choice(self, s, "Braille page &numbers:", PAGE_NUMBER_CHOICES, p["page_numbers"])
        self.first_numbered = _check(self, s, "Number the &first page", p["number_first_page"])
        self.first_number = _spin(self, s, "First page n&umber:", p["first_page_number"], 1, 9999)
        self.indent = _spin(self, s, "Paragraph &indent (blank cells):", p["paragraph_indent"], 0, 10)
        self.runover = _spin(self, s, "&Runover indent (blank cells):", p["runover_indent"], 0, 10)
        self.blank_paras = _check(self, s, "&Blank line between paragraphs", p["blank_line_between_paragraphs"])
        self.headings = _choice(self, s, "&Headings:", HEADING_CHOICES, p["headings"])
        self.blank_heads = _check(self, s, "Blank line bef&ore headings", p["blank_line_around_headings"])
        self.breaks = _check(self, s, "Page breaks of the document start a new braille pa&ge", p["keep_page_breaks"])
        self.case = _choice(self, s, "Le&tters in the BRF file:", CASE_CHOICES, p["letter_case"])
        self.ff = _check(self, s, "Form feed after the last page (Duxbury and embossers expect it)", p["form_feed_at_end"])
        self.nl = _choice(self, s, "Line &ends:", LINE_END_CHOICES, p["line_ending"])
        self.SetSizer(s)
        self.FitInside()

    def on_preset(self, _evt):
        key = _value(self.preset)
        if key != "custom":
            c, r = key.split("x")
            self.cells.SetValue(int(c))
            self.lines.SetValue(int(r))

    def get(self) -> dict:
        return {
            "cells_per_line": self.cells.GetValue(), "lines_per_page": self.lines.GetValue(),
            "page_numbers": _value(self.numbers), "number_first_page": self.first_numbered.GetValue(),
            "first_page_number": self.first_number.GetValue(), "paragraph_indent": self.indent.GetValue(),
            "runover_indent": self.runover.GetValue(), "blank_line_between_paragraphs": self.blank_paras.GetValue(),
            "headings": _value(self.headings), "blank_line_around_headings": self.blank_heads.GetValue(),
            "keep_page_breaks": self.breaks.GetValue(), "letter_case": _value(self.case),
            "form_feed_at_end": self.ff.GetValue(), "line_ending": _value(self.nl),
        }


class PageSetupDialog(wx.Dialog):
    def __init__(self, parent, page: dict, title="Page setup"):
        super().__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        s = wx.BoxSizer(wx.VERTICAL)
        self.panel = PagePanel(self, page)
        s.Add(self.panel, 1, wx.EXPAND | wx.ALL, 4)
        _buttons(self, s)
        self.SetSizer(s)
        self.SetSize((560, 640))
        self.panel.preset.SetFocus()


class LanguageDialog(wx.Dialog):
    """Pick the language (liblouis table) for translation and back-translation."""

    def __init__(self, parent, current: str):
        super().__init__(parent, title="Braille language", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        s = wx.BoxSizer(wx.VERTICAL)
        self.choices = translator.language_choices()
        s.Add(wx.StaticText(self, label="&Language and braille table:"), 0, wx.ALL, 6)
        self.list = wx.ListBox(self, choices=[n for _, n in self.choices], name="Language and braille table")
        keys = [k for k, _ in self.choices]
        self.list.SetSelection(keys.index(current) if current in keys else 0)
        s.Add(self.list, 1, wx.EXPAND | wx.ALL, 6)
        _buttons(self, s)
        self.SetSizer(s)
        self.SetSize((520, 480))
        self.list.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self.EndModal(wx.ID_OK))
        ctxmenu.bind(self.list, lambda: [("&Choose this language\tEnter", lambda: self.EndModal(wx.ID_OK))])
        self.list.SetFocus()

    def get(self) -> str:
        return self.choices[max(0, self.list.GetSelection())][0]


class SettingsDialog(wx.Dialog):
    def __init__(self, parent, settings, shell_available: bool):
        super().__init__(parent, title=f"{APP_NAME} settings (preferences)", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.settings = settings
        st = settings.data
        s = wx.BoxSizer(wx.VERTICAL)
        self.book = wx.Notebook(self)

        # General
        g = wx.ScrolledWindow(self.book, style=wx.VSCROLL | wx.TAB_TRAVERSAL)
        g.SetScrollRate(0, 20)
        gs = wx.BoxSizer(wx.VERTICAL)
        self.lang_choices = translator.language_choices()
        self.language = _choice(g, gs, "Braille &language:", self.lang_choices, st["language"])
        self.speak_letter = _check(g, gs, "Speak lette&rs in the language when moving with the arrow keys "
                                   "(Braille ASCII and Braille dots views)", st.get("speak_letter_on_move", True))
        self.skip_danda = _check(g, gs, "Leave out the space before a &full stop (danda) in braille: Sanskrit, Hindi and "
                                 "other Indian languages", st.get("skip_danda_space", False))
        self.digits = _choice(g, gs, "&Numbers in back-translated text:", DIGIT_CHOICES, st["digits"])
        self.view = _choice(g, gs, "&View of a BRF file when it opens:", VIEW_CHOICES, st["view"])
        self.speak_line = _check(g, gs, "&Speak the language text of a braille line when the cursor moves to it",
                                 st["speak_line_translation"])
        self.speak_cells = _check(g, gs, "Speak the &dots of each cell typed with six-key input", st["speak_typed_cells"])
        self.speak_typed_letter = _check(g, gs, "Speak the letter in the language for &each cell typed with six-key "
                                         "input", st.get("speak_typed_letter", True))
        self.speak_move = _check(g, gs, "Speak the dots of the cell when the cursor &moves left or right in braille",
                                 st.get("speak_cell_on_move", False))
        self.translate_typed = _check(g, gs, "Text of the language &typed in a braille view becomes braille when you "
                                      "leave the line", st.get("translate_typed_text", True))
        self.paragraphs = _choice(g, gs, "Enter in plain te&xt (.txt, .md, typed text):", PARAGRAPH_CHOICES, st["text_paragraphs"])
        g.SetSizer(gs)
        g.FitInside()
        self.book.AddPage(g, "General")

        # Page
        self.page = PagePanel(self.book, settings.page())
        self.book.AddPage(self.page, "Page")

        # Six-key input
        k = wx.Panel(self.book)
        ks = wx.BoxSizer(wx.VERTICAL)
        keys = st["sixkey"]["keys"]
        self.dot_keys = []
        grid = wx.FlexGridSizer(cols=2, vgap=4, hgap=8)
        for d in range(1, 7):
            grid.Add(wx.StaticText(k, label=f"Key for dot &{d}:"), 0, wx.ALIGN_CENTER_VERTICAL)
            t = wx.TextCtrl(k, value=keys.get(str(d), ""), size=(60, -1), name=f"Key for dot {d}")
            t.SetMaxLength(1)
            grid.Add(t)
            self.dot_keys.append(t)
        grid.Add(wx.StaticText(k, label="&Backspace key:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.bs_key = wx.TextCtrl(k, value=st["sixkey"]["backspace_key"], size=(60, -1), name="Backspace key")
        self.bs_key.SetMaxLength(1)
        grid.Add(self.bs_key)
        grid.Add(wx.StaticText(k, label="&New line key:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.enter_key = wx.TextCtrl(k, value=st["sixkey"]["enter_key"], size=(60, -1), name="New line key")
        self.enter_key.SetMaxLength(1)
        grid.Add(self.enter_key)
        ks.Add(grid, 0, wx.ALL, 8)
        self.sixkey_start = _check(k, ks, "Six-key input &on when the program starts", st["sixkey"]["enabled_at_start"])
        k.SetSizer(ks)
        self.book.AddPage(k, "Six-key input")

        # Batch conversion
        b = wx.Panel(self.book)
        bs = wx.BoxSizer(wx.VERTICAL)
        bt = st["batch"]
        self.b_language = _choice(b, bs, "Braille l&anguage for batch conversion:",
                                  [("", "The language on the General page")] + self.lang_choices, bt.get("language", ""))
        self.b_format = _choice(b, bs, "Braille &format:", [(k2, t) for k2, t, _ in brf.EXPORT_FORMATS], bt.get("format", "brf"))
        self.b_output = _choice(b, bs, "&Save the braille files:", OUTPUT_CHOICES, bt.get("output", "same"))
        self.b_sub = _text(b, bs, "S&ubfolder name:", bt.get("subfolder", "BRF"))
        self.b_folder = _text(b, bs, "Fol&der:", bt.get("folder", ""))
        browse = wx.Button(b, label="&Browse for the folder...")
        browse.Bind(wx.EVT_BUTTON, self.on_browse)
        bs.Add(browse, 0, wx.ALL, 6)
        self.b_over = _check(b, bs, "&Replace braille files that exist (otherwise a number is added to the name)",
                             bt.get("overwrite", False))
        bs.Add(wx.StaticText(b, label="Batch conversion uses the settings of the Page tab."), 0, wx.ALL, 6)
        if shell_available:
            reg = wx.Button(b, label="Add \"Convert to BRF\" to the &Explorer context menu")
            unreg = wx.Button(b, label="Re&move it from the Explorer context menu")
            reg.Bind(wx.EVT_BUTTON, lambda e: parent.on_shell_register(e))
            unreg.Bind(wx.EVT_BUTTON, lambda e: parent.on_shell_unregister(e))
            bs.Add(reg, 0, wx.ALL, 6)
            bs.Add(unreg, 0, wx.ALL, 6)
        b.SetSizer(bs)
        self.book.AddPage(b, "Batch conversion")

        s.Add(self.book, 1, wx.EXPAND | wx.ALL, 6)
        _buttons(self, s)
        self.SetSizer(s)
        self.SetSize((620, 640))
        self.language.SetFocus()

    def on_browse(self, _evt):
        with wx.DirDialog(self, "Folder for the braille files", self.b_folder.GetValue()) as d:
            if d.ShowModal() == wx.ID_OK:
                self.b_folder.SetValue(d.GetPath())

    def apply(self) -> None:
        st = self.settings.data
        st["language"] = _value(self.language)
        st["digits"] = _value(self.digits)
        st["skip_danda_space"] = self.skip_danda.GetValue()
        st["view"] = _value(self.view)
        st["speak_line_translation"] = self.speak_line.GetValue()
        st["speak_typed_cells"] = self.speak_cells.GetValue()
        st["speak_letter_on_move"] = self.speak_letter.GetValue()
        st["speak_typed_letter"] = self.speak_typed_letter.GetValue()
        st["speak_cell_on_move"] = self.speak_move.GetValue()
        st["translate_typed_text"] = self.translate_typed.GetValue()
        st["text_paragraphs"] = _value(self.paragraphs)
        st["page"] = self.page.get()
        sk = st["sixkey"]
        sk["keys"] = {str(i + 1): (t.GetValue().strip()[:1].upper() or sk["keys"].get(str(i + 1), ""))
                      for i, t in enumerate(self.dot_keys)}
        sk["backspace_key"] = self.bs_key.GetValue().strip()[:1].upper()
        sk["enter_key"] = self.enter_key.GetValue().strip()[:1].upper()
        sk["enabled_at_start"] = self.sixkey_start.GetValue()
        st["batch"].update({
            "language": _value(self.b_language), "format": _value(self.b_format), "output": _value(self.b_output),
            "subfolder": self.b_sub.GetValue().strip() or "BRF", "folder": self.b_folder.GetValue().strip(),
            "overwrite": self.b_over.GetValue(),
        })

    def validate_keys(self) -> str:
        keys = [t.GetValue().strip().upper() for t in self.dot_keys] + \
               [self.bs_key.GetValue().strip().upper(), self.enter_key.GetValue().strip().upper()]
        used = [k for k in keys if k]
        if len(used) != len(set(used)):
            return "Two six-key functions use the same key. Give every dot its own key."
        if any(not k for k in keys[:6]):
            return "Every dot needs a key."
        return ""


class FindDialog(wx.Dialog):
    def __init__(self, parent, text="", replace=False):
        super().__init__(parent, title="Replace" if replace else "Find")
        s = wx.BoxSizer(wx.VERTICAL)
        self.what = _text(self, s, "&Find what:", text, 320)
        self.with_ = _text(self, s, "Replace &with:", "", 320) if replace else None
        self.case = _check(self, s, "Match &case", False)
        self.back = None if replace else _check(self, s, "Search &backwards", False)
        btns = wx.BoxSizer(wx.HORIZONTAL)
        ok = wx.Button(self, wx.ID_OK, "Replace &all" if replace else "Find &next")
        ok.SetDefault()
        btns.Add(ok, 0, wx.ALL, 4)
        btns.Add(wx.Button(self, wx.ID_CANCEL, "Close"), 0, wx.ALL, 4)
        s.Add(btns, 0, wx.ALIGN_RIGHT | wx.ALL, 6)
        self.SetSizerAndFit(s)
        self.what.SetFocus()
        self.what.SelectAll()


class BatchDialog(wx.Dialog):
    """Choose documents (and folders) and convert them with the batch settings."""

    def __init__(self, parent, settings):
        super().__init__(parent, title="Batch convert to braille", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.settings = settings
        s = wx.BoxSizer(wx.VERTICAL)
        s.Add(wx.StaticText(self, label="&Documents to convert:"), 0, wx.ALL, 6)
        self.list = wx.ListBox(self, style=wx.LB_EXTENDED, name="Documents to convert")
        s.Add(self.list, 1, wx.EXPAND | wx.ALL, 6)
        row = wx.BoxSizer(wx.HORIZONTAL)
        for label, handler in (("Add &files...", self.on_add_files), ("Add a f&older...", self.on_add_folder),
                               ("&Remove selected", self.on_remove)):
            b = wx.Button(self, label=label)
            b.Bind(wx.EVT_BUTTON, handler)
            row.Add(b, 0, wx.ALL, 4)
        s.Add(row)
        ctxmenu.bind(self.list, lambda: [
            ("Add &files...", lambda: self.on_add_files(None)), ("Add a f&older...", lambda: self.on_add_folder(None)),
            ("&Remove selected", lambda: self.on_remove(None), len(self.list.GetSelections()) > 0)])
        bt = settings["batch"]
        self.language = _choice(self, s, "Braille &language:", translator.language_choices(),
                                bt.get("language") or settings["language"])
        self.format = _choice(self, s, "Braille forma&t:", [(k, t) for k, t, _ in brf.EXPORT_FORMATS], bt.get("format", "brf"))
        self.output = _choice(self, s, "&Save the braille files:", OUTPUT_CHOICES, bt.get("output", "same"))
        self.save_defaults = _check(self, s, "Re&member these choices for the Explorer context menu", False)
        btns = wx.BoxSizer(wx.HORIZONTAL)
        go = wx.Button(self, wx.ID_OK, "&Convert")
        go.SetDefault()
        btns.Add(go, 0, wx.ALL, 4)
        btns.Add(wx.Button(self, wx.ID_CANCEL, "Close"), 0, wx.ALL, 4)
        s.Add(btns, 0, wx.ALIGN_RIGHT | wx.ALL, 6)
        self.SetSizer(s)
        self.SetSize((600, 560))
        self.files: list[str] = []

    def _add(self, paths):
        from .. import batch
        for f in batch.expand(paths):
            if str(f) not in self.files:
                self.files.append(str(f))
                self.list.Append(f.name + "  -  " + str(f.parent))

    def on_add_files(self, _evt):
        wild = "Documents|" + ";".join("*" + e for e in documents.OPEN_EXTENSIONS) + "|All files|*.*"
        with wx.FileDialog(self, "Documents to convert", wildcard=wild,
                           style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST) as d:
            if d.ShowModal() == wx.ID_OK:
                self._add(d.GetPaths())
                self.list.SetFocus()

    def on_add_folder(self, _evt):
        with wx.DirDialog(self, "Folder with documents") as d:
            if d.ShowModal() == wx.ID_OK:
                self._add([d.GetPath()])
                self.list.SetFocus()

    def on_remove(self, _evt):
        for i in sorted(self.list.GetSelections(), reverse=True):
            self.list.Delete(i)
            del self.files[i]

    def options(self) -> dict:
        return {"language": _value(self.language), "format": _value(self.format), "output": _value(self.output)}


class InsertBrailleDialog(wx.Dialog):
    """Text of the language, translated into braille and put into the BRF file at the cursor."""

    def __init__(self, parent, language_label: str):
        super().__init__(parent, title="Insert text in braille", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        s = wx.BoxSizer(wx.VERTICAL)
        s.Add(wx.StaticText(self, label=f"&Text to put in braille ({language_label}):"), 0, wx.ALL, 6)
        self.text = wx.TextCtrl(self, style=wx.TE_MULTILINE, size=(460, 160), name="Text to put in braille")
        s.Add(self.text, 1, wx.EXPAND | wx.ALL, 6)
        self.wrap = _check(self, s, "&Wrap the braille to the line length of the page", True)
        _buttons(self, s)
        self.SetSizerAndFit(s)
        self.text.SetFocus()


class EmbossDialog(wx.Dialog):
    """Printer (embosser), copies and pages."""

    def __init__(self, parent, printers: list[str], printer: str, pages: int, copies: int = 1):
        super().__init__(parent, title="Emboss")
        s = wx.BoxSizer(wx.VERTICAL)
        choices = [(p, p) for p in printers]
        self.printer = _choice(self, s, "&Embosser (printer):", choices, printer)
        self.copies = _spin(self, s, "&Copies:", copies, 1, 99)
        self.first = _spin(self, s, "&From page:", 1, 1, max(1, pages))
        self.last = _spin(self, s, "&To page:", pages, 1, max(1, pages))
        s.Add(wx.StaticText(self, label="Set the embosser to the same cells per line and lines per page "
                                        "as the page setup of this file."), 0, wx.ALL, 6)
        btns = wx.BoxSizer(wx.HORIZONTAL)
        ok = wx.Button(self, wx.ID_OK, "E&mboss")
        ok.SetDefault()
        btns.Add(ok, 0, wx.ALL, 4)
        btns.Add(wx.Button(self, wx.ID_CANCEL, "Cancel"), 0, wx.ALL, 4)
        s.Add(btns, 0, wx.ALIGN_RIGHT | wx.ALL, 6)
        self.SetSizerAndFit(s)
        self.printer.SetFocus()
