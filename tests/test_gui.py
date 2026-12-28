"""The window, driven from code: open a BRF file, switch views, move by pages, type with
six-key input, export and back-translate. Skipped without wxPython or a display."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("BRFEDITOR_HOME", tempfile.mkdtemp(prefix="brfeditor-gui-"))

try:
    import wx
except ImportError:
    wx = None

from brfeditor import brf, documents, lou, speech  # noqa: E402

CAN_RUN = wx is not None and (sys.platform == "win32" or os.environ.get("DISPLAY")) and lou.available()


@unittest.skipUnless(CAN_RUN, "needs wxPython, a display and liblouis")
class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from brfeditor.config import Settings
        from brfeditor.gui.main import MainFrame
        from brfeditor.translator import Translator
        cls.tmp = Path(tempfile.mkdtemp())
        text = "# ಕನ್ನಡ\n" + "\n".join(["ಕನ್ನಡ ಭಾಷೆ ಸುಂದರವಾಗಿದೆ. ಇದು ದ್ರಾವಿಡ ಭಾಷೆಗಳಲ್ಲಿ ಒಂದು. " * 3] * 30)
        cls.doc = brf.layout(documents.text_to_blocks(text), Translator("kn").to_cells, {})
        cls.brf_path = cls.tmp / "kannada.brf"
        brf.write(cls.doc, cls.brf_path)
        cls.app = wx.App(False)
        settings = Settings(cls.tmp / "settings.json")
        settings["language"] = "kn"
        settings["view"] = "translated"
        cls.frame = MainFrame(settings, [cls.brf_path])
        cls.frame.Show()

    @classmethod
    def tearDownClass(cls):
        for t in cls.frame.tabs():
            t.modified = False
        cls.frame.Close(force=True)
        wx.CallAfter(cls.app.ExitMainLoop)
        cls.app.MainLoop()

    def brf_tab(self):
        for i, t in enumerate(self.frame.tabs()):
            if t.kind == "brf" and t.path == self.brf_path:
                self.frame.book.SetSelection(i)
                return t
        self.fail("BRF tab missing")

    def test_views_and_pages(self):
        t = self.brf_tab()
        self.frame.set_view("translated")
        self.assertEqual(t.view, "translated")
        self.assertIn("ಕನ್ನಡ ಭಾಷೆ", t.text.GetValue())
        self.frame.set_view("ascii")
        self.assertIn("k@nn$", t.text.GetValue())
        self.assertTrue(t.goto_page(3))
        self.assertEqual(t.position()[:2], (3, 1))
        self.frame.move_page(1)
        self.assertEqual(t.position()[0], 4)
        t.speak_line()
        self.assertIn("ಭಾಷೆ", speech.spoken[-1] + speech.spoken[-2])
        self.frame.set_view("dots")
        self.assertEqual(t.position()[0], 4)
        self.assertTrue(all(0x2800 <= ord(c) <= 0x28FF for c in t.line_text(t.caret_line())))
        self.frame.set_view("translated")
        self.assertFalse(t.text.IsEditable())
        self.assertEqual(t.position()[2], len(self.doc.pages))

    def test_save_keeps_the_file(self):
        t = self.brf_tab()
        self.frame.set_view("ascii")
        out = self.tmp / "copy.brf"
        t.save(out)
        self.assertEqual(out.read_bytes(), self.brf_path.read_bytes())
        t.path = self.brf_path

    def test_sixkey_in_brf(self):
        from brfeditor.gui.tabs import BrfTab
        tab = self.frame.new_tab(BrfTab)
        self.frame.set_view("ascii")
        tab.sixkey = True
        for keys in ("FD", "F"):                # b, a
            for k in keys:
                tab.engine.key_down(k)
            res = None
            for k in keys:
                res = tab.engine.key_up(k) or res
            tab.sixkey_event(*res)
        self.assertEqual(tab.text.GetValue(), "ba")
        tab.modified = False
        self.frame.close_tab(tab)

    def test_letter_of_the_language_is_spoken(self):
        from brfeditor.gui.tabs import BrfTab
        from brfeditor.translator import Translator
        tab = self.frame.new_tab(BrfTab)
        tab.set_language("kn")
        tab.text.SetValue(brf.brl.unicode_to_ascii(Translator("kn").to_cells("ಗುಣಿ ಕಾಣದ")))
        tab.text.SetInsertionPoint(7)                   # the cell of ಣ in ಕಾಣದ
        self.assertEqual(tab.letter_at_caret(), "ಣ")
        tab.after_move(False)
        self.assertEqual(speech.spoken[-1], "ಣ")
        tab.text.SetInsertionPoint(4)
        self.assertEqual(tab.letter_at_caret(), "space")
        # one setting for the arrow keys, in the ASCII view and the dots view
        for view in ("ascii", "dots"):
            self.frame.set_view(view)
            tab.text.SetInsertionPoint(7)
            tab.settings["speak_letter_on_move"] = False
            speech.spoken.clear()
            tab.after_move(False)
            self.assertEqual(speech.spoken, [], view)
            tab.settings["speak_letter_on_move"] = True
            tab.after_move(False)
            self.assertEqual(speech.spoken[-1:], ["ಣ"], view)
        tab.sixkey = True
        self.frame.set_view("ascii")
        tab.text.SetInsertionPointEnd()
        tab.sixkey_event("cell", 0b1)                    # dot 1: ಅ
        self.assertTrue(speech.spoken[-1].startswith("ಅ"), speech.spoken[-1])
        tab.modified = False
        self.frame.close_tab(tab)

    def test_new_brf_file_can_be_typed_in(self):
        from brfeditor.gui.tabs import BrfTab
        tab = self.frame.new_tab(BrfTab)
        self.assertEqual(tab.view, "ascii")             # not the read-only language view
        self.assertTrue(tab.text.IsEditable())
        tab.text.WriteText("hello")
        self.assertEqual(tab.text.GetValue(), "hello")
        tab.modified = False
        self.frame.close_tab(tab)

    def test_typing_in_language_view_switches_to_braille_ascii(self):
        t = self.brf_tab()
        self.frame.set_view("translated")
        self.assertFalse(t.text.IsEditable())
        nav = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
        nav.SetKeyCode(wx.WXK_DOWN)
        t.on_key_down(nav)                              # moving keeps the view
        self.assertEqual(t.view, "translated")
        key = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
        key.SetKeyCode(ord("A"))
        key.SetUnicodeKey(ord("a"))
        t.on_key_down(key)
        self.assertEqual(t.view, "ascii")
        self.assertTrue(t.text.IsEditable())
        self.assertIn("read only", speech.spoken[-1])
        self.assertEqual(self.frame.GetMenuBar().IsChecked(self.frame.ids["ascii"]), True)
        self.frame.set_view("translated")

    def test_kannada_typed_in_braille_view_becomes_braille(self):
        from brfeditor.gui.tabs import BrfTab
        from brfeditor.translator import Translator
        tab = self.frame.new_tab(BrfTab)
        tab.set_language("kn")
        tab.text.SetValue("ಕನ್ನಡ ಭಾಷೆ\nnext")
        self.assertTrue(tab.convert_line(0))
        expected = brf.brl.unicode_to_ascii(Translator("kn").to_cells("ಕನ್ನಡ ಭಾಷೆ"))
        self.assertEqual(tab.line_text(0), expected)
        self.assertEqual(tab.line_text(1), "next")
        self.assertFalse(tab.convert_line(1))                 # braille ASCII stays as it is
        tab.text.SetValue("ಕಮಲ")
        tab.sync_from_text()                                   # saving translates what is left too
        self.assertEqual(tab.doc.pages[0][0], Translator("kn").to_cells("ಕಮಲ"))
        tab.modified = False
        self.frame.close_tab(tab)

    def test_insert_text_in_braille(self):
        from brfeditor.gui.tabs import BrfTab
        tab = self.frame.new_tab(BrfTab)
        tab.set_language("kn")
        lines = tab.braille_for_text("ಕನ್ನಡ " * 30)
        self.assertGreater(len(lines), 1)
        self.assertTrue(all(len(l) <= 40 for l in lines))
        tab.text.SetValue("x")
        tab.text.SetInsertionPointEnd()
        tab.insert_braille_lines(lines)
        self.assertEqual(tab.text.GetNumberOfLines(), len(lines) + 1)
        tab.modified = False
        self.frame.close_tab(tab)

    def test_open_pef_and_braille_text(self):
        d = brf.BrfDocument([["⠁⠃⠉"], ["⠙⠑"]])
        for name, fmt in (("book.pef", "pef"), ("book.txt", "unicode")):
            p = self.tmp / name
            brf.write(d, p, fmt)
            self.assertTrue(self.frame.open_path(p))
            tab = self.frame.tab
            self.assertEqual(tab.kind, "brf")
            tab.sync_from_text()
            self.assertEqual(tab.doc.pages, d.pages)
            tab.modified = False
            self.frame.close_tab(tab)

    def test_sixkey_in_document_gives_kannada(self):
        from brfeditor.gui.tabs import UnicodeTab
        from brfeditor.translator import Translator
        tab = self.frame.new_tab(UnicodeTab)
        tab.set_language("kn")
        tab.sixkey = True
        for c in Translator("kn").to_cells("ಕನ್ನಡ"):
            tab.sixkey_event("cell", ord(c) - 0x2800)
        tab.sixkey_event("space", 0)
        self.assertEqual(tab.text.GetValue(), "ಕನ್ನಡ ")
        tab.sixkey_event("backspace", 0)
        self.assertEqual(tab.text.GetValue(), "ಕನ್ನಡ")
        doc = tab.to_braille()
        self.assertEqual(len(doc.pages), 1)
        self.frame.on_braille_preview(None)
        self.assertEqual(self.frame.tab.kind, "brf")
        self.frame.on_back_translate(None)
        self.assertEqual(self.frame.tab.text.GetValue().strip(), "ಕನ್ನಡ")
        for t in list(self.frame.tabs())[1:]:
            t.modified = False
            self.frame.close_tab(t)

    def test_enter_and_signs_in_every_way_in(self):
        from brfeditor.gui.tabs import BrfTab, UnicodeTab
        from brfeditor.translator import Translator
        text = "ಮೊದಲ ಸಾಲು (ಅ)\nಎರಡನೆಯ ಸಾಲು\n\nಹೊಸ ಪ್ಯಾರಾ 50%"
        tr = Translator("kn")
        want = [tr.to_cells(t) for t in ("ಮೊದಲ ಸಾಲು (ಅ)", "ಎರಡನೆಯ ಸಾಲು", "ಹೊಸ ಪ್ಯಾರಾ 50%")]
        blank = brf.BLANK
        # typed, opened from .txt, and inserted into a BRF file: Enter gives a new line, not a paragraph
        tab = self.frame.new_tab(UnicodeTab)
        tab.set_language("kn")
        tab.text.WriteText(text)
        p = self.tmp / "lines.txt"
        p.write_text(text, encoding="utf-8")
        self.assertTrue(self.frame.open_path(p))
        opened = self.frame.tab
        opened.set_language("kn")
        for t in (tab, opened):
            t.page = dict(t.page, page_numbers="none")
            self.assertEqual(t.to_braille().pages, [[blank * 2 + want[0], want[1], blank * 2 + want[2]]])
        b = self.frame.new_tab(BrfTab)
        b.set_language("kn")
        self.assertEqual(b.braille_for_text(text), [want[0], want[1], blank * 2 + want[2]])
        # a Word document: Enter is a paragraph, Shift+Enter a new line; and it is the same after saving here
        for ext in (".docx", ".rtf"):
            p = self.tmp / ("lines" + ext)
            documents.save_document(p, text, "enter")
            self.assertTrue(self.frame.open_path(p))
            word = self.frame.tab
            word.set_language("kn")
            word.page = dict(word.page, page_numbers="none")
            pages = word.to_braille().pages
            self.assertEqual(pages, [[blank * 2 + want[0], want[1], blank * 2 + want[2]]], ext)
            word.save(p)
            self.assertEqual([x.kind for x in documents.open_document(p)], ["para", "line", "para"], ext)
        # and back into text
        self.frame.book.SetSelection(self.frame.tabs().index(opened))
        opened.page = self.frame.settings.page()
        self.frame.on_braille_preview(None)
        self.assertTrue(self.frame.tab.doc.pages[0][0].endswith(brf.brl.ascii_to_unicode("#a")))     # number at the top right
        self.frame.on_back_translate(None)
        self.assertEqual(self.frame.tab.text.GetValue().strip(), text)
        for t in list(self.frame.tabs())[1:]:
            t.modified = False
            self.frame.close_tab(t)

    def test_danda_setting_reaches_the_braille(self):
        from brfeditor.gui import dialogs
        from brfeditor.gui.tabs import UnicodeTab
        tab = self.frame.new_tab(UnicodeTab)
        tab.set_language("sa")
        tab.text.WriteText("रामः वनं गच्छति ।")
        for skip in (True, False):
            d = dialogs.SettingsDialog(self.frame, self.frame.settings, False)
            d.skip_danda.SetValue(skip)
            d.apply()
            d.Destroy()
            for t in self.frame.tabs():
                t._translator = None                # as Settings does
            line = [l for l in tab.to_braille().pages[0] if l.strip(brf.BLANK)][-1]
            self.assertEqual(line.endswith(brf.BLANK + "⠲"), not skip, line)
        tab.modified = False
        self.frame.close_tab(tab)

    def test_open_documents(self):
        p = self.tmp / "doc.docx"
        documents.save_document(p, "# ಶೀರ್ಷಿಕೆ\nಪಠ್ಯ")
        self.assertTrue(self.frame.open_path(p))
        tab = self.frame.tab
        self.assertEqual(tab.kind, "doc")
        self.assertEqual(tab.text.GetValue(), "# ಶೀರ್ಷಿಕೆ\nಪಠ್ಯ")
        tab.modified = False
        self.frame.close_tab(tab)

    def test_dialogs_build(self):
        from brfeditor.gui import dialogs
        for make in (lambda: dialogs.SettingsDialog(self.frame, self.frame.settings, False),
                     lambda: dialogs.PageSetupDialog(self.frame, {}),
                     lambda: dialogs.LanguageDialog(self.frame, "kn"),
                     lambda: dialogs.BatchDialog(self.frame, self.frame.settings),
                     lambda: dialogs.FindDialog(self.frame, "x", True)):
            d = make()
            if isinstance(d, dialogs.SettingsDialog):
                d.apply()
                self.assertEqual(d.validate_keys(), "")
            if isinstance(d, dialogs.PageSetupDialog):
                self.assertEqual(d.panel.get()["cells_per_line"], 40)
            d.Destroy()


@unittest.skipUnless(CAN_RUN and (os.environ.get("GITHUB_ACTIONS") or os.environ.get("MENU_TESTS")),
                     "presses real keys: set MENU_TESTS=1 to run it, and touch nothing meanwhile")
class ContextMenuTests(unittest.TestCase):
    def test_menus_of_the_applications_key(self):
        """Every menu, opened with real keys and clicks, in a program of its own: tests/context_menu_check.py."""
        import subprocess
        done = subprocess.run([sys.executable, "-u", str(Path(__file__).with_name("context_menu_check.py"))],
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=300)
        print(done.stdout.encode("ascii", "replace").decode())
        self.assertIn("ALL OK", done.stdout, (done.stdout[-5000:] + done.stderr[-2000:]).encode("ascii", "replace").decode())


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(wx is not None, "needs wxPython")
class GuideTests(unittest.TestCase):
    def test_both_guides_list_every_shortcut(self):
        import re
        from brfeditor.gui.main import KEYS_HELP
        keys = set(re.findall(r"\b(?:Ctrl|Shift|Alt)\+[A-Za-z0-9+]+|\bF\d\b", KEYS_HELP))
        docs = Path(__file__).resolve().parent.parent / "docs"
        for name in ("user-guide.html", "user-guide-kn.html"):
            text = (docs / name).read_text(encoding="utf-8")
            with self.subTest(guide=name):
                missing = [k for k in keys if k not in text]
                self.assertEqual(missing, [])
