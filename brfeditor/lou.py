"""A small ctypes binding to liblouis (https://liblouis.io, LGPL), the braille translator that
NVDA uses.

liblouis is looked for in this order:
  1. BRFEDITOR_LIBLOUIS (path of liblouis.dll / .so) and BRFEDITOR_LIBLOUIS_TABLES
  2. data\\liblouis next to the program (the copy the installer puts there)
  3. the NVDA installation (liblouis.dll and louis\\tables) - the same library NVDA uses
  4. a system liblouis (Linux, for the tests)

Everything is translated with dotsIO, so the result is braille cells and not characters of a
display table; Braille ASCII for BRF files is made from the cells (see brl.py).
"""
from __future__ import annotations

import ctypes
import ctypes.util
import logging
import os
import re
import struct
import sys
import threading
from pathlib import Path

from .config import BUNDLE_DIR, PROGRAM_DIR

log = logging.getLogger(__name__)

DOTS_IO = 4                  # liblouis mode flags
UC_BRL = 64
NO_UNDEFINED = 128
DOTS_IO_BIT = 0x8000         # a cell in dotsIO mode is 0x8000 | dot mask


class LouisError(RuntimeError):
    pass


_lock = threading.RLock()
_lib = None
_char_size = 2
_tables_dir: Path | None = None
_dll_path: Path | None = None
_table_cache: list[tuple[str, str, str]] | None = None


def candidates() -> list[tuple[Path, Path]]:
    """(library, tables folder) pairs in the order they are tried."""
    out: list[tuple[Path, Path]] = []
    env = os.environ.get("BRFEDITOR_LIBLOUIS")
    if env:
        dll = Path(env)
        out.append((dll, Path(os.environ.get("BRFEDITOR_LIBLOUIS_TABLES") or dll.parent / "tables")))
    if sys.platform == "win32":
        out.append((PROGRAM_DIR / "data" / "liblouis" / "liblouis.dll", PROGRAM_DIR / "data" / "liblouis" / "tables"))
        bases = []
        for var in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
            v = os.environ.get(var)
            if v and v not in bases:
                bases.append(v)
        local = os.environ.get("LOCALAPPDATA")
        if local:
            bases.append(os.path.join(local, "Programs"))
        for base in bases:
            nvda = Path(base) / "NVDA"
            out.append((nvda / "liblouis.dll", nvda / "louis" / "tables"))
    else:
        out.append((PROGRAM_DIR / "data" / "liblouis" / "liblouis.so", PROGRAM_DIR / "data" / "liblouis" / "tables"))
        found = ctypes.util.find_library("louis")
        for name in ([found] if found else []) + ["liblouis.so.20", "liblouis.dylib"]:
            for tdir in ("/usr/share/liblouis/tables", "/usr/local/share/liblouis/tables",
                         "/opt/homebrew/share/liblouis/tables"):
                out.append((Path(name), Path(tdir)))
    return out


def _try_load(dll: Path, tables: Path):
    if not tables.is_dir():
        return None
    if dll.is_absolute() and not dll.is_file():
        return None
    try:
        if sys.platform == "win32" and struct.calcsize("P") == 4:
            lib = ctypes.WinDLL(str(dll))
        else:
            lib = ctypes.CDLL(str(dll))
    except OSError as e:
        log.info("liblouis not loaded from %s: %s", dll, e)
        return None
    return lib


def load() -> str:
    """Load liblouis once. Returns its version; raises LouisError when it is not found."""
    global _lib, _char_size, _tables_dir, _dll_path
    with _lock:
        if _lib is not None:
            return version()
        for dll, tables in candidates():
            lib = _try_load(dll, tables)
            if lib is None:
                continue
            try:
                lib.lou_version.restype = ctypes.c_char_p
                lib.lou_charSize.restype = ctypes.c_int
                for fn in (lib.lou_translate, lib.lou_backTranslate):
                    fn.restype = ctypes.c_int
                    fn.argtypes = [ctypes.c_char_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int),
                                   ctypes.c_void_p, ctypes.POINTER(ctypes.c_int), ctypes.c_void_p,
                                   ctypes.c_char_p, ctypes.POINTER(ctypes.c_int),
                                   ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int), ctypes.c_int]
                lib.lou_getTable.restype = ctypes.c_void_p
                lib.lou_getTable.argtypes = [ctypes.c_char_p]
                _char_size = lib.lou_charSize()
            except AttributeError as e:
                log.info("%s is not liblouis: %s", dll, e)
                continue
            _lib, _tables_dir, _dll_path = lib, tables, dll
            log.info("liblouis %s from %s, tables %s", version(), dll, tables)
            return version()
        raise LouisError("liblouis, the braille translator, is missing from the program folder "
                         "(data\\liblouis). Install BRF Editor again, or run build.cmd when you use the source.")


def available() -> bool:
    try:
        load()
        return True
    except LouisError:
        return False


def version() -> str:
    return _lib.lou_version().decode("ascii", "replace") if _lib else ""


def tables_dir() -> Path:
    load()
    return _tables_dir


def library_path() -> Path | None:
    return _dll_path


OWN_TABLES = BUNDLE_DIR / "brfeditor" / "tables"          # BRF Editor's own tables, "@name" in a table list


def table_files(name: str) -> list[Path]:
    """The files of a table list "@own.cti,a.ctb"."""
    out = []
    for item in name.split(","):
        item = item.strip()
        out.append(OWN_TABLES / item[1:] if item.startswith("@") else tables_dir() / item)
    return out


def table_exists(name: str) -> bool:
    try:
        load()
    except LouisError:
        return False
    return all(p.is_file() for p in table_files(name))


class _TableList:
    """The table list as liblouis gets it: with "with _TableList(name) as arg".

    liblouis opens its files with the characters of the Windows code page and splits the list at commas.
    So when the program is in a folder with other letters (a Kannada user name, for example) or with a
    comma, it gets the names relative to the tables folder, which is made the current folder meanwhile.
    liblouis keeps a table once it has read it, so this is needed only the first time."""
    _read: set[str] = set()

    def __init__(self, name: str):
        self.files = [str(p) for p in table_files(name)]
        self.back = None

    def __enter__(self) -> bytes:
        plain = all(f.isascii() and "," not in f for f in self.files)
        self.arg = ",".join(self.files if plain else [self._relative(f) for f in self.files])
        if not plain and self.arg not in self._read:
            self.back = os.getcwd()
            os.chdir(tables_dir())
        return self.arg.encode(sys.getfilesystemencoding() or "utf-8")

    @staticmethod
    def _relative(path: str) -> str:
        try:
            return os.path.relpath(path, tables_dir())
        except ValueError:                       # on another drive
            return path

    def __exit__(self, *_exc):
        self._read.add(self.arg)
        if self.back is not None:
            os.chdir(self.back)


def check_table(name: str) -> bool:
    """True when liblouis can compile the table."""
    load()
    with _lock, _TableList(name) as arg:
        return bool(_lib.lou_getTable(arg))


# ----------------------------------------------------------------------
# widechar buffers
# ----------------------------------------------------------------------
def _encode(text: str):
    if _char_size == 2:
        data = text.encode("utf-16-le")
        n = len(data) // 2
        buf = (ctypes.c_uint16 * max(n, 1)).from_buffer_copy(data or b"\0\0")
    else:
        data = text.encode("utf-32-le")
        n = len(data) // 4
        buf = (ctypes.c_uint32 * max(n, 1)).from_buffer_copy(data or b"\0\0\0\0")
    return buf, n


def _new_buffer(n: int):
    return (ctypes.c_uint16 * n)() if _char_size == 2 else (ctypes.c_uint32 * n)()


def _decode(buf, n: int) -> str:
    raw = bytes(memoryview(buf).cast("B")[: n * _char_size])
    return raw.decode("utf-16-le" if _char_size == 2 else "utf-32-le", "replace")


def _units(text: str) -> list[int]:
    """Positions in liblouis are in widechar units; with UTF-16 a character above U+FFFF counts twice."""
    return [2 if (_char_size == 2 and ord(c) > 0xFFFF) else 1 for c in text]


def _call(fn, table: str, inbuf, inlen: int, mode: int, want_positions: bool):
    size = inlen * 4 + 64
    for _ in range(4):
        outbuf = _new_buffer(size)
        cin = ctypes.c_int(inlen)
        cout = ctypes.c_int(size)
        in_pos = (ctypes.c_int * size)() if want_positions else None
        with _lock, _TableList(table) as tbl:
            ok = fn(tbl, inbuf, ctypes.byref(cin), outbuf, ctypes.byref(cout), None, None,
                    None, in_pos, None, mode)
        if not ok:
            raise LouisError(f"liblouis could not use the table {table}")
        if cin.value >= inlen or size > inlen * 64 + 4096:
            pos = list(in_pos[: cout.value]) if want_positions else None
            return outbuf, cout.value, pos
        size *= 4
    raise LouisError("liblouis output too long")


# ----------------------------------------------------------------------
# public translation calls
# ----------------------------------------------------------------------
def translate_cells(table: str, text: str) -> str:
    """Text -> Unicode braille (one character per cell; a space becomes U+2800)."""
    load()
    if not text:
        return ""
    inbuf, n = _encode(text)
    out, m, _ = _call(_lib.lou_translate, table, inbuf, n, DOTS_IO | UC_BRL, False)
    res = _decode(out, m)
    # dotsIO without ucBrl on some builds: 0x8000 | mask
    return "".join(chr(0x2800 + (ord(c) & 0xFF)) if 0x8000 <= ord(c) <= 0x80FF else c for c in res)


def back_translate_cells(table: str, cells: str) -> tuple[str, list[int]]:
    """Unicode braille -> (text, input cell index of every output character).

    Characters that are not braille (line ends) are passed as they are."""
    load()
    if not cells:
        return "", []
    dots = "".join(chr(DOTS_IO_BIT | (ord(c) - 0x2800)) if 0x2800 <= ord(c) <= 0x28FF else c for c in cells)
    inbuf, n = _encode(dots)
    out, m, pos = _call(_lib.lou_backTranslate, table, inbuf, n, DOTS_IO, True)
    text = _decode(out, m)
    # positions are per widechar; turn them into per character for the (rare) surrogate pairs
    if _char_size == 2 and any(ord(c) > 0xFFFF for c in text):
        fixed, i = [], 0
        for c in text:
            fixed.append(pos[i] if i < len(pos) else (pos[-1] if pos else 0))
            i += 2 if ord(c) > 0xFFFF else 1
        pos = fixed
    return text, list(pos or [])


# ----------------------------------------------------------------------
# table list
# ----------------------------------------------------------------------
_META = re.compile(r"^#-(display-name|index-name):\s*(.+)$")


def list_tables() -> list[tuple[str, str]]:
    """[(file, display name)] of every table with a display name, sorted by name."""
    global _table_cache
    load()
    if _table_cache is None:
        out = []
        for p in sorted(_tables_dir.iterdir()):
            if p.suffix.lower() not in (".ctb", ".utb", ".tbl"):
                continue
            name = ""
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    for i, line in enumerate(f):
                        if i > 60:
                            break
                        m = _META.match(line.strip())
                        if m and (m.group(1) == "display-name" or not name):
                            name = m.group(2).strip()
            except OSError:
                continue
            if name:
                out.append((p.name, name, p.suffix))
        _table_cache = out
    return sorted(((f, n) for f, n, _ in _table_cache), key=lambda t: t[1].lower())
