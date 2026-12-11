"""Corrections to liblouis back-translation of Indian (Bharati) braille.

In Bharati braille a vowel cell that follows a consonant is the vowel sign (matra) of that
consonant; an independent vowel after a consonant is written with an explicit "a" cell
(dots 1) between them, as in Hindi गए = ⠛⠁⠑ but गे = ⠛⠑.  Several liblouis tables back-translate
every vowel cell as an independent vowel (हइन्दई for हिन्दी, ಕಋ for ಕೃ).  fix() repairs that,
using the cell each output character came from.

All the Indian scripts share one layout inside their Unicode blocks, so one set of offsets
serves Devanagari, Bengali, Gurmukhi, Gujarati, Odia, Tamil, Telugu, Kannada and Malayalam.
"""
from __future__ import annotations

BLOCKS = {
    "Devanagari": 0x0900, "Bengali": 0x0980, "Gurmukhi": 0x0A00, "Gujarati": 0x0A80,
    "Oriya": 0x0B00, "Tamil": 0x0B80, "Telugu": 0x0C00, "Kannada": 0x0C80, "Malayalam": 0x0D00,
}

# independent vowel offset -> vowel sign offset (None: the inherent a, which has no sign)
VOWEL_TO_SIGN = {
    0x05: None, 0x06: 0x3E, 0x07: 0x3F, 0x08: 0x40, 0x09: 0x41, 0x0A: 0x42, 0x0B: 0x43,
    0x0C: 0x62, 0x0D: 0x45, 0x0E: 0x46, 0x0F: 0x47, 0x10: 0x48, 0x11: 0x49, 0x12: 0x4A,
    0x13: 0x4B, 0x14: 0x4C, 0x60: 0x44, 0x61: 0x63,
}
CONSONANTS = set(range(0x15, 0x3A)) | set(range(0x58, 0x60)) | {0x72, 0x73, 0x74, 0x75, 0x76, 0x77, 0x78, 0x79, 0x7A}
NUKTA = 0x3C
SHORT_A = 0x04          # U+0904 DEVANAGARI LETTER SHORT A, which some tables give for dots 1
DIGIT_ZERO = 0x66

A_CELL = 0x2801         # ⠁ dots 1


def _block(ch: str) -> tuple[int, int] | None:
    o = ord(ch)
    for base in BLOCKS.values():
        if base <= o < base + 0x80:
            return base, o - base
    return None


def _is_consonant(ch: str) -> bool:
    b = _block(ch)
    if not b:
        return False
    base, off = b
    if off in CONSONANTS:
        # Tamil and Malayalam use 0x72.. for other things; only real letters count
        return off < 0x3A or (0x58 <= off < 0x60)
    return False


def is_indic(text: str) -> bool:
    return any(_block(c) for c in text)


def fix(text: str, positions: list[int], cells: str) -> str:
    """Repair back-translated text. positions[i] is the cell index of text[i] (liblouis inputPos)."""
    if not is_indic(text):
        return text
    out: list[str] = []
    out_pos: list[int] = []
    for i, ch in enumerate(text):
        b = _block(ch)
        pos = positions[i] if i < len(positions) else (positions[-1] if positions else 0)
        if b and b[1] == SHORT_A and b[0] == 0x0900:
            ch = chr(0x0905)
            b = (0x0900, 0x05)
        if b and b[1] in VOWEL_TO_SIGN and out:
            prev = out[-1]
            prev_is_cons = _is_consonant(prev) or (
                _block(prev) and _block(prev)[1] == NUKTA and len(out) > 1 and _is_consonant(out[-2]))
            if prev_is_cons and _block(prev)[0] == b[0]:
                # an a cell (dots 1) written between the consonant and this vowel keeps the vowel
                # independent (ga-e).  Older liblouis gives the vowel the position of its own cell,
                # 3.40 the position of the a cell, which its rule then takes with the vowel.
                last = pos if b[1] != 0x05 else pos - 1     # अ is itself the a cell
                explicit_a = any(0 <= j < len(cells) and ord(cells[j]) == A_CELL
                                 for j in range(out_pos[-1] + 1, last + 1))
                if not explicit_a:
                    sign = VOWEL_TO_SIGN[b[1]]
                    if sign is None:
                        continue                      # the inherent a: nothing to write
                    ch = chr(b[0] + sign)
        out.append(ch)
        out_pos.append(pos)
    return "".join(_add_visargas(out, out_pos, positions, cells))


VISARGA_CELL = 0x2820   # ⠠ dots 6


def _add_visargas(out: list[str], out_pos: list[int], positions: list[int], cells: str) -> list[str]:
    """Some tables drop the visarga (dots 6) when back-translating: the dots-6 cell is swallowed
    by the rule for the next cell (rāmaḥ + space -> "राम ", duḥkha -> "दुख").  An output character
    that starts at a dots-6 cell, follows an Indian letter and is not itself what dots 6 stands
    for gets the visarga of that script put back in front of it.  (Before a Latin capital
    letter dots 6 is the capital sign.)"""
    res: list[str] = []
    for i, ch in enumerate(out):
        pos = out_pos[i]
        if (res and pos < len(cells) and ord(cells[pos]) == VISARGA_CELL
                and (i == 0 or out_pos[i - 1] != pos)):
            b = _block(res[-1])
            mine = _block(ch)
            if b and b[1] != 0x4D and not (ch.isascii() and ch.isalpha()) \
                    and not (mine and mine[1] in (0x03, 0x43, 0x44)):
                res.append(chr(b[0] + 0x03))
        res.append(ch)
    # a dots-6 cell at the very end of the braille that gave nothing
    if cells and ord(cells[-1]) == VISARGA_CELL and (not out_pos or out_pos[-1] < len(cells) - 1) and res:
        b = _block(res[-1])
        if b and b[1] != 0x4D:
            res.append(chr(b[0] + 0x03))
    return res


def western_digits(text: str) -> str:
    """Indian digits (०-९, ೦-೯ ...) -> 0-9."""
    out = []
    for ch in text:
        b = _block(ch)
        if b and DIGIT_ZERO <= b[1] <= DIGIT_ZERO + 9:
            out.append(chr(ord("0") + b[1] - DIGIT_ZERO))
        else:
            out.append(ch)
    return "".join(out)


def native_digits(text: str, script: str) -> str:
    base = BLOCKS.get(script)
    if base is None:
        return text
    return "".join(chr(base + DIGIT_ZERO + ord(c) - 48) if "0" <= c <= "9" else c for c in text)


def dandas(text: str) -> str:
    """"।" for a full stop (and "॥" for two) that follows a Devanagari character."""
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "." and out and 0x0900 <= ord(out[-1]) < 0x0980:
            if i + 1 < len(text) and text[i + 1] == ".":
                out.append("\u0965")
                i += 2
                continue
            out.append("\u0964")
        else:
            out.append(ch)
        i += 1
    return "".join(out)
