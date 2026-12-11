"""Languages and their liblouis tables; text <-> braille cells for one language."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from . import indic, lou

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Language:
    key: str
    name: str            # shown in lists: English name and the name in its own script
    tables: tuple        # liblouis table files, the first that exists is used
    script: str = ""     # Indian script for digit handling ("" for others)
    danda: bool = False  # a full stop after a Devanagari letter is the danda (same cell, dots 256)


LANGUAGES = [
    Language("kn", "Kannada  ಕನ್ನಡ", ("kn.tbl", "ka-in-g1.utb"), "Kannada"),
    Language("sa", "Sanskrit  संस्कृतम्", ("sa.tbl", "sa-in-g1.utb"), "Devanagari", True),
    Language("hi", "Hindi  हिन्दी", ("hi.tbl", "hi-in-g1.utb"), "Devanagari", True),
    Language("mr", "Marathi  मराठी", ("mr.tbl", "mr-in-g1.utb"), "Devanagari", True),
    Language("ne", "Nepali  नेपाली", ("ne.tbl", "np-in-g1.utb"), "Devanagari", True),
    Language("te", "Telugu  తెలుగు", ("te.tbl", "te-in-g1.utb"), "Telugu"),
    Language("ta", "Tamil  தமிழ்", ("ta.tbl", "ta-ta-g1.ctb"), "Tamil"),
    Language("ml", "Malayalam  മലയാളം", ("ml.tbl", "ml-in-g1.utb"), "Malayalam"),
    Language("bn", "Bengali  বাংলা", ("bn.tbl", "be-in-g1.utb"), "Bengali"),
    Language("gu", "Gujarati  ગુજરાતી", ("gu.tbl", "gu-in-g1.utb"), "Gujarati"),
    Language("pa", "Punjabi  ਪੰਜਾਬੀ", ("pa.tbl", "pu-in-g1.utb"), "Gurmukhi"),
    Language("or", "Odia  ଓଡ଼ିଆ", ("or.tbl", "or-in-g1.utb"), "Oriya"),
    Language("en-ueb1", "English, Unified English Braille grade 1 (uncontracted)", ("en-ueb-g1.ctb",)),
    Language("en-ueb2", "English, Unified English Braille grade 2 (contracted)", ("en-ueb-g2.ctb",)),
    Language("en-us1", "English, US EBAE grade 1 (uncontracted)", ("en-us-g1.ctb",)),
    Language("en-us2", "English, US EBAE grade 2 (contracted)", ("en-us-g2.ctb",)),
    Language("en-in", "English (India) grade 1", ("en-in-g1.ctb",)),
]
BY_KEY = {lang.key: lang for lang in LANGUAGES}


def language(key: str) -> Language:
    """A language by key; "table:<file>" is any liblouis table the user picked."""
    if key in BY_KEY:
        return BY_KEY[key]
    if key.startswith("table:"):
        f = key[6:]
        return Language(key, f"Table {f}", (f,))
    return BY_KEY["kn"]


def language_choices() -> list[tuple[str, str]]:
    """[(key, name)] of the built-in languages whose table exists, then every other table."""
    out = []
    for lang in LANGUAGES:
        out.append((lang.key, lang.name))
    try:
        known = {t for lang in LANGUAGES for t in lang.tables}
        out += [(f"table:{f}", f"{name} ({f})") for f, name in lou.list_tables() if f not in known]
    except lou.LouisError:
        pass
    return out


def language_name(key: str) -> str:
    return language(key).name


_SPACE_RUN = re.compile(r"[ \t ]+")


class Translator:
    """Translates for one language; digits is "western" or "native" for back-translated text."""

    def __init__(self, key: str, digits: str = "western"):
        self.lang = language(key)
        self.digits = digits
        self._table: str | None = None

    @property
    def table(self) -> str:
        if self._table is None:
            for t in self.lang.tables:
                if lou.table_exists(t):
                    self._table = t
                    break
            else:
                raise lou.LouisError(f"No liblouis table for {self.lang.name} "
                                     f"(looked for {', '.join(self.lang.tables)}).")
        return self._table

    # text -> braille ------------------------------------------------------
    def to_cells(self, text: str) -> str:
        """Text (one paragraph or line) -> Unicode braille; spaces are U+2800."""
        text = _SPACE_RUN.sub(" ", text.replace("\r", "").replace("\n", " ")).strip()
        if not text:
            return ""
        return lou.translate_cells(self.table, text)

    # braille -> text ------------------------------------------------------
    def to_text(self, cells: str) -> str:
        """Unicode braille or Braille ASCII (one line) -> text in the language."""
        from . import brl
        cells = brl.to_unicode(cells)
        if not cells.strip("⠀ "):
            return ""
        text, pos = lou.back_translate_cells(self.table, cells)
        text = indic.fix(text, pos, cells)
        if self.lang.danda:
            text = indic.dandas(text)
        if self.digits == "western":
            text = indic.western_digits(text)
        elif self.lang.script:
            text = indic.native_digits(text, self.lang.script)
        return text

    def lines_to_text(self, lines: list[str]) -> list[str]:
        return [self.to_text(line) for line in lines]
