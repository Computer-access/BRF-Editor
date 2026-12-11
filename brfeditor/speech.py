"""Speaking through the running screen reader (NVDA, JAWS, Narrator...) with accessible_output2.
Without it nothing is spoken, and the program still works with the screen reader's own reading."""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)
_out = None
_tried = False
spoken: list[str] = []          # the tests read what would have been spoken


def _output():
    global _out, _tried
    if not _tried:
        _tried = True
        try:
            from accessible_output2.outputs.auto import Auto
            _out = Auto()
        except Exception as e:      # not on Windows, or the package is missing
            log.info("no screen reader output: %s", e)
            _out = None
    return _out


def speak(text: str, interrupt: bool = True) -> None:
    if not text:
        return
    spoken.append(text)
    del spoken[:-50]
    out = _output()
    if out is None:
        return
    try:
        out.output(text, interrupt=interrupt)
    except Exception:
        log.exception("speech failed")
