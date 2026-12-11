# PyInstaller spec for BRF Editor (one folder build: dist\BrfEditor\BrfEditor.exe).
# Run by installer.cmd:  python -m PyInstaller installer\BrfEditor.spec
# liblouis is not packed into the exe: installer.cmd copies data\liblouis next to it,
# so the tables stay plain files that users can add to.
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH).parent

datas = [(str(ROOT / "docs"), "docs"), (str(ROOT / "brfeditor" / "tables"), "brfeditor/tables")]
binaries = []
hiddenimports = ["docx", "win32print"]
try:
    datas += collect_data_files("accessible_output2")
    hiddenimports += ["accessible_output2.outputs." + n for n in (
        "auto", "nvda", "jaws", "sapi5", "system_access", "window_eyes", "dolphin", "pc_talker", "zdsr")]
    hiddenimports += ["libloader.com", "win32com.client", "pythoncom", "pywintypes"]
except Exception:          # accessible_output2 is optional
    pass

a = Analysis(
    [str(ROOT / "BrfEditor.pyw")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "unittest", "pydoc_data", "test"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="BrfEditor",
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="BrfEditor", upx=False)
