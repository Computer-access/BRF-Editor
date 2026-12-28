"""The braille of brackets, quotation marks and a few other signs, the same in every language.

SYMBOLS below is the one place where these dots are written.  To add a sign, add a line there: text is
then written with those dots in every language of the program.  When its cells also stand for something
else, read() has to learn where they are the sign.

How it works.  Every liblouis table has its own idea of these signs, so they are kept away from it: in the
text a sign becomes a private character, which tables/symbols.cti pairs with one private 8-dot cell.
liblouis carries that cell through like any punctuation mark, and to_dots() puts the real dots in its place.
Back-translation does the same the other way round: read() finds the cells that are such a sign, from
their place in the word and from the brackets that are open, and gives liblouis the private cell.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

OPEN, CLOSE, OTHER = "open", "close", "other"

# sign, dots (cells separated by a blank), kind, name that is spoken
SYMBOLS = [
    ("(", "2356", OPEN, "left bracket"),
    (")", "2356", CLOSE, "right bracket"),
    ("{", "56 2356", OPEN, "left brace"),
    ("}", "2356 23", CLOSE, "right brace"),
    ("[", "6 2356", OPEN, "left square bracket"),
    ("]", "2356 3", CLOSE, "right square bracket"),
    ("\u2018", "236", OPEN, "left single quote"),        # also a straight ' that opens
    ("\u2019", "356", CLOSE, "right single quote"),      # also a straight ' that closes
    ("\u201c", "6 236", OPEN, "left double quote"),      # also a straight " that opens
    ("\u201d", "356 3", CLOSE, "right double quote"),    # also a straight " that closes
    ("%", "56 23", OTHER, "percent"),
    ("\u0964", "256", OTHER, "danda"),
    ("\u0965", "256 256", OTHER, "double danda"),
]
APOSTROPHE = "\u02bc"                   # an apostrophe at the start or end of a word (boys'): dot 3
# Marks that the tables write themselves.  read() uses these where a cell can only be the mark and a table could
# take it for a letter: after a closing sign, at the end of a word, and inside a number.
_MARKS = [(",", "2", OTHER, "comma"), (";", "23", OTHER, "semicolon"), (":", "25", OTHER, "colon"),
          (".", "256", OTHER, "full stop"), ("?", "236", OTHER, "question mark"), ("!", "235", OTHER, "exclamation mark"),
          ("-", "36", OTHER, "hyphen"), ("/", "34", OTHER, "slash"), ("\u20b9", "4 1235 136", OTHER, "rupee sign")]
_ALL = SYMBOLS + [(APOSTROPHE, "3", OTHER, "apostrophe")] + _MARKS

# private characters (and cells, dots 7 8 and the low bits), a range for each kind; tables/symbols.cti has them all
_FIRST = {OPEN: 0x01, CLOSE: 0x11, OTHER: 0x21}
KIND_SIZE = {OPEN: 15, CLOSE: 15, OTHER: 31}


def _private() -> dict[str, int]:
    out, used = {}, dict(_FIRST)
    for sign, _dots, kind, _name in _ALL:
        if used[kind] >= _FIRST[kind] + KIND_SIZE[kind]:
            raise ValueError("too many signs of the kind " + kind)
        out[sign] = used[kind]
        used[kind] += 1
    return out


def _cells(dots: str) -> str:
    return "".join(chr(0x2800 + sum(1 << (int(d) - 1) for d in cell)) for cell in dots.split())


_SLOT = _private()
_TO_CHAR = {ord(sign): 0xF500 + _SLOT[sign] for sign, _d, _k, _n in SYMBOLS + [(APOSTROPHE, "", "", "")]}
_TO_CELLS = {0x28C0 + _SLOT[sign]: _cells(dots) for sign, dots, _k, _n in _ALL}
_PRIVATE_CELL = {sign: chr(0x28C0 + n) for sign, n in _SLOT.items()}
# text read from braille has straight quotes
_SHOWN = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', APOSTROPHE: "'"}
_TO_SIGN = {base + n: _SHOWN.get(sign, sign) for sign, n in _SLOT.items() for base in (0xF500, 0x28C0)}
NAMES = {sign: name for sign, _d, _k, name in _ALL}
PRIVATE_CELLS = "".join(_PRIVATE_CELL.values())


# ----------------------------------------------------------------------
# text -> braille
# ----------------------------------------------------------------------
_ELISION = re.compile(r"(?:tis|twas|twere|twill|em|til|cause|n|\d0s)\b", re.IGNORECASE)     # 'tis 'em '90s
_BEFORE_OPENING = " \t\u00a0([{<\"\u201c\u2018-\u2013\u2014/"


def _quotes(text: str) -> str:
    """Straight and curly quotes by their place: ‘ ’ “ ” for quotation marks, ' for an apostrophe inside a
    word, APOSTROPHE for one at its start or end."""
    if not any(q in text for q in "'\"\u2019"):
        return text
    out = []
    single = double = 0                                           # quotations that are open
    n = len(text)
    for i, ch in enumerate(text):
        if ch in "'\"\u2018\u2019\u201c\u201d":
            before = text[i - 1] if i else " "
            after = text[i + 1] if i + 1 < n else " "
            # after a blank, an opening bracket or another opening quote
            starts = before in _BEFORE_OPENING or before in "'\"" and bool(out) and out[-1] in "\u2018\u201c"
            opens = starts and not (after.isspace() and (double if ch == '"' else single))
            if ch == '"':
                ch = "\u201c" if opens else "\u201d"
            elif ch in "'\u2019":
                if _in_word(before) and _in_word(after):
                    ch = "'"                                      # don't
                elif starts and _in_word(after) and (ch == "\u2019" or _ELISION.match(text, i + 1)):
                    ch = APOSTROPHE                               # ’tis
                elif opens and ch == "'":
                    ch = "\u2018"
                elif ch == "'" and not single and (before.isdigit() or before in "sS"):
                    ch = APOSTROPHE                               # boys' books, 5' long
                else:
                    ch = "\u2019"
            single = max(0, single + (ch == "\u2018") - (ch == "\u2019"))
            double = max(0, double + (ch == "\u201c") - (ch == "\u201d"))
        out.append(ch)
    return "".join(out)


def _in_word(ch: str) -> bool:
    import unicodedata
    return ch.isalnum() or unicodedata.category(ch) in ("Mn", "Mc") or ch in "\u200c\u200d"


def hide(text: str) -> str:
    """Text with every sign of SYMBOLS as its private character."""
    return _quotes(text).translate(_TO_CHAR)


_MARK_IN_WORD = re.compile(r"(?<=[^\s,;:.?!])[,;:.?!](?=[^\s,;:.?!])")
_NUMBER_AFTER = re.compile(r"\.(?=\d)")


def hide_marks(text: str, indic: bool) -> str:
    """A mark with no space after it, as in ಕೆ.ವಿ. or ರೂ.500.  The Indian tables write computer braille there (dots 46,
    the letter ಖ, for the full stop), and the older English ones make a decimal point before a number."""
    def mark(m):
        before = text[m.start() - 1]
        if before.isdigit() or 0xF500 < ord(before) <= 0xF510 or not (indic or _NUMBER_AFTER.match(text, m.start())):
            return m.group(0)
        return chr(0xF500 + _SLOT[m.group(0)])
    return _MARK_IN_WORD.sub(mark, text)


def to_dots(cells: str) -> str:
    """Braille from liblouis with the real dots of the signs."""
    return cells.translate(_TO_CELLS)


# ----------------------------------------------------------------------
# braille -> text
# ----------------------------------------------------------------------
BLANK = "\u2800"
P, D6, D56, D23, D3 = "⠶", "⠠", "⠰", "⠆", "⠄"
Q_OPEN, Q_CLOSE = "⠦", "⠴"
_DIGIT = "⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚"
_NUMBER_END = re.compile("(?:^|[" + P + Q_OPEN + Q_CLOSE + "⠤])⠼[" + _DIGIT + "⠼⠂⠲⠨⠤⠄]*[" + _DIGIT + "]$")
# What may follow a word: marks and closing signs.  In the Indian languages dots 25 and 235 (: and !) are
# also the letters ಞ and ಫ, and dot 3 is also ಁ, so there they count only while a bracket or a quotation is open.
_TAIL = re.compile("(?:⠴⠄?|⠶⠄?|[⠂⠆⠲⠦⠤])*")
_TAIL_MORE = re.compile("(?:⠴⠄?|⠶⠄?|[⠂⠆⠲⠦⠤⠒⠖⠄])*")


@dataclass
class Reading:
    cells: str = ""                                       # the braille with private cells
    signs: list = field(default_factory=list)             # (start, end, sign) in the braille that was given


def read(cells: str, style: str) -> Reading:
    """Find the signs in a line of Unicode braille.  style: "indic", "english" (uncontracted) or
    "contracted" (English grade 2, where dots 2356 are also "were" and "gg")."""
    out, signs, stack = [], [], []
    start = 0
    for word in cells.split(BLANK):
        if start:
            out.append(BLANK)
        found = _read_word(word, style, stack, cells[start + len(word):]) if any(c in _SIGN_CELLS for c in word) else []
        at = 0
        for a, b, sign in found:
            out.append(word[at:a])
            out.append(_PRIVATE_CELL[sign])
            signs.append((start + a, start + b, sign))
            at = b
        out.append(word[at:])
        start += len(word) + 1
    text = "".join(out)
    if style == "contracted":
        text = _LONE_LETTER.sub("\\1⠰\\2", text)
    return Reading(text, signs)


# friend(s): a letter alone in brackets that are joined to a word is the letter, not the word it stands for (so)
_LONE_LETTER = re.compile("(?<=[^⠀⠤])([" + _PRIVATE_CELL["("] + _PRIVATE_CELL["["] + "])([⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚⠅⠇⠍⠝⠕⠏⠟⠗⠎⠞⠥⠧⠺⠭⠽⠵][" + _PRIVATE_CELL[")"]
                          + _PRIVATE_CELL["]"] + "])")


_SIGN_CELLS = P + Q_OPEN + Q_CLOSE + D56 + D3 + "⠈⠲"
_MARK_CELL = {_cells(dots): sign for sign, dots, _k, _n in _MARKS[:6]}


def _read_word(word: str, style: str, stack: list, later: str) -> list:
    """The signs of one word: (start, end, sign).  stack: the opening signs before it that are not closed;
    later: what follows the word on the line."""
    found = []
    contracted = style == "contracted"
    n = len(word)
    i = 0

    def at_start() -> bool:
        """Only opening signs stand before cell i in the word."""
        return i == 0 or bool(found) and found[-1][1] == i and found[-1][2] in _OPENING and opening_only[0]

    opening_only = [True]

    def add(end: int, sign: str) -> None:
        nonlocal i
        found.append((i, end, sign))
        if sign in _OPENING:
            stack.append(sign)
        else:
            opening_only[0] = False
            pair = _PAIR.get(sign)
            if pair in stack:
                while stack.pop() != pair:
                    pass
        i = end

    def pending(signs: str) -> str:
        return next((s for s in reversed(stack) if s in signs), "")

    if style == "indic" and word[:1] == "⠈" and word[1:] in _MARK_CELL:
        return [(0, 2, _MARK_CELL[word[1:]])]                     # a mark that stands alone has dot 4 before it
    while i < n:
        c = word[i]
        two = word[i:i + 2]
        begins = at_start()
        before = word[i - 1] if i else ""
        rest, more = word[i + 1:], word[i + 2:]
        # signs of the English codes themselves: ⠐⠶ is = in UEB, ⠘⠴ a quotation mark, ⠨⠴ the UEB %
        prefixed = before != "" and not (found and found[-1][1] == i) and (
            before in "⠐⠨⠸⠘⠈⠠" if style != "indic" else before == "⠈" and i == 1)
        sign, size = "", 1
        if two in (D56 + P, D6 + P):
            sign, size = ("{" if c == D56 else "["), 2
            if begins:
                ok = bool(more) and not _only_marks(more, style, stack) or not contracted and not more
            elif style != "indic" or before in "⠤⠰" or _after_number(word, i):
                ok = bool(more)
            else:                                                 # ಂ( or ಃ( unless the next bracket is ]
                k = (more + later).find(P)
                ok = c == D6 and k >= 0 and (more + later)[k + 1:k + 2] == D3 and not _only_marks(more, style, stack)
            sign = sign if ok else ""
        elif two == D6 + Q_OPEN:
            # at the end of a word it is ಃ?
            size = 2
            sign = "\u201c" if more and not _only_marks(more, style, stack) or word == two and not contracted else ""
        elif two == D56 + D23:
            size = 2
            if word == two or _after_number(word, i) or (
                    not begins and style != "indic" and _only_marks(more, style, stack)):
                sign = "%"
        elif style == "indic" and begins and word.startswith("⠈⠗⠥⠼", i):
            sign, size = "\u20b9", 3                              # no word starts with a halant
        elif prefixed:
            pass
        elif c == P:
            sign = _bracket(word, i, begins, style, stack, pending("({["))
            size = 2 if sign and sign in "}]" else 1
        elif c == Q_OPEN:
            if rest and not _only_marks(rest, style, stack):
                sign = "\u2018"
            elif i and style == "indic":
                sign = "?"
        elif c == "⠲" and i and rest and (style == "indic" or rest[0] == "⠼") and not _after_number(word, i):
            sign = "."                                            # ಕೆ.ವಿ. ರೂ.500
        elif c == D3 and _after_number(word, i) and not rest and style == "indic":
            sign = APOSTROPHE                                     # 5'
        elif c == Q_CLOSE:
            opened = pending("\u2018\u201c")
            if rest[:1] == D3 and (_only_marks(more, style, stack) or opened == "\u201c" and not begins):
                sign, size = "\u201d", 2
            elif not begins and _only_marks(rest, style, stack) or begins and opened and not contracted and not rest:
                sign = "\u2019"
        if not sign and found and found[-1][1] == i and found[-1][2] not in _OPENING and c in _MARK_CELL \
                and _only_marks(rest, style, [""]):
            sign, size = _MARK_CELL[c], 1                         # after a closing sign no letter can follow
        if sign:
            add(i + size, sign)
        else:
            opening_only[0] = False
            i += 1
    return found


def _after_number(word: str, i: int) -> bool:
    return _NUMBER_END.search(word[:i]) is not None


_OPENING = {s for s, _d, k, _n in SYMBOLS if k == OPEN}
_PAIR = {")": "(", "}": "{", "]": "[", "\u2019": "\u2018", "\u201d": "\u201c"}


def _only_marks(rest: str, style: str, stack: list) -> bool:
    """Nothing but punctuation and closing signs is left in the word."""
    tail = _TAIL if style == "indic" and not stack else _TAIL_MORE
    return tail.fullmatch(rest) is not None


def _bracket(word: str, i: int, begins: bool, style: str, stack: list, opened: str) -> str:
    """The bracket that dots 2356 at cell i are, or "" when they are not one."""
    contracted = style == "contracted"
    rest = word[i + 1:]
    if rest[:1] == D3 and _only_marks(rest[1:], style, stack) and (i or opened or not contracted):
        return "]"
    if begins:
        if rest.startswith(P) and _only_marks(rest, style, stack) and not opened:
            return "("                                            # ()
        if not _only_marks(rest, style, stack):
            return "("
        if contracted and not (opened == "{" and rest[:1] == D23):
            return ""                                             # were
        if not rest and not opened:
            return "("
    else:
        ends = _only_marks(rest, style, stack)
        if contracted and not ends:
            # gg, unless a bracket opened here is closed at the end of the word: friend(s)
            if opened and word[i - 2:i] == P + "⠎":
                return ")"                                        # (s)he
            if opened or P not in rest or word[i - 1] in "⠁⠑⠊⠕⠥" and rest[0] not in "⠎⠰":
                return ""
            return "("
        if not opened and not ends:
            return "("
        if not opened and P in rest.lstrip(P) and rest[0] != P:
            return "("                                            # ಕ(ಫ), where ಫ could be a mark
    if rest[:1] == D3:
        return "]"
    if rest[:1] == D23 and (opened == "{" or not opened and i == 0):
        return "}"
    return ")"


def sign_name(text: str) -> str:
    """The name of one sign or mark for speech ("left bracket"); other text as it is."""
    return NAMES.get(text) or {"'": "apostrophe", '"': "quote"}.get(text, text)


def show(text: str) -> str:
    """Text from liblouis with the signs in place of the private characters."""
    return text.translate(_TO_SIGN)


_NUMBER = re.compile("(?<![^" + BLANK + P + Q_OPEN + Q_CLOSE + "⠤" + PRIVATE_CELLS + "])⠼[" + _DIGIT + "]+"
                     "(?:[⠨⠂⠒⠤⠌⠲][" + _DIGIT + "]+)+")
_IN_NUMBER = {"⠨": ".", "⠂": ",", "⠒": ":", "⠤": "-", "⠌": "/", "⠲": "."}


def read_numbers(cells: str) -> str:
    """10.5, 1,000, 3:30, 10-20 in the older English tables: liblouis reads the digits after the mark as letters
    (10.e), so the mark becomes private and the number sign is repeated after it."""
    return _NUMBER.sub(lambda m: "".join(
        _PRIVATE_CELL[_IN_NUMBER[c]] + "⠼" if c in _IN_NUMBER else c for c in m.group(0)), cells)
