"""Personal data is shared with earlier releases. IPC files are private to browse."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path


def home_dir() -> Path:
    raw = os.environ.get("BH_HOME") or os.environ.get("BROWSER_HARNESS_HOME")
    if raw:
        return Path(raw).expanduser().resolve()
    base = os.environ.get("XDG_CONFIG_HOME")
    if base:
        return (Path(base).expanduser() / "browser-harness").resolve()
    return (Path.home() / ".config" / "browser-harness").resolve()


def ensure_private_dir(path: Path) -> Path:
    existed = path.exists()
    path.mkdir(parents=True, exist_ok=True)
    if not existed and sys.platform != "win32":
        os.chmod(path, 0o700)
    return path


def runtime_dir():
    base = os.environ.get("BH_RUNTIME_DIR")
    return (Path(base).expanduser().resolve() if base else home_dir()) / "mstack-browse"


def tmp_dir():
    base = os.environ.get("BH_TMP_DIR")
    return Path(base).expanduser().resolve() / "mstack-browse" if base else runtime_dir() / "tmp"


def workspace_dir() -> Path:
    raw = os.environ.get("BH_AGENT_WORKSPACE")
    return ensure_private_dir(Path(raw).expanduser().resolve() if raw else home_dir() / "agent-workspace")


def load_preferences():
    """Only browser preferences from the personal workspace may affect runtime."""
    file = workspace_dir() / ".env"
    if not file.is_file():
        return
    for line in file.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip() in {
            "BH_VISUAL",
            "BH_DOMAIN_SKILLS",
            "BH_TAB_MARKER",
            "BH_IPC_TIMEOUT",
            "BH_OWNER_IDLE",
            "BH_OWNER_FORGET",
            "BH_CLOSE_IDLE_TABS",
            "BH_CDP_DENY",
            "BH_UPLOAD_DIR",
            "BH_DOWNLOAD_DIR",
            "BH_DEBUG_CLICKS",
        }:
            os.environ.setdefault(key.strip(), value.strip().strip(chr(34) + "'"))


def replace(source, target):
    """Rename a completed file or directory. Windows may still have it open
    briefly after closing. Never retry the operation that produced the data."""
    deadline = time.monotonic() + 0.5
    while True:
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if sys.platform != "win32" or time.monotonic() >= deadline:
                raise
            time.sleep(0.02)
