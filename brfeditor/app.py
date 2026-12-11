"""Start-up: the window, or (with --convert) a batch conversion without the window."""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .config import APP_NAME, APP_VERSION, Settings, user_dir


def setup_logging() -> None:
    try:
        handler = logging.FileHandler(user_dir() / "brfeditor.log", encoding="utf-8", mode="w")
    except OSError:
        handler = logging.StreamHandler()
    logging.basicConfig(level=logging.INFO, handlers=[handler],
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def parse_args(argv):
    p = argparse.ArgumentParser(prog="BrfEditor", description=f"{APP_NAME} {APP_VERSION}")
    p.add_argument("files", nargs="*", help="BRF files or documents to open (or to convert with --convert)")
    p.add_argument("--convert", action="store_true",
                   help="convert the documents to braille with the batch settings, without the main window")
    p.add_argument("--quiet", action="store_true", help="with --convert: no window and no message at the end")
    p.add_argument("--language", help="with --convert: language key or table:<file>")
    p.add_argument("--format", choices=["brf", "brl", "unicode", "pef"], help="with --convert: braille format")
    return p.parse_args(argv)


def convert_cli(args) -> int:
    """Explorer starts one process per selected file: the first one collects them all."""
    from . import batch
    settings = Settings()
    opts = {k: v for k, v in (("language", args.language), ("format", args.format)) if v}
    batch.spool_add(args.files)
    lock = batch.LeaderLock()
    if not lock.acquire():
        return 0                                    # the leader takes this file
    try:
        all_results = []
        app = None
        while True:
            paths = batch.gather()
            files = batch.expand(paths)
            if not files:
                break
            if args.quiet:
                all_results += batch.convert_all(files, settings, None, opts)
            else:
                import wx
                if app is None:
                    app = wx.App(False)
                from .gui.main import run_batch
                all_results += run_batch(None, files, settings, opts)
        if args.quiet:
            print(batch.summary(all_results))
        return 0 if all(not r.error for r in all_results) else 1
    finally:
        lock.release()
        # files that arrived after the last look are taken by starting again
        if list(batch.spool_dir().glob("*.txt")):
            import subprocess
            subprocess.Popen([sys.executable] + ([] if getattr(sys, "frozen", False) else [sys.argv[0]]) +
                             ["--convert"] + (["--quiet"] if args.quiet else []))


def main(argv=None) -> int:
    setup_logging()
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.convert:
        return convert_cli(args)
    import wx
    from .gui.main import MainFrame
    app = wx.App(False)
    app.SetAppName(APP_NAME)
    frame = MainFrame(Settings(), [Path(f) for f in args.files])
    frame.Show()
    app.MainLoop()
    return 0
