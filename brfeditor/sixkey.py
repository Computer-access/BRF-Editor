"""Six-key (Perkins style) braille input from an ordinary keyboard.

The dot keys are pressed together like the keys of a Perkins brailler; the cell is entered
when the last key of the chord is released.  Default keys: F D S = dots 1 2 3, J K L =
dots 4 5 6, Space = a blank cell, A = backspace, ; = new line.

WordBuffer collects the cells of a word for a Unicode document: on space, Enter or
punctuation the word is back-translated with the chosen language and the text is inserted.
"""
from __future__ import annotations

DEFAULT_KEYS = {"1": "F", "2": "D", "3": "S", "4": "J", "5": "K", "6": "L"}


class ChordEngine:
    def __init__(self, keys: dict | None = None, backspace_key: str = "A", enter_key: str = ";"):
        self.configure(keys, backspace_key, enter_key)

    def configure(self, keys: dict | None = None, backspace_key: str = "A", enter_key: str = ";") -> None:
        keys = dict(DEFAULT_KEYS, **(keys or {}))
        self.dot_of = {str(v).upper(): int(k) for k, v in keys.items() if v}
        self.backspace_key = (backspace_key or "").upper()
        self.enter_key = (enter_key or "").upper()
        self.pressed: set[str] = set()
        self.chord = 0
        self.space_in_chord = False
        self.special: str | None = None

    def handles(self, key: str) -> bool:
        k = key.upper()
        return k in self.dot_of or k == " " or k in (self.backspace_key, self.enter_key)

    def key_down(self, key: str) -> bool:
        """True when the key belongs to braille input (its normal action must be suppressed)."""
        k = key.upper()
        if not self.handles(k):
            return False
        if k in self.pressed:                      # auto-repeat while held
            return True
        self.pressed.add(k)
        if k in self.dot_of:
            self.chord |= 1 << (self.dot_of[k] - 1)
        elif k == " ":
            self.space_in_chord = True
        elif k == self.backspace_key:
            self.special = "backspace"
        elif k == self.enter_key:
            self.special = "enter"
        return True

    def key_up(self, key: str):
        """Returns None while keys are still down; when all are up, one of
        ("cell", mask), ("space", 0), ("backspace", 0), ("enter", 0)."""
        k = key.upper()
        if k not in self.pressed:
            return None
        self.pressed.discard(k)
        if self.pressed:
            return None
        chord, space, special = self.chord, self.space_in_chord, self.special
        self.chord, self.space_in_chord, self.special = 0, False, None
        if special and not chord:
            return (special, 0)
        if chord:
            return ("cell", chord)
        if space:
            return ("space", 0)
        return None

    def reset(self) -> None:
        self.pressed.clear()
        self.chord, self.space_in_chord, self.special = 0, False, None


class WordBuffer:
    """Cells of the word being typed in a Unicode document."""

    def __init__(self):
        self.cells: list[int] = []

    def add(self, mask: int) -> None:
        self.cells.append(mask)

    def backspace(self) -> bool:
        if self.cells:
            self.cells.pop()
            return True
        return False

    def unicode(self) -> str:
        return "".join(chr(0x2800 + m) for m in self.cells)

    def take(self) -> str:
        s = self.unicode()
        self.cells.clear()
        return s

    def __bool__(self):
        return bool(self.cells)
