"""Sending a BRF file to an embosser that is installed as a Windows printer.

The braille is sent as it is (RAW), the way Duxbury and embosser utilities send BRF: the
embosser receives Braille ASCII lines, CR LF and a form feed after each page.  The embosser's
own settings (cells per line, lines per page, paper) must match the page setup of the file.
"""
from __future__ import annotations

import sys

from . import brf


class EmbossError(Exception):
    pass


def available() -> bool:
    if sys.platform != "win32":
        return False
    import importlib.util
    try:
        return importlib.util.find_spec("win32print") is not None
    except (ImportError, ValueError):
        return False


def printers() -> list[str]:
    """Names of the installed printers (embossers are installed as printers)."""
    if not available():
        return []
    import win32print
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    return [p[2] for p in win32print.EnumPrinters(flags, None, 1)]


def default_printer() -> str:
    if not available():
        return ""
    import win32print
    try:
        return win32print.GetDefaultPrinter()
    except Exception:
        return ""


def page_range(doc: brf.BrfDocument, first: int, last: int) -> brf.BrfDocument:
    """Pages first..last, counted from 1."""
    n = len(doc.pages)
    first = max(1, min(first, n))
    last = max(first, min(last, n))
    return brf.BrfDocument([list(p) for p in doc.pages[first - 1:last]])


def braille_bytes(doc: brf.BrfDocument, page: dict | None = None, copies: int = 1) -> bytes:
    page = dict(page or {})
    one = brf.to_brf_text(doc, page.get("letter_case", "lower"), "crlf", True).encode("ascii", "replace")
    return one * max(1, copies)


def send(printer: str, data: bytes, title: str = "Braille") -> None:
    """Send the bytes to the printer without any driver formatting."""
    if not available():
        raise EmbossError("Embossing works on Windows with an embosser installed as a printer.")
    import win32print
    try:
        h = win32print.OpenPrinter(printer)
    except Exception as e:
        raise EmbossError(f"The printer {printer} could not be opened: {e}") from None
    try:
        win32print.StartDocPrinter(h, 1, (title, None, "RAW"))
        try:
            win32print.StartPagePrinter(h)
            win32print.WritePrinter(h, data)
            win32print.EndPagePrinter(h)
        finally:
            win32print.EndDocPrinter(h)
    except Exception as e:
        raise EmbossError(f"Sending to {printer} failed: {e}") from None
    finally:
        win32print.ClosePrinter(h)
