"""The menus of the Applications key, Shift+F10 and the right click, run by test_gui.ContextMenuTests in its own
process: opens each one with real key presses and clicks, reads its lines and its place, and chooses some.
Prints "ALL OK" at the end when everything passed."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
os.environ["BRFEDITOR_HOME"] = tempfile.mkdtemp(prefix="brfeditor-menu-")

import menuprobe  # noqa: E402

menuprobe.orLeaveOut()

import wx  # noqa: E402

from brfeditor import brf, documents, speech  # noqa: E402
from brfeditor.config import Settings  # noqa: E402
from brfeditor.gui import dialogs  # noqa: E402
from brfeditor.gui.main import MainFrame  # noqa: E402
from brfeditor.gui.tabs import UnicodeTab  # noqa: E402
from brfeditor.translator import Translator  # noqa: E402

wrong, said = [], []
speech.speak = lambda text, *a, **k: said.append(text)
tmp = Path(tempfile.mkdtemp())
path = tmp / "kannada.brf"
brf.write(brf.layout(documents.text_to_blocks("ಕನ್ನಡ ಭಾಷೆ ಸುಂದರವಾಗಿದೆ.\nಎರಡನೆಯ ಸಾಲು."), Translator("kn").to_cells, {}), path)
app = wx.App(False)
settings = Settings(tmp / "settings.json")
settings["language"] = "kn"
settings["view"] = "ascii"
frame = MainFrame(settings, [path])
frame.Show()


def check(condition, name):
    print(("ok   " if condition else "FAIL ") + name, flush=True)
    if not condition:
        wrong.append(name)


def steps():
    yield 1.0
    frame.Raise()
    three = menuprobe.threeWays
    tab = frame.tab
    yield from three(check, "BRF file", tab.text, [
        "Paste", "Select all", "Speak the line", "Speak the dots", "View", "Insert text in braille", "Back-translate",
        "Turn six-key input", "Find", "Go to page", "Where am I"])
    said.clear()
    yield from menuprobe.openMenu("apps", choose="Speak the line")
    yield 0.2
    check(bool(said), f"Speak the line in the menu speaks: {said!a}")
    tab.text.SelectAll()
    menu = yield from menuprobe.openMenu("shift+f10")
    check(menu is not None and menu.has("Cut", "Copy"), f"with a selection: {menu!r}")
    frame.set_view("translated")
    yield 0.3
    menu = yield from menuprobe.openMenu("apps")
    check(menu is not None and menu.has("Speak the line", "View") and not menu.has("Paste"),
          f"language text, which cannot be typed in: {menu!r}")

    frame.new_tab(UnicodeTab)
    yield 0.3
    frame.tab.text.WriteText("text")
    yield from three(check, "Unicode document", frame.tab.text, [
        "Paste", "Select all", "Show the document in braille", "Export as BRF", "Go to line"])

    dlg = dialogs.LanguageDialog(frame, "kn")
    dlg.Show()
    yield 0.3
    yield from three(check, "languages", dlg.list, ["Choose this language"])
    dlg.Destroy()

    dlg = dialogs.BatchDialog(frame, settings)
    dlg.Show()
    dlg._add([str(path)] if path.suffix in documents.OPEN_EXTENSIONS else [])
    dlg.files.append("one.txt")
    dlg.list.Append("one.txt")
    dlg.list.SetSelection(0)
    yield 0.3
    yield from three(check, "documents to convert", dlg.list, ["Add files", "Add a folder", "Remove selected"])
    before = dlg.list.GetCount()
    yield from menuprobe.openMenu("apps", choose="Remove selected")
    check(dlg.list.GetCount() == before - 1, "Remove selected in the menu")
    dlg.Destroy()


def done(error):
    if error:
        print(error.encode("ascii", "replace").decode(), flush=True)
        wrong.append("stopped with an error")
    print("ALL OK" if not wrong else f"{len(wrong)} PROBLEM(S)", flush=True)
    os._exit(1 if wrong else 0)


wx.CallLater(300, lambda: menuprobe.run(steps(), done))
wx.CallLater(200000, lambda: done("the time ran out"))
app.MainLoop()
