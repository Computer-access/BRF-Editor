"""Windows Explorer integration for the current user (no administrator rights needed):
a "Convert to BRF with BRF Editor" command on documents and folders, "Open with BRF Editor"
for .brf files, and a Send To shortcut. The installer does the same for every user it installs for."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from .config import APP_ID, APP_NAME
from .documents import OPEN_EXTENSIONS

VERB = f"{APP_ID}.Convert"
BRF_EXTENSIONS = [".brf", ".brl"]


def command_line() -> str:
    """How Explorer starts the program."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = pyw if pyw.is_file() else Path(sys.executable)
    main = Path(__file__).resolve().parent.parent / "BrfEditor.pyw"
    return f'"{exe}" "{main}"'


def _set(root, path: str, values: dict) -> None:
    import winreg
    with winreg.CreateKeyEx(root, path, 0, winreg.KEY_WRITE) as k:
        for name, value in values.items():
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)


def _delete_tree(root, path: str) -> None:
    import winreg
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
            while True:
                try:
                    sub = winreg.EnumKey(k, 0)
                except OSError:
                    break
                _delete_tree(root, path + "\\" + sub)
        winreg.DeleteKey(root, path)
    except FileNotFoundError:
        pass


def sendto_link() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "SendTo" / f"{APP_NAME} (convert to BRF).lnk"


def register() -> None:
    import winreg
    root = winreg.HKEY_CURRENT_USER
    cmd = command_line()
    label = f"Convert to BRF with {APP_NAME}"
    for ext in OPEN_EXTENSIONS:
        base = rf"Software\Classes\SystemFileAssociations\{ext}\shell\{VERB}"
        _set(root, base, {"": label, "MultiSelectModel": "Player"})
        _set(root, base + r"\command", {"": f'{cmd} --convert "%1"'})
    base = rf"Software\Classes\Directory\shell\{VERB}"
    _set(root, base, {"": f"Convert documents in this folder to BRF with {APP_NAME}"})
    _set(root, base + r"\command", {"": f'{cmd} --convert "%1"'})
    for ext in BRF_EXTENSIONS:
        base = rf"Software\Classes\SystemFileAssociations\{ext}\shell\{APP_ID}.Open"
        _set(root, base, {"": f"Open with {APP_NAME}"})
        _set(root, base + r"\command", {"": f'{cmd} "%1"'})
    _make_sendto(cmd)
    _notify()


def unregister() -> None:
    import winreg
    root = winreg.HKEY_CURRENT_USER
    for ext in OPEN_EXTENSIONS:
        _delete_tree(root, rf"Software\Classes\SystemFileAssociations\{ext}\shell\{VERB}")
    _delete_tree(root, rf"Software\Classes\Directory\shell\{VERB}")
    for ext in BRF_EXTENSIONS:
        _delete_tree(root, rf"Software\Classes\SystemFileAssociations\{ext}\shell\{APP_ID}.Open")
    try:
        sendto_link().unlink()
    except OSError:
        pass
    _notify()


def is_registered() -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\Directory\shell\{VERB}"):
            return True
    except OSError:
        return False


def _make_sendto(cmd: str) -> None:
    """Send To shortcut, made with PowerShell (WScript.Shell) so no extra package is needed."""
    link = sendto_link()
    if getattr(sys, "frozen", False):
        target, args = sys.executable, "--convert"
    else:
        exe, main = cmd.split('" "')
        target, args = exe.strip('"'), f'"{main.strip(chr(34))}" --convert'
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK);"
          "$s.TargetPath=$env:TGT;$s.Arguments=$env:ARGS;$s.Save()")
    env = dict(os.environ, LNK=str(link), TGT=target, ARGS=args)
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], env=env,
                       capture_output=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        pass


def _notify() -> None:
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    except Exception:
        pass
