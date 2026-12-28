"""Converting many documents to BRF with the saved batch settings.

Used by Tools > Batch convert, by the command line
    BrfEditor.exe --convert FILE_OR_FOLDER ...
and by the Explorer context menu ("Convert to BRF with BRF Editor") and Send To.

Explorer starts the program once for every selected file.  The first process becomes the
leader: the others leave their file in the spool folder and exit, and the leader converts
them all in one run with one progress window.
"""
from __future__ import annotations

import logging
import itertools
import os
import time
from dataclasses import dataclass
from pathlib import Path

from . import brf, documents
from .config import Settings, user_dir
from .translator import Translator

log = logging.getLogger(__name__)


@dataclass
class Result:
    source: Path
    target: Path | None
    pages: int = 0
    error: str = ""
    skipped: bool = False
    left_out: str = ""      # characters that have no braille in the table


def expand(paths) -> list[Path]:
    """Files and folders -> the supported documents (folders: their top level only)."""
    out: list[Path] = []
    seen = set()
    for p in paths:
        p = Path(p)
        items = sorted(p.iterdir()) if p.is_dir() else [p]
        for f in items:
            if f.is_file() and f.suffix.lower() in documents.OPEN_EXTENSIONS:
                key = os.path.normcase(str(f.resolve()))
                if key not in seen:
                    seen.add(key)
                    out.append(f)
    return out


def target_for(src: Path, opts: dict) -> Path:
    ext = brf.FORMAT_EXT.get(opts.get("format", "brf"), ".brf")
    where = opts.get("output", "same")
    if where == "subfolder":
        folder = src.parent / (opts.get("subfolder") or "BRF")
    elif where == "folder" and opts.get("folder"):
        folder = Path(opts["folder"])
    else:
        folder = src.parent
    name = src.stem + ext
    if ext == ".txt" and folder == src.parent:
        name = src.stem + ".braille.txt"
    return folder / name


def convert_file(src: Path, settings: Settings, translator: Translator | None = None,
                 opts: dict | None = None, page: dict | None = None) -> Result:
    opts = dict(settings["batch"], **(opts or {}))
    page = page or settings.batch_page()
    target = target_for(src, opts)
    if target.exists() and not opts.get("overwrite"):
        stem, ext = target.stem, target.suffix
        n = 2
        while target.exists():
            target = target.with_name(f"{stem} ({n}){ext}")
            n += 1
    try:
        tr = translator or Translator(opts.get("language") or settings["language"], settings["digits"],
                                      settings["skip_danda_space"])
        tr.left_out.clear()
        blocks = documents.open_document(src, settings["text_paragraphs"])
        doc = brf.layout(blocks, tr.to_cells, page)
        target.parent.mkdir(parents=True, exist_ok=True)
        brf.write(doc, target, opts.get("format", "brf"), page, title=src.stem)
        return Result(src, target, len(doc.pages), left_out=tr.left_out_message())
    except Exception as e:          # one bad file must not stop the others
        log.exception("batch: %s", src)
        return Result(src, None, error=str(e) or e.__class__.__name__)


def convert_all(files, settings: Settings, progress=None, opts: dict | None = None) -> list[Result]:
    """progress(i, total, path) is called before each file; it may return False to stop."""
    opts = dict(settings["batch"], **(opts or {}))
    tr = Translator(opts.get("language") or settings["language"], settings["digits"], settings["skip_danda_space"])
    files = list(files)
    results = []
    for i, f in enumerate(files):
        if progress and progress(i, len(files), f) is False:
            break
        results.append(convert_file(Path(f), settings, tr, opts))
    return results


def summary(results: list[Result]) -> str:
    ok = [r for r in results if not r.error]
    bad = [r for r in results if r.error]
    lines = [f"{len(ok)} of {len(results)} files converted."]
    for r in bad:
        lines.append(f"Not converted: {r.source.name}: {r.error}")
    for r in ok:
        if r.left_out:
            lines.append(f"{r.source.name}: {r.left_out}")
    if ok:
        folders = sorted({str(r.target.parent) for r in ok})
        lines.append("Saved in: " + "; ".join(folders))
    return "\n".join(lines)


# ----------------------------------------------------------------------
# collecting the files of one Explorer selection
# ----------------------------------------------------------------------
def spool_dir() -> Path:
    d = user_dir() / "spool"
    d.mkdir(parents=True, exist_ok=True)
    return d


_spool_count = itertools.count()


def spool_add(paths) -> None:
    # the Windows clock can give two calls the same time, so a counter keeps the names apart
    name = f"{time.time_ns():020d}-{os.getpid()}-{next(_spool_count):06d}.txt"
    tmp = spool_dir() / (name + ".tmp")
    tmp.write_text("\n".join(str(Path(p).resolve()) for p in paths), encoding="utf-8")
    os.replace(tmp, spool_dir() / name)


def spool_take() -> list[str]:
    out = []
    for f in sorted(spool_dir().glob("*.txt")):
        try:
            out += [line for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
            f.unlink()
        except OSError:
            pass
    return out


class LeaderLock:
    """An exclusive lock file; only one process converts at a time."""

    def __init__(self):
        self.path = spool_dir() / "leader.lock"
        self.fh = None

    def acquire(self) -> bool:
        try:
            self.fh = open(self.path, "a+")
        except OSError:
            return False
        try:
            if os.name == "nt":
                import msvcrt
                self.fh.seek(0)
                msvcrt.locking(self.fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            self.fh.close()
            self.fh = None
            return False

    def release(self) -> None:
        if not self.fh:
            return
        try:
            if os.name == "nt":
                import msvcrt
                self.fh.seek(0)
                msvcrt.locking(self.fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        self.fh.close()
        self.fh = None


def gather(wait_quiet: float = 1.0, max_wait: float = 8.0) -> list[str]:
    """Wait until no new spool files came for wait_quiet seconds, then take them all."""
    start = time.monotonic()
    last_count = -1
    quiet_since = time.monotonic()
    while time.monotonic() - start < max_wait:
        count = len(list(spool_dir().glob("*.txt")))
        if count != last_count:
            last_count = count
            quiet_since = time.monotonic()
        elif time.monotonic() - quiet_since >= wait_quiet:
            break
        time.sleep(0.15)
    return spool_take()
