"""The main window: menus, the open documents and the status bar."""
from __future__ import annotations

import logging
import os
import sys
import webbrowser
from pathlib import Path

import wx

from .. import batch, brf, documents, emboss, lou, speech
from ..config import APP_NAME, APP_VERSION, BUNDLE_DIR, Settings
from ..translator import language_name
from . import dialogs
from .tabs import BrfTab, UnicodeTab

log = logging.getLogger(__name__)

BRF_WILDCARD = "Braille files (*.brf;*.brl)|*.brf;*.brl"
BRAILLE_OPEN = ["*.brf", "*.brl", "*.pef"]
DOC_WILDCARD = "Documents|" + ";".join("*" + e for e in documents.OPEN_EXTENSIONS)
OPEN_WILDCARD = ("All supported files|" + ";".join(BRAILLE_OPEN + ["*" + e for e in documents.OPEN_EXTENSIONS])
                 + "|Braille files (*.brf;*.brl;*.pef)|" + ";".join(BRAILLE_OPEN) + "|" + DOC_WILDCARD
                 + "|All files (*.*)|*.*")
SAVE_DOC_WILDCARD = ("Text, UTF-8 (*.txt)|*.txt|Markdown (*.md)|*.md|Word document (*.docx)|*.docx|"
                     "Rich text (*.rtf)|*.rtf")
SAVE_DOC_EXTS = [".txt", ".md", ".docx", ".rtf"]
EXPORT_WILDCARD = "|".join(f"{label}|*{ext}" for _, label, ext in brf.EXPORT_FORMATS)

KEYS_HELP = """Keyboard commands of BRF Editor

File
Ctrl+N  New BRF file
Ctrl+Shift+N  New Unicode document
Ctrl+O  Open a BRF, BRL or PEF file, or a document (txt, rtf, docx, md, odt, html, epub)
Ctrl+S  Save
Ctrl+Shift+S  Save as
Ctrl+E  Export as BRF (from a document) or save a copy as BRF
Ctrl+Shift+E  Export as another braille format (BRL, PEF, Unicode braille)
Ctrl+P  Emboss: send the braille to an embosser
Ctrl+W  Close the BRF file or document
Ctrl+Tab, Ctrl+Shift+Tab  Next or previous open file

Edit
Ctrl+F  Find;  F3 Find next;  Shift+F3 Find previous;  Ctrl+H Replace
Ctrl+G  Go to page;  Ctrl+L Go to line
Ctrl+Enter  Insert a page break (BRF file)

View (BRF file)
Ctrl+1  Braille ASCII, as in the BRF file
Ctrl+2  Braille dots (Unicode braille)
Ctrl+3  Language text (back-translated, line for line)
Alt+Page Down, Alt+Page Up  Next or previous braille page
F2  Where am I: page, line and cell

Braille
Ctrl+Shift+L  Choose the language (braille table)
Ctrl+Shift+K  Six-key input on or off
F5  Speak the current line in the language
F6  Speak the current word in the language
F7  Speak the dots of the cell at the cursor
F8  Speak the letter of the language that the cell at the cursor stands for
Ctrl+Shift+B  Show a document in braille (a new BRF file)
Ctrl+Shift+T  Back-translate a BRF file into a new Unicode document
Ctrl+Shift+I  Insert text of the language in braille at the cursor
Ctrl+Shift+F  Braille information: pages, lines, cells and layout problems

Typing in a BRF file
The Applications key (or Shift+F10, or a right click) opens a menu for the text at the cursor.
In the Braille ASCII view letters and signs are braille characters (a is dot 1).
Text of the language typed with its keyboard (Kannada, for example) becomes braille
when you leave the line. In the language text view any typing key moves you to
Braille ASCII. A sound and a message tell you when a line is longer than the page.

Six-key input (default keys)
F D S = dots 1 2 3, J K L = dots 4 5 6: press the keys of a cell together and release them.
Space = space, A = backspace, ; (semicolon) = new line.
In a Unicode document the cells of a word are back-translated into the language when you
press space or new line.

Tools
Ctrl+B  Batch convert documents to braille
Ctrl+Shift+O  Settings (preferences)
F1  User guide
Shift+F1  User guide in Kannada
"""


class MainFrame(wx.Frame):
    def __init__(self, settings: Settings, files=()):
        size = tuple(settings.get("window", {}).get("size") or (1000, 720))
        if len(size) != 2 or min(size) < 300:
            size = (1000, 720)
        super().__init__(None, title=APP_NAME, size=size)
        self.settings = settings
        self.untitled = {"brf": 0, "doc": 0}
        self.find_text = ""
        self.find_case = False
        self.book = wx.Notebook(self)
        self.book.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self.on_page_changed)
        self.CreateStatusBar(2)
        self.GetStatusBar().SetStatusWidths([-3, -2])
        self.history = wx.FileHistory(10)
        self.build_menus()
        for p in reversed(settings.get("recent_files", [])):
            if os.path.exists(p):
                self.history.AddFileToHistory(p)
        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.louis_error = ""
        try:
            lou.load()
        except lou.LouisError as e:
            self.louis_error = str(e)
        opened = False
        for f in files:
            opened = self.open_path(Path(f)) or opened
        if not opened:
            self.new_tab(BrfTab)
        self.update_titles()
        self.update_status()
        if self.louis_error:
            wx.CallAfter(wx.MessageBox, self.louis_error + "\n\nBRF files open in the braille views, "
                         "but translation needs liblouis.", APP_NAME, wx.ICON_WARNING)

    # ------------------------------------------------------------------ menus
    def build_menus(self) -> None:
        mb = wx.MenuBar()
        self.ids = {}

        def item(menu, label, handler, kind=wx.ITEM_NORMAL, name=None):
            mi = menu.Append(wx.ID_ANY, label, kind=kind)
            self.Bind(wx.EVT_MENU, handler, mi)
            if name:
                self.ids[name] = mi.GetId()
            return mi

        f = wx.Menu()
        item(f, "&New BRF file\tCtrl+N", lambda e: self.new_tab(BrfTab))
        item(f, "New &Unicode document\tCtrl+Shift+N", lambda e: self.new_tab(UnicodeTab))
        item(f, "&Open...\tCtrl+O", self.on_open)
        recent = wx.Menu()
        self.history.UseMenu(recent)
        f.AppendSubMenu(recent, "&Recent files")
        self.Bind(wx.EVT_MENU_RANGE, self.on_recent, id=wx.ID_FILE1, id2=wx.ID_FILE1 + 9)
        f.AppendSeparator()
        item(f, "&Save\tCtrl+S", self.on_save)
        item(f, "Save &as...\tCtrl+Shift+S", self.on_save_as)
        item(f, "&Export as BRF...\tCtrl+E", self.on_export_brf)
        item(f, "Export as other braille &format...\tCtrl+Shift+E", self.on_export_other)
        item(f, "Save the &language text as a document...", self.on_save_translated)
        item(f, "E&mboss...\tCtrl+P", self.on_emboss)
        f.AppendSeparator()
        item(f, "Page se&tup...", self.on_page_setup)
        f.AppendSeparator()
        self.close_item = item(f, "&Close\tCtrl+W", self.on_close_tab)
        item(f, "Close a&ll", self.on_close_all)
        f.AppendSeparator()
        item(f, "E&xit\tAlt+F4", lambda e: self.Close())
        mb.Append(f, "&File")

        e = wx.Menu()
        item(e, "&Undo\tCtrl+Z", lambda ev: self.tab and self.tab.text.Undo())
        item(e, "&Redo\tCtrl+Y", lambda ev: self.tab and self.tab.text.Redo())
        e.AppendSeparator()
        item(e, "Cu&t\tCtrl+X", lambda ev: self.tab and self.tab.text.Cut())
        item(e, "&Copy\tCtrl+C", lambda ev: self.tab and self.tab.text.Copy())
        item(e, "&Paste\tCtrl+V", lambda ev: self.tab and self.tab.text.Paste())
        item(e, "Select a&ll\tCtrl+A", lambda ev: self.tab and self.tab.text.SelectAll())
        e.AppendSeparator()
        item(e, "&Find...\tCtrl+F", self.on_find)
        item(e, "Find &next\tF3", lambda ev: self.find_again(False))
        item(e, "Find pre&vious\tShift+F3", lambda ev: self.find_again(True))
        item(e, "R&eplace...\tCtrl+H", self.on_replace)
        e.AppendSeparator()
        item(e, "&Go to page...\tCtrl+G", self.on_goto_page)
        item(e, "Go to l&ine...\tCtrl+L", self.on_goto_line)
        item(e, "Insert page &break\tCtrl+Enter", self.on_page_break)
        mb.Append(e, "&Edit")

        v = wx.Menu()
        item(v, "Braille &ASCII (as in the BRF file)\tCtrl+1", lambda ev: self.set_view("ascii"), wx.ITEM_RADIO, "ascii")
        item(v, "Braille &dots (Unicode braille)\tCtrl+2", lambda ev: self.set_view("dots"), wx.ITEM_RADIO, "dots")
        item(v, "&Language text (back-translated)\tCtrl+3", lambda ev: self.set_view("translated"), wx.ITEM_RADIO,
             "translated")
        v.AppendSeparator()
        item(v, "&Next page\tAlt+PgDn", lambda ev: self.move_page(1))
        item(v, "&Previous page\tAlt+PgUp", lambda ev: self.move_page(-1))
        item(v, "&Where am I\tF2", self.on_where)
        v.AppendSeparator()
        item(v, "Ne&xt open file\tCtrl+Tab", lambda ev: self.cycle(1))
        item(v, "Pre&vious open file\tCtrl+Shift+Tab", lambda ev: self.cycle(-1))
        mb.Append(v, "&View")

        b = wx.Menu()
        item(b, "&Language...\tCtrl+Shift+L", self.on_language)
        item(b, "&Six-key input\tCtrl+Shift+K", self.on_sixkey, wx.ITEM_CHECK, "sixkey")
        b.AppendSeparator()
        item(b, "Speak the &line in the language\tF5", self.on_speak_line)
        item(b, "Speak the &word in the language\tF6", self.on_speak_word)
        item(b, "Speak the &dots of the cell\tF7", self.on_speak_cell)
        item(b, "Speak the le&tter in the language\tF8", self.on_speak_letter)
        b.AppendSeparator()
        item(b, "&Insert text in braille...\tCtrl+Shift+I", self.on_insert_braille)
        item(b, "Braille &information (pages, lines, problems)\tCtrl+Shift+F", self.on_braille_info)
        b.AppendSeparator()
        item(b, "Show the document in &braille\tCtrl+Shift+B", self.on_braille_preview)
        item(b, "&Back-translate into a Unicode document\tCtrl+Shift+T", self.on_back_translate)
        item(b, "&Reformat the BRF file to the page setup", self.on_reformat)
        mb.Append(b, "&Braille")

        t = wx.Menu()
        item(t, "&Batch convert to braille...\tCtrl+B", self.on_batch)
        if sys.platform == "win32":
            t.AppendSeparator()
            item(t, "&Add \"Convert to BRF\" to the Explorer context menu", self.on_shell_register)
            item(t, "&Remove it from the Explorer context menu", self.on_shell_unregister)
        t.AppendSeparator()
        item(t, "&Settings (preferences)...\tCtrl+Shift+O", self.on_settings)
        mb.Append(t, "&Tools")

        h = wx.Menu()
        item(h, "&User guide\tF1", self.on_help)
        item(h, "ಬಳಕೆದಾರ ಕೈಪಿಡಿ (&Kannada user guide)\tShift+F1", lambda ev: self.on_help(ev, "kn"))
        item(h, "&Keyboard commands", self.on_keys)
        item(h, "&About BRF Editor", self.on_about)
        mb.Append(h, "&Help")
        self.SetMenuBar(mb)

    def text_menu(self) -> list:
        """The menu of the Applications key, Shift+F10 and right click in the text of the open file: the
        commands of the menu bar that are about the text at the cursor."""
        tab = self.tab
        if not tab:
            return []
        text, brf_file = tab.text, tab.kind == "brf"
        start, end = text.GetSelection()
        edit, chosen = text.IsEditable(), start != end
        speak = [("Speak the &line in the language\tF5", lambda: self.on_speak_line(None)),
                 ("Speak the &word in the language\tF6", lambda: self.on_speak_word(None)),
                 ("Speak the &dots of the cell\tF7", lambda: self.on_speak_cell(None)),
                 ("Speak the le&tter in the language\tF8", lambda: self.on_speak_letter(None))]
        menu = [("&Undo\tCtrl+Z", text.Undo, text.CanUndo()), ("&Redo\tCtrl+Y", text.Redo, text.CanRedo()), None,
                ("Cu&t\tCtrl+X", text.Cut, edit and chosen), ("&Copy\tCtrl+C", text.Copy, chosen),
                ("&Paste\tCtrl+V", text.Paste, edit), ("Select a&ll\tCtrl+A", text.SelectAll), None]
        if brf_file:
            views = (("ascii", "Braille &ASCII\tCtrl+1"), ("dots", "Braille &dots\tCtrl+2"),
                     ("translated", "&Language text\tCtrl+3"))
            menu += speak + [None,
                             ("&View", [(label, lambda v=view: self.set_view(v), tab.view != view)
                                        for view, label in views]),
                             ("&Insert text in braille...\tCtrl+Shift+I", lambda: self.on_insert_braille(None)),
                             ("&Back-translate into a Unicode document\tCtrl+Shift+T",
                              lambda: self.on_back_translate(None))]
        else:
            menu += speak[:1] + [("Show the document in &braille\tCtrl+Shift+B", lambda: self.on_braille_preview(None)),
                                 ("&Export as BRF...\tCtrl+E", lambda: self.on_export_brf(None))]
        return menu + [("Turn &six-key input off\tCtrl+Shift+K" if tab.sixkey else
                        "Turn &six-key input on\tCtrl+Shift+K", lambda: self.on_sixkey(None)),
                       ("Insert page break\tCtrl+Enter", lambda: self.on_page_break(None), edit), None,
                       ("&Find...\tCtrl+F", lambda: self.on_find(None)),
                       ("&Go to page...\tCtrl+G" if brf_file else "&Go to line...\tCtrl+L",
                        lambda: self.on_goto_page(None) if brf_file else self.on_goto_line(None)),
                       ("W&here am I\tF2", lambda: self.on_where(None))]

    # ------------------------------------------------------------------ tabs
    @property
    def tab(self):
        i = self.book.GetSelection()
        return self.book.GetPage(i) if i >= 0 else None

    def tabs(self):
        return [self.book.GetPage(i) for i in range(self.book.GetPageCount())]

    def add_tab(self, tab) -> None:
        self.book.AddPage(tab, tab.title(), select=True)
        tab.text.SetFocus()
        self.update_titles()
        self.update_status()

    def new_tab(self, cls, **kw):
        tab = cls(self.book, self, **kw)
        if not tab.path:
            if not tab.untitled_name:
                self.untitled[tab.kind] += 1
                n = self.untitled[tab.kind]
                tab.untitled_name = f"Untitled {n}.brf" if tab.kind == "brf" else f"Untitled document {n}"
            tab.modified = tab.modified
        self.add_tab(tab)
        speech.speak(("New BRF file " if tab.kind == "brf" else "New document ") + tab.title(), interrupt=False)
        return tab

    def open_path(self, path: Path) -> bool:
        path = Path(path)
        for i, t in enumerate(self.tabs()):
            if t.path and os.path.normcase(str(t.path)) == os.path.normcase(str(path)):
                self.book.SetSelection(i)
                t.text.SetFocus()
                return True
        try:
            wx.BeginBusyCursor()
            ext = path.suffix.lower()
            if ext in (".brf", ".brl", ".pef") or ext not in documents.OPEN_EXTENSIONS or (
                    ext == ".txt" and brf.looks_like_braille(documents.read_text_file(path))):
                tab = BrfTab(self.book, self, path=path)
                if ext == ".pef":
                    tab.path = None                   # PEF is saved as a new BRF file
                    tab.untitled_name = path.stem + ".brf"
            else:
                tab = UnicodeTab(self.book, self, path=path)
        except (OSError, ValueError, documents.DocumentError, lou.LouisError) as e:
            wx.EndBusyCursor()
            wx.MessageBox(f"{path.name} could not be opened.\n\n{e}", APP_NAME, wx.ICON_ERROR)
            return False
        wx.EndBusyCursor()
        self.add_tab(tab)
        self.history.AddFileToHistory(str(path))
        self.settings.add_recent(str(path))
        return True

    def on_page_changed(self, evt):
        evt.Skip()
        wx.CallAfter(self.update_titles)
        wx.CallAfter(self.update_status)

    def update_titles(self) -> None:
        for i, t in enumerate(self.tabs()):
            if self.book.GetPageText(i) != t.title():
                self.book.SetPageText(i, t.title())
        tab = self.tab
        if tab:
            self.SetTitle(f"{tab.title()} - {APP_NAME}")
            self.close_item.SetItemLabel("&Close BRF file\tCtrl+W" if tab.kind == "brf" else "&Close document\tCtrl+W")
            mb = self.GetMenuBar()
            if tab.kind == "brf":
                mb.Check(self.ids[tab.view], True)
            mb.Check(self.ids["sixkey"], tab.sixkey)
        else:
            self.SetTitle(APP_NAME)

    def update_status(self) -> None:
        tab = self.tab
        if not tab:
            self.SetStatusText("", 0)
            self.SetStatusText("", 1)
            return
        try:
            self.SetStatusText(tab.status(), 0)
        except Exception:
            log.exception("status")
        six = "six-key on" if tab.sixkey else "six-key off"
        self.SetStatusText(f"{language_name(tab.language)}, {six}", 1)

    def cycle(self, step: int) -> None:
        n = self.book.GetPageCount()
        if n > 1:
            self.book.SetSelection((self.book.GetSelection() + step) % n)
            self.tab.text.SetFocus()
            speech.speak(self.tab.title())

    # ------------------------------------------------------------------ file
    def on_open(self, _evt):
        with wx.FileDialog(self, "Open", wildcard=OPEN_WILDCARD,
                           style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST) as d:
            if d.ShowModal() == wx.ID_OK:
                for p in d.GetPaths():
                    self.open_path(Path(p))

    def on_recent(self, evt):
        path = self.history.GetHistoryFile(evt.GetId() - wx.ID_FILE1)
        if path:
            self.open_path(Path(path))

    def save_tab(self, tab, ask: bool = False) -> bool:
        if tab.kind == "brf":
            path = tab.path
            if ask or not path:
                path = self.ask_path("Save BRF file", BRF_WILDCARD, (tab.untitled_name or "braille.brf"),
                                     ".brf")
                if not path:
                    return False
            if not self.check_braille_layout(tab):
                return False
            fmt = {".brl": "brl", ".txt": "unicode"}.get(path.suffix.lower(), "brf")
            try:
                tab.save(path, fmt)
            except OSError as e:
                wx.MessageBox(f"Not saved: {e}", APP_NAME, wx.ICON_ERROR)
                return False
        else:
            path = tab.path
            if ask or not path:
                default = (tab.untitled_name or "document").rsplit(".", 1)[0] + tab.save_as_ext
                path = self.ask_path("Save document", SAVE_DOC_WILDCARD, default, ".txt", SAVE_DOC_EXTS,
                                     SAVE_DOC_EXTS.index(tab.save_as_ext) if tab.save_as_ext in SAVE_DOC_EXTS else 0)
                if not path:
                    return False
            try:
                tab.save(path)
            except (OSError, documents.DocumentError) as e:
                wx.MessageBox(f"Not saved: {e}", APP_NAME, wx.ICON_ERROR)
                return False
        self.history.AddFileToHistory(str(path))
        self.settings.add_recent(str(path))
        self.update_titles()
        speech.speak("Saved " + Path(path).name)
        return True

    def check_braille_layout(self, tab) -> bool:
        """Before a BRF file is saved: lines or pages that are too long would emboss differently.
        Returns False when the user cancels."""
        tab.sync_from_text()
        problems = brf.check_layout(tab.doc, tab.page)
        if not problems:
            return True
        r = wx.MessageBox(" ".join(problems) + "\n\nAn embosser or Duxbury would break these lines and pages "
                          "differently.\n\nYes: reformat the file to the page setup, then save.\n"
                          "No: save it as it is.\nCancel: do not save.", APP_NAME,
                          wx.YES_NO | wx.CANCEL | wx.ICON_WARNING)
        if r == wx.CANCEL:
            return False
        if r == wx.YES:
            self.reformat(tab)
        return True

    def ask_path(self, title, wildcard, default, ext, exts=None, index=0) -> Path | None:
        default_dir = str(self.tab.path.parent) if self.tab and self.tab.path else ""
        with wx.FileDialog(self, title, defaultDir=default_dir, defaultFile=default, wildcard=wildcard,
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as d:
            d.SetFilterIndex(index)
            if d.ShowModal() != wx.ID_OK:
                return None
            p = Path(d.GetPath())
            if exts:
                chosen = exts[d.GetFilterIndex()] if d.GetFilterIndex() < len(exts) else ext
                if p.suffix.lower() not in exts:
                    p = p.with_suffix(chosen)
            elif not p.suffix:
                p = p.with_suffix(ext)
            return p

    def on_save(self, _evt):
        if self.tab:
            self.save_tab(self.tab)

    def on_save_as(self, _evt):
        if self.tab:
            self.save_tab(self.tab, ask=True)

    def braille_of_tab(self, tab) -> brf.BrfDocument | None:
        if tab.kind == "brf":
            tab.sync_from_text()
            return tab.doc
        try:
            wx.BeginBusyCursor()
            tab.translator.left_out.clear()
            doc = tab.to_braille()
        except lou.LouisError as e:
            wx.MessageBox(str(e), APP_NAME, wx.ICON_ERROR)
            return None
        finally:
            wx.EndBusyCursor()
        msg = tab.translator.left_out_message()
        if msg and msg != getattr(tab, "_left_out_told", ""):
            tab._left_out_told = msg                    # told once for each document
            wx.MessageBox(msg + ".", APP_NAME, wx.ICON_WARNING)
        return doc

    def export(self, fmt: str | None) -> None:
        tab = self.tab
        if not tab:
            return
        if tab.kind == "doc" and tab.word:
            tab.flush_word()
        doc = self.braille_of_tab(tab)
        if doc is None:
            return
        stem = (tab.path.stem if tab.path else (tab.untitled_name or "braille").rsplit(".", 1)[0])
        if fmt == "brf":
            path = self.ask_path("Export as BRF", BRF_WILDCARD, stem + ".brf", ".brf")
        else:
            exts = [e for _, _, e in brf.EXPORT_FORMATS]
            path = self.ask_path("Export as braille", EXPORT_WILDCARD, stem + ".pef", ".pef", exts, 3)
            if path:
                fmt = next((k for k, _, e in brf.EXPORT_FORMATS if e == path.suffix.lower()), "brf")
                if fmt == "brf" and path.suffix.lower() == ".brl":
                    fmt = "brl"
        if not path:
            return
        try:
            brf.write(doc, path, fmt, tab.page, title=stem)
        except OSError as e:
            wx.MessageBox(f"Not saved: {e}", APP_NAME, wx.ICON_ERROR)
            return
        msg = f"Saved {path.name}: {len(doc.pages)} braille pages."
        self.SetStatusText(msg, 0)
        speech.speak(msg)

    def on_export_brf(self, _evt):
        self.export("brf")

    def on_export_other(self, _evt):
        self.export(None)

    def on_save_translated(self, _evt):
        tab = self.tab
        if not tab or tab.kind != "brf":
            wx.MessageBox("Open a BRF file first: this saves its language text as a document.", APP_NAME)
            return
        try:
            text = tab.translated_text()
        except lou.LouisError as e:
            wx.MessageBox(str(e), APP_NAME, wx.ICON_ERROR)
            return
        stem = tab.path.stem if tab.path else "document"
        path = self.ask_path("Save the language text", SAVE_DOC_WILDCARD, stem + ".txt", ".txt", SAVE_DOC_EXTS)
        if path:
            documents.save_document(path, text, "enter")
            speech.speak("Saved " + path.name)

    def on_page_setup(self, _evt):
        tab = self.tab
        if not tab:
            return
        with dialogs.PageSetupDialog(self, tab.page, f"Page setup: {tab.title()}") as d:
            if d.ShowModal() == wx.ID_OK:
                tab.page = d.panel.get()
                if tab.kind == "brf" and wx.MessageBox(
                        "Reformat this BRF file to the new page setup now?\n\nLines are joined into paragraphs "
                        "again and put on pages of the new size.", APP_NAME, wx.YES_NO | wx.ICON_QUESTION) == wx.YES:
                    self.reformat(tab)

    def confirm_close(self, tab) -> bool:
        if not tab.modified:
            return True
        r = wx.MessageBox(f"Save the changes to {tab.title().lstrip('*')}?", APP_NAME,
                          wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION)
        if r == wx.CANCEL:
            return False
        if r == wx.YES:
            return self.save_tab(tab)
        return True

    def close_tab(self, tab) -> bool:
        if not self.confirm_close(tab):
            return False
        i = self.tabs().index(tab)
        self.book.DeletePage(i)
        if self.book.GetPageCount():
            self.tab.text.SetFocus()
            speech.speak("Closed. " + self.tab.title(), interrupt=False)
        self.update_titles()
        self.update_status()
        return True

    def on_close_tab(self, _evt):
        if self.tab:
            self.close_tab(self.tab)

    def on_close_all(self, _evt):
        for t in list(self.tabs()):
            if not self.close_tab(t):
                return

    def on_close(self, evt):
        for t in list(self.tabs()):
            if evt.CanVeto() and not self.confirm_close(t):
                evt.Veto()
                return
            t.modified = False
        self.settings["window"] = {"size": list(self.GetSize())}
        try:
            self.settings.save()
        except OSError:
            log.exception("settings not saved")
        evt.Skip()

    # ------------------------------------------------------------------ edit
    def on_find(self, _evt, replace=False):
        tab = self.tab
        if not tab:
            return
        sel = tab.text.GetStringSelection()
        with dialogs.FindDialog(self, sel if sel and "\n" not in sel else self.find_text, replace) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            self.find_text = d.what.GetValue()
            self.find_case = d.case.GetValue()
            if replace:
                self.replace_all(d.with_.GetValue())
                return
            self.find_again(d.back.GetValue())

    def on_replace(self, evt):
        self.on_find(evt, replace=True)

    def find_again(self, backwards: bool) -> None:
        tab = self.tab
        if not tab or not self.find_text:
            self.on_find(None)
            return
        if tab.find(self.find_text, self.find_case, backwards):
            self.update_status()
            n = tab.caret_line()
            speech.speak(tab.line_text(n))
        else:
            speech.speak("Not found: " + self.find_text)
            self.SetStatusText("Not found: " + self.find_text, 0)

    def replace_all(self, new: str) -> None:
        tab = self.tab
        if not tab.text.IsEditable():
            wx.MessageBox("The language text view is read only. Switch to a braille view to edit.", APP_NAME)
            return
        value = tab.text.GetValue()
        if self.find_case:
            count = value.count(self.find_text)
            result = value.replace(self.find_text, new)
        else:
            import re
            rx = re.compile(re.escape(self.find_text), re.IGNORECASE)
            result, count = rx.subn(lambda m: new, value)
        if count:
            pos = tab.text.GetInsertionPoint()
            tab.text.SetValue(result)
            tab.text.SetInsertionPoint(min(pos, len(result)))
        msg = f"{count} replaced"
        self.SetStatusText(msg, 0)
        speech.speak(msg)

    def on_goto_page(self, _evt):
        tab = self.tab
        if not tab:
            return
        if tab.kind != "brf":
            self.on_goto_line(None)
            return
        total = tab.position()[2]
        with wx.TextEntryDialog(self, f"Page number (1 to {total}):", "Go to page") as d:
            if d.ShowModal() == wx.ID_OK:
                try:
                    n = int(d.GetValue().strip())
                except ValueError:
                    return
                if tab.goto_page(n):
                    self.update_status()
                    wx.CallAfter(speech.speak, tab.status())
                else:
                    wx.MessageBox(f"There is no page {n}.", APP_NAME)

    def on_goto_line(self, _evt):
        tab = self.tab
        if not tab:
            return
        total = tab.text.GetNumberOfLines()
        with wx.TextEntryDialog(self, f"Line number (1 to {total}):", "Go to line") as d:
            if d.ShowModal() == wx.ID_OK:
                try:
                    tab.goto_line(int(d.GetValue().strip()) - 1)
                except ValueError:
                    return
                self.update_status()

    def on_page_break(self, _evt):
        tab = self.tab
        if not tab or not tab.text.IsEditable():
            return
        if tab.kind == "brf":
            page = tab.position()[0]
            col = tab.caret_col()
            tab.text.WriteText(("" if col == 0 else "\n") + "§ page {}\n".format(page + 1))
            tab.sync_from_text()
            line = tab.caret_line()
            tab.render(keep_line=line)                # renumber the page marks
            tab.modified = True
            self.update_titles()
        else:
            tab.text.WriteText("\n" + documents.PAGE_BREAK_MARK + "\n")
        speech.speak("Page break")
        self.update_status()

    # ------------------------------------------------------------------ view
    def set_view(self, view: str) -> None:
        tab = self.tab
        if not tab or tab.kind != "brf":
            speech.speak("Views are for BRF files")
            self.update_titles()
            return
        if view == "translated" and not lou.available():
            wx.MessageBox(self.louis_error or "liblouis is not available.", APP_NAME, wx.ICON_ERROR)
            self.update_titles()
            return
        try:
            wx.BeginBusyCursor()
            tab.set_view(view)
        finally:
            wx.EndBusyCursor()
        self.update_titles()
        self.update_status()
        names = {"ascii": "Braille ASCII", "dots": "Braille dots", "translated": "Language text"}
        speech.speak(f"{names[view]}. {tab.status()}")

    def move_page(self, step: int) -> None:
        tab = self.tab
        if not tab or tab.kind != "brf":
            return
        page, _, total = tab.position()
        new = max(1, min(total, page + step))
        tab.goto_page(new)
        self.update_status()
        speech.speak(f"Page {new}")
        if tab.view != "translated" and self.settings["speak_line_translation"]:
            tab.speak_line()
        else:
            speech.speak(tab.line_text(tab.caret_line()), interrupt=False)

    def on_where(self, _evt):
        if self.tab:
            speech.speak(self.tab.status())
            self.update_status()

    # ------------------------------------------------------------------ braille
    def on_language(self, _evt):
        tab = self.tab
        current = tab.language if tab else self.settings["language"]
        with dialogs.LanguageDialog(self, current) as d:
            if d.ShowModal() == wx.ID_OK:
                key = d.get()
                if tab:
                    try:
                        wx.BeginBusyCursor()
                        tab.set_language(key)
                    finally:
                        wx.EndBusyCursor()
                self.settings["language"] = key
                self.update_status()
                speech.speak(language_name(key))

    def on_sixkey(self, _evt):
        tab = self.tab
        if not tab:
            return
        tab.sixkey = not tab.sixkey
        tab.engine.reset()
        if not tab.sixkey and tab.kind == "doc":
            tab.flush_word()
        extra = ""
        if tab.sixkey and tab.kind == "brf" and tab.view == "translated":
            tab.set_view("ascii")                   # the language view is read only
            extra = " Braille ASCII view."
        self.update_titles()
        self.update_status()
        if tab.sixkey:
            sk = self.settings["sixkey"]
            keys = " ".join(sk["keys"].get(str(i), "") for i in range(1, 7))
            speech.speak(f"Six-key input on. Keys {keys} are dots 1 to 6, {sk['backspace_key']} is backspace, "
                         f"{sk['enter_key']} is new line.{extra}")
        else:
            speech.speak("Six-key input off. Normal typing.")

    def on_speak_line(self, _evt):
        tab = self.tab
        if not tab:
            return
        if tab.kind == "brf":
            tab.speak_line()
        else:
            speech.speak(tab.line_text(tab.caret_line()) or "blank")

    def on_speak_word(self, _evt):
        tab = self.tab
        if tab and tab.kind == "brf":
            try:
                speech.speak(tab.word_at_caret() or "blank")
            except lou.LouisError as e:
                speech.speak(str(e))
        elif tab:
            pend = tab.pending_braille()
            if pend:
                speech.speak(tab.translator.to_text(pend))

    def on_speak_letter(self, _evt):
        tab = self.tab
        if tab and tab.kind == "brf":
            speech.speak(tab.letter_at_caret() or "no braille here")
        elif tab:
            pend = tab.pending_braille()
            speech.speak(tab.translator.letter_at(pend, len(pend) - 1) if pend else "no cells typed")

    def on_speak_cell(self, _evt):
        tab = self.tab
        if tab and tab.kind == "brf":
            speech.speak(tab.cell_at_caret() or "no braille here")
        elif tab:
            from .. import brl
            pend = tab.pending_braille()
            speech.speak(", ".join(brl.describe_cell(c) for c in pend) if pend else "no cells typed")

    def on_braille_preview(self, _evt):
        tab = self.tab
        if not tab or tab.kind != "doc":
            speech.speak("Open a Unicode document first")
            return
        doc = self.braille_of_tab(tab)
        if doc is None:
            return
        stem = tab.path.stem if tab.path else (tab.untitled_name or "document")
        new = BrfTab(self.book, self, doc=doc)
        new.untitled_name = stem + ".brf"
        new.page = dict(tab.page)
        new.set_language(tab.language)
        new.modified = True
        self.add_tab(new)
        speech.speak(f"{stem}.brf, {len(doc.pages)} braille pages")

    def on_back_translate(self, _evt):
        tab = self.tab
        if not tab or tab.kind != "brf":
            speech.speak("Open a BRF file first")
            return
        try:
            wx.BeginBusyCursor()
            text = tab.translated_text()
        except lou.LouisError as e:
            wx.MessageBox(str(e), APP_NAME, wx.ICON_ERROR)
            return
        finally:
            wx.EndBusyCursor()
        new = UnicodeTab(self.book, self, text=text)
        new.untitled_name = (tab.path.stem if tab.path else "document") + ".txt"
        new.set_language(tab.language)
        new.modified = True
        self.add_tab(new)

    def reformat(self, tab) -> None:
        tab.sync_from_text()
        tab.doc = brf.reflow(tab.doc, tab.page)
        tab.render(keep_line=0)
        tab.modified = True
        self.update_titles()
        self.update_status()
        speech.speak(f"Reformatted: {len(tab.doc.pages)} pages")

    def on_reformat(self, _evt):
        tab = self.tab
        if not tab or tab.kind != "brf":
            speech.speak("Open a BRF file first")
            return
        self.reformat(tab)

    def on_insert_braille(self, _evt):
        tab = self.tab
        if not tab or tab.kind != "brf":
            speech.speak("Open a BRF file first")
            return
        if not lou.available():
            wx.MessageBox(self.louis_error or "liblouis is not available.", APP_NAME, wx.ICON_ERROR)
            return
        with dialogs.InsertBrailleDialog(self, language_name(tab.language)) as d:
            if d.ShowModal() != wx.ID_OK or not d.text.GetValue().strip():
                return
            text, wrap = d.text.GetValue(), d.wrap.GetValue()
        if tab.view == "translated":
            tab.set_view("ascii")
            self.update_titles()
        try:
            lines = tab.braille_for_text(text, wrap)
        except lou.LouisError as e:
            wx.MessageBox(str(e), APP_NAME, wx.ICON_ERROR)
            return
        tab.insert_braille_lines(lines)
        self.update_status()
        speech.speak(f"Inserted {len(lines)} braille lines")

    def on_braille_info(self, _evt):
        tab = self.tab
        if not tab:
            return
        if tab.kind == "brf":
            tab.sync_from_text()
            doc = tab.doc
        else:
            doc = self.braille_of_tab(tab)
            if doc is None:
                return
        p = dict(tab.page)
        cells = sum(len(l.rstrip(brf.BLANK)) for l in doc.all_lines())
        problems = brf.check_layout(doc, p)
        text = (f"{len(doc.pages)} braille pages, {doc.line_count} lines, {cells} cells.\n"
                f"Page setup: {p.get('cells_per_line', 40)} cells per line, {p.get('lines_per_page', 25)} lines per page.\n"
                f"Language: {language_name(tab.language)}.\n"
                + (" ".join(problems) if problems else "Every line and page fits the page setup."))
        wx.MessageBox(text, "Braille information")

    def on_emboss(self, _evt):
        tab = self.tab
        if not tab:
            return
        if not emboss.available():
            wx.MessageBox("Embossing works on Windows, with the embosser installed as a printer. You can also "
                          "export a BRF file and emboss it with Duxbury or the embosser's own program.", APP_NAME)
            return
        printers = emboss.printers()
        if not printers:
            wx.MessageBox("No printers are installed. Install the embosser's driver (or a Generic / Text Only "
                          "printer on the embosser's port) and try again.", APP_NAME, wx.ICON_WARNING)
            return
        if tab.kind == "brf" and not self.check_braille_layout(tab):
            return
        doc = self.braille_of_tab(tab)
        if doc is None:
            return
        em = self.settings.data.setdefault("emboss", {"printer": "", "copies": 1})
        printer = em.get("printer") if em.get("printer") in printers else emboss.default_printer()
        with dialogs.EmbossDialog(self, printers, printer, len(doc.pages), int(em.get("copies", 1))) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            printer = dialogs._value(d.printer)
            copies, first, last = d.copies.GetValue(), d.first.GetValue(), d.last.GetValue()
        em.update({"printer": printer, "copies": copies})
        part = emboss.page_range(doc, first, last)
        title = tab.path.stem if tab.path else (tab.untitled_name or "Braille")
        try:
            wx.BeginBusyCursor()
            emboss.send(printer, emboss.braille_bytes(part, tab.page, copies), title)
        except emboss.EmbossError as e:
            wx.EndBusyCursor()
            wx.MessageBox(str(e), APP_NAME, wx.ICON_ERROR)
            return
        wx.EndBusyCursor()
        msg = f"Sent {len(part.pages)} pages to {printer}" + (f", {copies} copies" if copies > 1 else "")
        self.SetStatusText(msg, 0)
        speech.speak(msg)

    # ------------------------------------------------------------------ tools
    def on_batch(self, _evt):
        with dialogs.BatchDialog(self, self.settings) as d:
            if d.ShowModal() != wx.ID_OK or not d.files:
                return
            opts = d.options()
            if d.save_defaults.GetValue():
                self.settings["batch"].update(opts)
                self.settings.save()
            run_batch(self, d.files, self.settings, opts)

    def on_shell_register(self, _evt):
        from .. import shell
        try:
            shell.register()
        except OSError as e:
            wx.MessageBox(f"Could not change the context menu: {e}", APP_NAME, wx.ICON_ERROR)
            return
        wx.MessageBox("Done. In Windows Explorer, select documents or a folder, open the context menu "
                      "(on Windows 11: Show more options) and choose \"Convert to BRF with BRF Editor\". "
                      "It is also in the Send to menu.", APP_NAME)

    def on_shell_unregister(self, _evt):
        from .. import shell
        try:
            shell.unregister()
        except OSError as e:
            wx.MessageBox(f"Could not change the context menu: {e}", APP_NAME, wx.ICON_ERROR)
            return
        wx.MessageBox("Removed from the Explorer context menu and Send to.", APP_NAME)

    def on_settings(self, _evt):
        with dialogs.SettingsDialog(self, self.settings, sys.platform == "win32") as d:
            while True:
                if d.ShowModal() != wx.ID_OK:
                    return
                problem = d.validate_keys()
                if not problem:
                    break
                wx.MessageBox(problem, APP_NAME, wx.ICON_WARNING)
            d.apply()
        self.settings.save()
        for t in self.tabs():
            t.configure_sixkey()
            t._translator = None
        self.update_status()
        speech.speak("Settings saved")

    def on_help(self, _evt, lang: str = "en"):
        guide = BUNDLE_DIR / "docs" / ("user-guide-kn.html" if lang == "kn" else "user-guide.html")
        if guide.is_file():
            webbrowser.open(guide.as_uri())
        else:
            self.on_keys(None)

    def on_keys(self, _evt):
        tab = UnicodeTab(self.book, self, text=KEYS_HELP)
        tab.untitled_name = "Keyboard commands"
        tab.text.SetEditable(False)
        self.add_tab(tab)

    def on_about(self, _evt):
        lv = lou.version() if lou.available() else "not found"
        where = str(lou.library_path() or "")
        wx.MessageBox(f"{APP_NAME} {APP_VERSION}\n\nAn accessible braille (BRF) reader, editor and converter.\n"
                      f"Braille translation: liblouis {lv}\n{where}\n\nLicence: GNU GPL version 3. "
                      "liblouis is under the GNU LGPL.", f"About {APP_NAME}")


def run_batch(parent, files, settings, opts=None) -> list:
    """Convert with a progress window that the screen reader reads; returns the results."""
    files = list(files)
    progress = wx.ProgressDialog("Converting to braille", "Starting...", maximum=max(1, len(files)), parent=parent,
                                 style=wx.PD_APP_MODAL | wx.PD_CAN_ABORT | wx.PD_AUTO_HIDE | wx.PD_ELAPSED_TIME)

    def step(i, total, path):
        keep, _ = progress.Update(i, f"{i + 1} of {total}: {Path(path).name}")
        wx.YieldIfNeeded()
        return keep

    try:
        results = batch.convert_all(files, settings, step, opts)
    finally:
        progress.Destroy()
    text = batch.summary(results)
    speech.speak(text.splitlines()[0])
    wx.MessageBox(text, "Batch conversion", wx.ICON_INFORMATION if all(not r.error for r in results) else wx.ICON_WARNING)
    return results
