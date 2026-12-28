"""Languages and their liblouis tables; text <-> braille cells for one language."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from . import indic, lou, symbols

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Language:
    key: str
    name: str            # shown in lists: English name and the name in its own script
    tables: tuple        # liblouis table files, the first that exists is used
    script: str = ""     # Indian script for digit handling ("" for others)
    danda: bool = False  # a full stop after a Devanagari letter is the danda (same cell, dots 256)
    first: tuple = ()    # BRF Editor's own tables (brfeditor/tables) read before the liblouis one: they win
    extra: tuple = ()    # and after it
    signs: str = "indic"  # how the signs of symbols.py are read: indic, english, contracted ("" = the table's own)


LANGUAGES = [
    Language("kn", "Kannada  ಕನ್ನಡ", ("kn.tbl", "ka-in-g1.utb"), "Kannada", first=("more-kn.cti",)),
    Language("sa", "Sanskrit  संस्कृतम्", ("sa.tbl", "sa-in-g1.utb"), "Devanagari", True),
    Language("hi", "Hindi  हिन्दी", ("hi.tbl", "hi-in-g1.utb"), "Devanagari", True),
    Language("mr", "Marathi  मराठी", ("mr.tbl", "mr-in-g1.utb"), "Devanagari"),   # Marathi writes "."
    Language("ne", "Nepali  नेपाली", ("ne.tbl", "np-in-g1.utb"), "Devanagari", True),
    Language("te", "Telugu  తెలుగు", ("te.tbl", "te-in-g1.utb"), "Telugu", first=("more-te.cti",)),
    Language("ta", "Tamil  தமிழ்", ("spaces.uti",), "Tamil",
             first=("tamil-6dot.cti",), extra=("bharati-punctuation.cti",)),
    Language("ml", "Malayalam  മലയാളം", ("ml.tbl", "ml-in-g1.utb"), "Malayalam", first=("more-ml.cti",)),
    Language("bn", "Bengali  বাংলা", ("bn.tbl", "be-in-g1.utb"), "Bengali"),
    Language("gu", "Gujarati  ગુજરાતી", ("gu.tbl", "gu-in-g1.utb"), "Gujarati", first=("more-gu.cti",)),
    Language("pa", "Punjabi  ਪੰਜਾਬੀ", ("pa.tbl", "pu-in-g1.utb"), "Gurmukhi"),
    Language("or", "Odia  ଓଡ଼ିଆ", ("or.tbl", "or-in-g1.utb"), "Oriya", True, first=("more-or.cti",)),
    Language("en-ueb1", "English, Unified English Braille grade 1 (uncontracted)", ("en-ueb-g1.ctb",), signs="english"),
    Language("en-ueb2", "English, Unified English Braille grade 2 (contracted)", ("en-ueb-g2.ctb",),
             extra=("symbols-ueb2.cti",), signs="contracted"),
    Language("en-us1", "English, US EBAE grade 1 (uncontracted)", ("en-us-g1.ctb",), signs="english"),
    Language("en-us2", "English, US EBAE grade 2 (contracted)", ("en-us-g2.ctb",),
             signs="contracted"),
    Language("en-in", "English (India) grade 1", ("en-in-g1.ctb",), signs="english"),
]
BY_KEY = {lang.key: lang for lang in LANGUAGES}
# Bharati braille tables of liblouis that are not in LANGUAGES: Assamese, Awadhi, Bihari, Braj ...
OTHER_INDIAN = {n + ".tbl" for n in ("as", "awa", "bh", "bra", "dra", "gon", "kha", "kok", "kru", "mni", "mun",
                                     "mwr", "pi", "sd")}


def language(key: str) -> Language:
    """A language by key; "table:<file>" is any liblouis table the user picked."""
    if key in BY_KEY:
        return BY_KEY[key]
    if key.startswith("table:"):
        f = key[6:]
        return Language(key, f"Table {f}", (f,), signs="indic" if f in OTHER_INDIAN else "")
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


# joiners and direction marks: they shape the print (ರಾಜ್ + U+200C + ಕುಮಾರ್) and have no braille
_INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")
_SPACE_RUN = re.compile(r"[ \t ]+")
# characters some tables have no rule for, and what is written instead
FALLBACK = {
    "\u20b9": "Rs.", "\u20ac": "EUR", "\u00a3": "GBP", "\u00a9": "(c)", "\u00ae": "(R)",
    "\u2122": "(TM)", "\u00b0": " degrees", "\u2022": "-", "\u2026": "...", "\u00d7": "x",
    "\u00f7": "/", "\u00bd": "1/2", "\u00bc": "1/4", "\u00be": "3/4", "\u2192": "->",
    "\u2190": "<-", "\u00a7": "Section", "\u2013": "-", "\u2014": "-", "\u201c": '"',
    "\u201d": '"', "\u2018": "'", "\u2019": "'", "\u0964": ".", "\u0965": "..", symbols.APOSTROPHE: "'",
    "\u0972": "\u090d",                    # Marathi ॲ, the same letter as ऍ
}
_DIGITS = dict(zip("⠚⠁⠃⠉⠙⠑⠋⠛⠓⠊", "0123456789"))
_D = "[" + "".join(_DIGITS) + "]+"
_NUMBER = re.compile("⠼" + _D + "(?:[⠨⠲⠂⠤⠒⠌]⠼?" + _D + ")*")     # 10.5, 1,000, 10-20, 3:30, 28/12/2026
_NUMBER_CELLS = dict(_DIGITS, **{"⠨": ".", "⠲": ".", "⠂": ",", "⠤": "-", "⠒": ":", "⠌": "/"})
# In Bharati braille the number sign (dots 3456) is also the letter ಣ ण ண.  A number starts a
# word; the sign after a letter, or with no digit after it, is the letter.
_NUMBER_BEFORE = " ⠀⠦⠴⠤⠲⠂⠆" + symbols.PRIVATE_CELLS
_ELLIPSIS = re.compile(r"\.(?: \.){2}(?! ?\.)")          # three dots (dots 3) come back as ". . ."
# a blank before the danda, or before a full stop that stands alone
_SPACE_BEFORE_DANDA = re.compile(r"[ \t\u00a0]+(?=[\u0964\u0965])")
_SPACE_BEFORE_STOP = re.compile(r"[ \t\u00a0]+(?=\.{1,2}(?:\s|$))")
_NNA_STAND_IN = "⠅"        # read the letter as ಕ (liblouis mixes up the sign), then put ಣ back


class Translator:
    """Translates for one language; digits is "western" or "native" for back-translated text.
    skip_danda_space: a space before the full stop of the Indian languages is not written in braille."""

    def __init__(self, key: str, digits: str = "western", skip_danda_space: bool = False):
        self.lang = language(key)
        self.digits = digits
        self.skip_danda_space = skip_danda_space
        self._table: str | None = None
        self._known_chars: dict[str, bool] = {}
        self._nukta_map: dict[str, str] | None = None
        self.left_out: set[str] = set()     # characters with no braille, since the caller cleared it

    @property
    def table(self) -> str:
        if self._table is None:
            for t in self.lang.tables:
                if lou.table_exists(t):
                    first = (("symbols.cti",) if self.lang.signs else ()) + self.lang.first
                    self._table = ",".join(["@" + e for e in first] + [t] + ["@" + e for e in self.lang.extra])
                    break
            else:
                raise lou.LouisError(f"No liblouis table for {self.lang.name} "
                                     f"(looked for {', '.join(self.lang.tables)}).")
        return self._table

    # text -> braille ------------------------------------------------------
    def to_cells(self, text: str) -> str:
        """Text (one paragraph or line) -> Unicode braille; spaces are U+2800."""
        text = _INVISIBLE.sub("", text)
        text = _SPACE_RUN.sub(" ", text.replace("\r", "").replace("\n", " ")).strip()
        if not text:
            return ""
        if self.skip_danda_space:
            text = _SPACE_BEFORE_DANDA.sub("", text)
            if self.lang.script:
                text = _SPACE_BEFORE_STOP.sub("", text)
        if self.lang.signs:
            text = symbols.hide(text)
        text = indic.western_digits(text)       # some tables write their own digits without the number sign
        text = self._compose_nukta(text)
        text = self._replace_unknown(text)
        if self.lang.signs and not self.lang.key.startswith("en-ueb"):
            text = symbols.hide_marks(text, self.lang.signs == "indic")
        if not text.strip():
            return ""
        return symbols.to_dots(lou.translate_cells(self.table, text))

    def _compose_nukta(self, text: str) -> str:
        """Letters with a nukta (ਸ਼, क़) can be typed as one character or as the letter and the
        nukta.  Some tables know only one form and drop the nukta of the other."""
        if not self.lang.script or indic.NUKTA_CHAR_RE.search(text) is None:
            return text
        if self._nukta_map is None:
            self._nukta_map = {}
            from . import brl
            for one, two in indic.nukta_pairs(self.lang.script):
                plain = lou.translate_cells(self.table, two[0])
                both = lou.translate_cells(self.table, two)
                lost = both == plain or "\\x" in brl.unicode_to_ascii(both) or "\\y" in brl.unicode_to_ascii(both)
                if lost and lou.translate_cells(self.table, one) != plain and self._known(one):
                    self._nukta_map[two] = one
        for two, one in self._nukta_map.items():
            text = text.replace(two, one)
        return text

    def _known(self, ch: str) -> bool:
        """False for a character the table has no rule for: liblouis would write its code
        ('\\x20b9') into the braille, which no reader understands."""
        ok = self._known_chars.get(ch)
        if ok is None:
            from . import brl
            a = brl.unicode_to_ascii(lou.translate_cells(self.table, ch))
            ok = "\\x" not in a and "\\y" not in a      # older liblouis writes \y for emoji
            self._known_chars[ch] = ok
        return ok

    def _replace_unknown(self, text: str) -> str:
        out = []
        for ch in text:
            if ch == " " or self._known(ch):
                out.append(ch)
                continue
            sub = FALLBACK.get(ch, "")
            if sub and all(c == " " or self._known(c) for c in sub):
                out.append(sub)
            else:
                self.left_out.add(ch)
                log.info("no braille for %r in %s; left out", ch, self.table)
        return _SPACE_RUN.sub(" ", "".join(out)).strip()

    # braille -> text ------------------------------------------------------
    def to_text(self, cells: str) -> str:
        """Unicode braille or Braille ASCII (one line) -> text in the language."""
        from . import brl
        cells = brl.to_unicode(cells)
        if not cells.strip("⠀ "):
            return ""
        if self.lang.signs:
            cells = symbols.read(cells, self.lang.signs).cells
            if self.lang.key in ("en-us1", "en-us2", "en-in"):
                cells = symbols.read_numbers(cells)
        if self.lang.script:
            text = self._back_with_numbers(cells)
        else:
            text, _pos = lou.back_translate_cells(self.table, cells)
        text = _ELLIPSIS.sub("...", symbols.show(text))
        if self.lang.danda:
            text = indic.dandas(text)
        elif self.lang.script == "Devanagari":
            text = text.replace("\u0965", "..").replace("\u0964", ".")   # Marathi writes "."
        if self.lang.script and not self.lang.danda and self.lang.script != "Tamil":
            text = indic.lone_dandas(text)
        if self.digits == "western":
            text = indic.western_digits(text)
        elif self.lang.script:
            text = indic.native_digits(text, self.lang.script)
        return text

    def _split_symbols(self, text: str, pos: list[int], cells: str) -> tuple[str, list[int]]:
        """The Indian tables include English symbol rules (> is dots 46-2, the broken bar dots
        456-1256, the English full stop dots 46), which take the letters with those cells: ಖ
        followed by a comma came back as ">", ಳೂ as "¦", ಖ before ; as ".".  A symbol next to a
        letter of the script is read again cell by cell when its cells are letters."""
        if len(pos) != len(text):
            return text, pos
        out, out_pos = [], []
        for i, ch in enumerate(text):
            start = pos[i]
            end = pos[i + 1] if i + 1 < len(text) else len(cells)
            near = (out and indic.is_indic(out[-1])) or (i + 1 < len(text) and indic.is_indic(text[i + 1]))
            if (end > start and not ch.isalnum() and not ch.isspace() and not indic.is_indic(ch)
                    and near and (i == 0 or pos[i - 1] != start)):
                parts = []
                for j in range(start, end):
                    t, _p = lou.back_translate_cells(self.table, cells[j])
                    if not t and ord(cells[j]) == indic.VISARGA_CELL and out and indic.is_indic(out[-1]):
                        t = indic.visarga_of(out[-1])
                    parts.append((t, j))
                if (all(indic.is_indic(t) for t, _j in parts) if end - start == 1
                        else any(indic.is_indic(t) for t, _j in parts)):
                    for t, j in parts:
                        out.extend(t)
                        out_pos.extend([j] * len(t))
                    continue
            out.append(ch)
            out_pos.append(start)
        return "".join(out), out_pos

    def _back_with_numbers(self, cells: str) -> str:
        """Back-translation for the Indian languages.  Numbers are read here: in Bharati braille
        the decimal point is a letter cell of the script (ಖ), and ta.tbl has no digits at all."""
        out = []
        last = 0
        for m in _NUMBER.finditer(cells):
            if m.start() and cells[m.start() - 1] not in _NUMBER_BEFORE:
                continue                        # ಣ inside a word, as in ಗುಣಿ ಕಾಣದ
            out.append(self._back_part(cells[last:m.start()], "".join(out)[-1:]))
            out.append("".join(_NUMBER_CELLS.get(c, "") for c in m.group(0)))
            last = m.end()
        out.append(self._back_part(cells[last:], "".join(out)[-1:]))
        text = "".join(out).replace(" -- ", " - ")      # a spaced hyphen is written as a dash
        return indic.tamil_fix(text) if self.lang.script == "Tamil" else text

    def _back_part(self, cells: str, before: str = "") -> str:
        if not cells:
            return ""
        nna = {i for i, c in enumerate(cells) if c == "⠼"}
        nna |= {i - 1 for i in nna if i and cells[i - 1] == "⠈"}      # ಣ್ comes at the halant
        if nna:
            cells = cells.replace("⠼", _NNA_STAND_IN)
        text, pos = lou.back_translate_cells(self.table, cells)
        if self.lang.script == "Tamil":
            text = indic.tamil_letters(text)
        text, pos = self._split_symbols(text, pos, cells)
        if nna and len(pos) == len(text):
            text = "".join(indic.nna_of(ch) if pos[i] in nna else ch for i, ch in enumerate(text))
        text = indic.avagrahas(text, pos, cells)
        text = indic.question_marks(text, pos, cells, before)
        return indic.fix(text, pos, cells)

    def letter_at(self, word: str, i: int) -> str:
        """What cell i of a word (Unicode braille, no blanks) stands for in the language: the
        letter, vowel sign, halant or digit it adds to the word."""
        from . import brl
        word = brl.to_unicode(word)
        if not 0 <= i < len(word):
            return ""
        if self.lang.signs:
            start, end = 0, len(word)
            for a, b, sign in symbols.read(word, self.lang.signs).signs:
                if a <= i < b:
                    return symbols.NAMES[sign]
                start, end = (b, end) if b <= i else (start, min(end, a))
            word, i = word[start:end], i - start       # the letters between the signs
        if word[i] == "⠼" and self.lang.script and i + 1 < len(word) and word[i + 1] in _DIGITS and (
                i == 0 or word[i - 1] in _NUMBER_BEFORE):
            return "number sign"
        before = self.to_text(word[:i]) if i else ""
        now = self.to_text(word[:i + 1])
        k = 0
        while k < min(len(before), len(now)) and before[k] == now[k]:
            k += 1
        new = now[k:]
        if not new:                       # the cell changes nothing that shows: say it alone
            new = self.to_text(word[i])
        if not new.strip():
            return brl.describe_cell(word[i])
        return symbols.sign_name(indic.letter_to_speak(new))

    def left_out_message(self) -> str:
        """A sentence about the characters left out, or ""."""
        if not self.left_out:
            return ""
        chars = " ".join(sorted(self.left_out)[:12])
        return (f"{len(self.left_out)} kinds of character have no braille in {self.lang.name.split('  ')[0]} "
                f"and were left out: {chars}")

    def lines_to_text(self, lines: list[str]) -> list[str]:
        return [self.to_text(line) for line in lines]
