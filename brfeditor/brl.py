"""Braille cells in three forms: dot numbers, Unicode braille (U+2800..) and North American
Braille ASCII, the character set of BRF files (Duxbury DBT, embossers, notetakers).

A cell is an int bit mask: bit 0 = dot 1 ... bit 7 = dot 8 (the Unicode braille order).
"""
from __future__ import annotations

# North American Braille ASCII for the 64 six-dot cells, in Unicode braille order (U+2800 + mask)
NABCC = " A1B'K2L@CIF/MSP\"E3H9O6R^DJG>NTQ,*5<-U8V.%[$+X!&;:4\\0Z7(_?W]#Y)="
assert len(NABCC) == 64

_ASCII_TO_MASK = {ch: i for i, ch in enumerate(NABCC)}
for _i, _ch in enumerate(NABCC):
    if _ch.isalpha():
        _ASCII_TO_MASK[_ch.lower()] = _i
# lower-case forms some BRF files use for the 6-dot cells of `@[\]^_
_ASCII_TO_MASK.update({"`": _ASCII_TO_MASK["@"], "{": _ASCII_TO_MASK["["], "|": _ASCII_TO_MASK["\\"],
                       "}": _ASCII_TO_MASK["]"], "~": _ASCII_TO_MASK["^"]})

BLANK = "⠀"


def is_unicode_braille(ch: str) -> bool:
    return 0x2800 <= ord(ch) <= 0x28FF


def mask_to_dots(mask: int) -> str:
    """0b11 -> '12'; 0 -> '' """
    return "".join(str(i + 1) for i in range(8) if mask & (1 << i))


def dots_to_mask(dots: str | list[int]) -> int:
    mask = 0
    for d in dots:
        d = int(d)
        if 1 <= d <= 8:
            mask |= 1 << (d - 1)
    return mask


def mask_to_unicode(mask: int) -> str:
    return chr(0x2800 + (mask & 0xFF))


def mask_to_ascii(mask: int, case: str = "lower") -> str:
    ch = NABCC[mask & 0x3F]
    return ch.lower() if case == "lower" else ch


def ascii_to_mask(ch: str) -> int | None:
    return _ASCII_TO_MASK.get(ch)


def unicode_to_ascii(text: str, case: str = "lower") -> str:
    """Unicode braille -> Braille ASCII. Dots 7 and 8 are dropped (BRF is six-dot).
    Other characters (line ends, form feeds) are kept."""
    out = []
    for ch in text:
        o = ord(ch)
        if 0x2800 <= o <= 0x28FF:
            out.append(mask_to_ascii(o - 0x2800, case))
        else:
            out.append(ch)
    return "".join(out)


def ascii_to_unicode(text: str) -> str:
    """Braille ASCII -> Unicode braille; characters that are not braille ASCII are kept."""
    out = []
    for ch in text:
        m = _ASCII_TO_MASK.get(ch)
        out.append(chr(0x2800 + m) if m is not None else ch)
    return "".join(out)


def to_unicode(text: str) -> str:
    """Either form of braille -> Unicode braille."""
    return ascii_to_unicode(text)


def describe_cell(ch: str) -> str:
    """'dots 1 2' for a braille ASCII or Unicode braille character, 'blank' for a space."""
    if is_unicode_braille(ch):
        mask = ord(ch) - 0x2800
    else:
        mask = ascii_to_mask(ch)
        if mask is None:
            return ""
    if mask == 0:
        return "blank"
    return "dots " + " ".join(mask_to_dots(mask))


def number_to_ascii(n: int, case: str = "lower") -> str:
    """A braille page number: number sign (dots 3456) and the digits as letters a-j."""
    letters = "jabcdefghi"
    s = "#" + "".join(letters[int(d)] for d in str(n))
    return s if case == "lower" else s.upper()
