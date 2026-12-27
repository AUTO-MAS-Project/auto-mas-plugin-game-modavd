"""ModAVD 查找只做有界、只读的本地布局检查。"""

import asyncio
import subprocess
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from mod_avd_adapter import control, discovery
from mod_avd_adapter.paths import manager_key_exe


def _portable(root: Path) -> Path:
    (root / "tools").mkdir(parents=True)
    (root / "ModAVD.exe").touch()
    (root / "tools" / "modavd.exe").touch()
    return root


def test_explicit_installation_is_first_then_fixed_drive_examples(
    tmp_path, monkeypatch
):
    a, b = tmp_path / "first", tmp_path / "second"
    explicit = _portable(b / "Custom" / "ModAVD under test")
    first = _portable(a / "ModAVD")
    second = _portable(b / "ModAVD")
    monkeypatch.setattr(discovery, "_fixed_drives", lambda: (a, b))
    monkeypatch.setenv("MODAVD_ROOT", str(explicit))
    assert discovery.search_installations() == [explicit, first, second]
    monkeypatch.setenv("MODAVD_ROOT", str(second))
    assert discovery.search_installations() == [second, first]


def test_missing_markers_outside_and_arbitrary_folders_are_not_discovered(
    tmp_path, monkeypatch
):
    local = tmp_path / "local"
    unrelated = _portable(tmp_path / "not-local" / "ModAVD")
    _portable(local / "unrelated" / "ModAVD")
    partial = local / "ModAVD"
    partial.mkdir()
    (partial / "ModAVD.exe").touch()
    (partial / "tools").mkdir()
    (partial / "tools" / "modavd.exe").mkdir()
    monkeypatch.setattr(discovery, "_fixed_drives", lambda: (local,))
    for raw in (str(unrelated), "relative/ModAVD", str(local / ".." / "not-local")):
        monkeypatch.setenv("MODAVD_ROOT", raw)
        assert discovery.search_installations() == []


def test_candidate_through_link_is_not_discovered(tmp_path, monkeypatch):
    drive = tmp_path / "local"
    drive.mkdir()
    target = _portable(tmp_path / "other" / "ModAVD")
    try:
        (drive / "ModAVD").symlink_to(target, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"symlinks unavailable: {error}")
    monkeypatch.setattr(discovery, "_fixed_drives", lambda: (drive,))
    monkeypatch.delenv("MODAVD_ROOT", raising=False)
    assert discovery.search_installations() == []


def test_no_fixed_local_drives_returns_no_result(tmp_path, monkeypatch):
    monkeypatch.setattr(discovery, "_fixed_drives", lambda: ())
    monkeypatch.setenv("MODAVD_ROOT", str(_portable(tmp_path / "ModAVD")))
    assert discovery.search_installations() == []


def test_search_returns_a_cold_next_compatible_folder_without_running_cli(
    tmp_path, monkeypatch
):
    root = _portable(tmp_path / "ModAVD")
    monkeypatch.setattr(discovery, "_fixed_drives", lambda: (tmp_path,))
    monkeypatch.delenv("MODAVD_ROOT", raising=False)
    cli = AsyncMock(side_effect=AssertionError("discovery must not execute the CLI"))
    monkeypatch.setattr(control, "resolve_cli", cli)

    def unexpected_launch(*args, **kwargs):
        raise AssertionError("discovery must not launch a subprocess")

    monkeypatch.setattr(subprocess, "Popen", unexpected_launch)
    (entry,) = asyncio.run(control.search())
    (repeated,) = asyncio.run(control.search())
    assert entry.uid == repeated.uid
    assert entry.info.type == "emulator"
    assert entry.info.path == manager_key_exe(root)
    assert not entry.info.path.exists()  # A next-only install need not have Classic.
    assert entry.model_dump(context={"audience": "api"})["info"]["path"] == str(root)
    assert len(entry.devices) == 0
    cli.assert_not_awaited()


def test_search_preserves_host_path_policy(tmp_path, monkeypatch):
    invalid = _portable(tmp_path / "host")
    valid = _portable(tmp_path / "ModAVD")
    monkeypatch.chdir(invalid)
    monkeypatch.setattr(discovery, "_fixed_drives", lambda: (tmp_path,))
    monkeypatch.setenv("MODAVD_ROOT", str(invalid))
    (entry,) = asyncio.run(control.search())
    assert entry.info.path == manager_key_exe(valid)
