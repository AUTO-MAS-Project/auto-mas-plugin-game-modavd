"""发现本地 Windows 整包和明确选择的 macOS Next 安装。"""

import ctypes
import os
import stat
from collections.abc import Callable
from pathlib import Path

from . import macos
from .paths import root_key


def _fixed_drives() -> tuple[Path, ...]:
    if os.name != "nt":
        return ()
    get_drive_type = ctypes.windll.kernel32.GetDriveTypeW  # type: ignore[attr-defined]
    # DRIVE_FIXED; do not probe removable drives or mapped network drives.
    return tuple(
        Path(drive)
        for drive in os.listdrives()  # type: ignore[attr-defined]
        if get_drive_type(ctypes.c_wchar_p(drive)) == 3
    )


def _plain_path(path: Path, matches: Callable[[int], bool]) -> bool:
    try:
        info = path.lstat()
    except (OSError, ValueError):
        return False
    # Check parents in order rather than traversing junctions into other drives.
    return matches(info.st_mode) and not (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _is_installation(root: Path, drive: Path) -> bool:
    directory = drive
    for part in root.relative_to(drive).parts:
        directory /= part
        if not _plain_path(directory, stat.S_ISDIR):
            return False
    tools = root / "tools"
    return (
        _plain_path(root / "ModAVD.exe", stat.S_ISREG)
        and _plain_path(tools, stat.S_ISDIR)
        and _plain_path(tools / "modavd.exe", stat.S_ISREG)
    )


def search_installations() -> list[Path]:
    """只读取显式根目录和各本地固定盘上的官方示例目录，不启动程序。"""
    drives = _fixed_drives()
    candidates = [drive / "ModAVD" for drive in drives]
    if configured := os.environ.get("MODAVD_ROOT", "").strip():
        candidates.insert(0, Path(configured))
        selected = Path(configured)
        if (
            selected.is_absolute()
            and ".." not in selected.parts
            and macos.native(selected)
        ):
            try:
                macos.cli_path(selected)
            except (RuntimeError, OSError):
                return []
            return [selected]
    found: dict[str, Path] = {}
    for root in candidates:
        if not root.is_absolute() or ".." in root.parts:
            continue
        drive = next((drive for drive in drives if root.is_relative_to(drive)), None)
        if drive is not None and _is_installation(root, drive):
            found.setdefault(root_key(root), root)
    return list(found.values())
