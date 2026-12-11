"""Windows desktop shortcut for the Abaqus-Lite launcher.

The browser asks; this module runs the repository's own
``create-abaqus-lite-shortcut.cmd`` with fixed arguments. That script builds
``Abaqus-Lite.exe`` (with the current icon) and asks it to place
``Abaqus-Lite.lnk`` on the user's desktop.
"""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = "create-abaqus-lite-shortcut.cmd"
SHORTCUT = "Abaqus-Lite.lnk"
TIMEOUT = 120
CSIDL_DESKTOPDIRECTORY = 0x10


def desktop() -> Path:
    """The user's real desktop folder, including a OneDrive-redirected one."""
    if os.name != "nt":
        return Path.home() / "Desktop"
    buffer = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL_DESKTOPDIRECTORY, None, 0, buffer) == 0:
        return Path(buffer.value)
    return Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"


def status() -> dict:
    available = os.name == "nt" and (ROOT / SCRIPT).is_file()
    shortcut = desktop() / SHORTCUT
    return {"available": available, "exists": shortcut.is_file(), "path": str(shortcut)}


def create() -> dict:
    if os.name != "nt":
        raise ValueError("The desktop shortcut is available on Windows only.")
    if not (ROOT / SCRIPT).is_file():
        raise ValueError(f"{SCRIPT} is missing from the workbench folder.")
    try:
        completed = subprocess.run(
            [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", SCRIPT],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"The desktop shortcut could not be created: {exc}") from exc
    if completed.returncode:
        detail = (completed.stdout + completed.stderr).strip().splitlines()
        raise ValueError(
            "The desktop shortcut could not be created"
            + (": " + detail[-1] if detail else ".")
        )
    result = status()
    if not result["exists"]:
        raise ValueError("The shortcut script finished, but no shortcut appeared on the desktop.")
    return result
