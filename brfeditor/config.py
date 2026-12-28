"""Program constants, folders and the saved settings (one JSON file per user)."""
from __future__ import annotations

import copy
import json
import logging
import os
import sys
import threading
from pathlib import Path

APP_NAME = "BRF Editor"
APP_ID = "BrfEditor"
APP_VERSION = "2.5.0"
APP_PUBLISHER = "Computer-access"

log = logging.getLogger(__name__)

if getattr(sys, "frozen", False):           # PyInstaller build
    PROGRAM_DIR = Path(sys.executable).resolve().parent
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", PROGRAM_DIR))
else:
    PROGRAM_DIR = Path(__file__).resolve().parent.parent
    BUNDLE_DIR = PROGRAM_DIR


def user_dir() -> Path:
    """Folder for settings, spool files and the log."""
    env = os.environ.get("BRFEDITOR_HOME")
    if env:
        base = Path(env)
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home()) / APP_NAME
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "brfeditor"
    base.mkdir(parents=True, exist_ok=True)
    return base


# ----------------------------------------------------------------------
# settings
# ----------------------------------------------------------------------
PAGE_DEFAULTS = {
    "cells_per_line": 40,
    "lines_per_page": 25,
    "page_numbers": "top",           # top (right), bottom, none
    "number_first_page": True,
    "first_page_number": 1,
    "paragraph_indent": 2,           # blank cells before the first line of a paragraph (cell 3)
    "runover_indent": 0,
    "blank_line_between_paragraphs": False,
    "headings": "bana",              # bana: level 1 centred, 2 at cell 5, 3+ at cell 7; centred; left
    "blank_line_around_headings": True,
    "keep_page_breaks": True,        # a page break in the document starts a new braille page
    "letter_case": "lower",          # lower or upper letters in the BRF file
    "form_feed_at_end": True,
    "line_ending": "crlf",           # crlf or lf
}

DEFAULTS = {
    "version": 0,                    # of the settings file, see Settings._update
    "language": "kn",                # key of languages.LANGUAGES or "table:<file>"
    "digits": "western",             # numbers in back-translated text: western or native
    "page": dict(PAGE_DEFAULTS),
    "view": "translated",            # braille view of a BRF file: ascii, dots, translated
    "speak_line_translation": True,  # speak the language text of a braille line when the caret moves to it
    "speak_typed_cells": True,
    "speak_letter_on_move": True,    # arrow keys in the Braille ASCII and dots views speak the letter of the language
    "speak_typed_letter": True,      # each cell typed with six-key input speaks the letter of the language
    "speak_cell_on_move": False,     # speak the dots of the cell when the caret moves left or right in a braille view
    "skip_danda_space": False,       # a space before the full stop (danda) of Sanskrit, Hindi ... is not written in braille
    "translate_typed_text": True,    # text of the language typed in a braille view becomes braille when the line is left
    "emboss": {"printer": "", "copies": 1},
    "sixkey": {
        "enabled_at_start": False,
        "keys": {"1": "F", "2": "D", "3": "S", "4": "J", "5": "K", "6": "L"},
        "backspace_key": "A",
        "enter_key": ";",
    },
    "text_paragraphs": "enter",      # plain text: what Enter means (enter, line, blank), see documents.py
    "batch": {
        "language": "",              # empty: the language above
        "format": "brf",             # brf, brl, unicode, pef
        "output": "same",            # same (next to the file), subfolder, folder
        "subfolder": "BRF",
        "folder": "",
        "overwrite": False,
        "page": None,                # None: the page settings above
    },
    "recent_files": [],
    "window": {},
}

_lock = threading.Lock()


def _merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


VERSION = 1


class Settings:
    """Settings in settings.json; missing keys come from DEFAULTS."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else user_dir() / "settings.json"
        self.data = dict(copy.deepcopy(DEFAULTS), version=VERSION)
        self.load()

    def load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self.data = self._update(_merge(DEFAULTS, raw))
        except FileNotFoundError:
            pass
        except Exception:                      # a broken file must not stop the program
            log.exception("settings file could not be read; defaults used")

    @staticmethod
    def _update(data: dict) -> dict:
        """A file of an older version holds every setting, chosen or not.  Those that had the old default get the
        new one, once; what is chosen after that stays."""
        if data["version"] < 1:                # 2.6.0
            for page in (data["page"], data["batch"].get("page") or {}):
                if page.get("page_numbers") == "bottom":
                    page["page_numbers"] = "top"
            if data["text_paragraphs"] == "line":
                data["text_paragraphs"] = "enter"
        data["version"] = VERSION
        return data

    def save(self) -> None:
        with _lock:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.path)

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    def get(self, key, default=None):
        return self.data.get(key, default)

    def page(self) -> dict:
        return _merge(PAGE_DEFAULTS, self.data.get("page") or {})

    def batch_page(self) -> dict:
        b = self.data.get("batch") or {}
        return _merge(self.page(), b.get("page") or {}) if b.get("page") else self.page()

    def batch_language(self) -> str:
        return (self.data.get("batch") or {}).get("language") or self.data["language"]

    def add_recent(self, path: str) -> None:
        rec = [p for p in self.data.get("recent_files", []) if os.path.normcase(p) != os.path.normcase(path)]
        self.data["recent_files"] = ([path] + rec)[:10]
