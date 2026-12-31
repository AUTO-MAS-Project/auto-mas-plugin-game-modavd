"""Exercise the Darwin layout without starting a guest or loading a real dylib."""

import ctypes
import hashlib
import os
import stat
from unittest.mock import AsyncMock

import pytest

from mod_avd_adapter import macos, updater
from mod_avd_adapter.cli import ModAvdCli
from mod_avd_adapter.discovery import search_installations
from mod_avd_adapter.driver import _require_next_components
from mod_avd_adapter.maafw_extras import avd_extras_supported
from mod_avd_adapter.paths import manager_key_exe, root_from_selected_path
from mod_avd_adapter.preview import _OpenParams, _WatchParams


@pytest.fixture
def layout(tmp_path, monkeypatch):
    if os.name != "posix":
        pytest.skip("POSIX owner, inode and mode checks")
    tmp_path = tmp_path.resolve()
    root = tmp_path / "中文 Next"
    home = tmp_path / "home"
    home.mkdir(mode=0o700)
    root.mkdir(mode=0o700)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(macos, "supported", lambda: True)
    monkeypatch.setattr(macos, "_verify", lambda path: None)
    for relative in (
        macos.CLI,
        macos.LIBRARY,
        macos.ENGINE,
        "sdk/engine-next/bin/qemu-system-aarch64",
    ):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        path.write_bytes(b"executable")
        path.chmod(0o700)
    avd = root / "avd/mas_1.avd"
    avd.mkdir(mode=0o700, parents=True)
    return root, {
        "root": str(root),
        "sdk": str(root / "sdk"),
        "instances": [
            {
                "index": 1,
                "ports": {"console": 31210},
                "engine": "next",
                "running": True,
                "path": str(avd),
            }
        ],
        "modavd_extras": {
            "api_version": 5,
            "lib": str(root / macos.LIBRARY),
            "sha256": hashlib.sha256(b"executable").hexdigest(),
            "producer_path": str(root / "sdk/engine-next/bin/qemu-system-aarch64"),
        },
    }


def test_paths_and_discovery(layout, monkeypatch):
    root, _ = layout
    alias = root.with_name("alias")
    alias.symlink_to(root, target_is_directory=True)
    assert manager_key_exe(root) == root / macos.ENGINE
    for path in (
        root / macos.CLI,
        root / "tools/modavd-manager",
        root / macos.ENGINE,
        root / "ModAVD.app",
    ):
        assert root_from_selected_path(path) == root
    monkeypatch.setenv("MODAVD_ROOT", str(alias))
    assert search_installations() == [alias]
    assert ModAvdCli(alias).exe == root / macos.CLI
    (root / "tools").chmod(0o777)
    assert not search_installations()
    with pytest.raises(RuntimeError):
        ModAvdCli(root)


def test_next_driver_profile(layout):
    root, response = layout
    source = macos.prepare_source(root, "1", response)
    assert source == macos.prepare_source(root, "1", response)
    assert source.library.read_bytes() == b"executable"
    assert source.library != root / macos.LIBRARY
    assert stat.S_IMODE(source.profile.stat().st_mode) == 0o600
    assert stat.S_IMODE(source.profile.parent.stat().st_mode) == 0o700
    info = (root / "avd/mas_1.avd").stat()
    assert source.profile.read_text().splitlines() == [
        "modavd-next-v1",
        "31210",
        "1",
        f"{info.st_dev}:{info.st_ino}",
        str(root),
        str(source.producer),
    ]
    assert source.config() == {
        "extras": {
            "modavd": {
                "enable": True,
                "console_port": 31210,
                "lib": str(source.library),
                "address": "modavd-next:" + str(source.profile),
            }
        }
    }
    source.profile.chmod(0o644)
    with pytest.raises(RuntimeError):
        macos.prepare_source(root, "1", response)


@pytest.mark.parametrize(
    "case",
    [
        "no-source",
        "old-lib",
        "off",
        "wrong-index",
        "port",
        "hash",
        "symlink",
        "wrong-path",
        "avd",
        "duplicate",
        "writer",
        "bad-cache",
    ],
)
def test_reject_unverified_binding(layout, case):
    root, response = layout
    row = response["instances"][0]
    spec = response["modavd_extras"]
    if case == "no-source":
        del response["modavd_extras"]
    elif case == "old-lib":
        spec["api_version"] = 4
    elif case == "off":
        row["running"] = False
    elif case == "wrong-index":
        row["index"] = 2
    elif case == "port":
        row["ports"]["console"] = True
    elif case == "hash":
        spec["sha256"] = "a" * 64
    elif case == "symlink":
        p = root / macos.LIBRARY
        p.unlink()
        p.symlink_to(root / macos.CLI)
    elif case == "wrong-path":
        spec["lib"] = str(root / macos.CLI)
    elif case == "avd":
        row["path"] = str(root / "avd/mas_2.avd")
    elif case == "duplicate":
        response["instances"].append(row)
    elif case == "writer":
        spec["producer_path"] = str(root / macos.CLI)
    elif case == "bad-cache":
        macos.prepare_source(root, "1", response).library.write_bytes(b"bad")
    with pytest.raises(RuntimeError):
        macos.prepare_source(root, "1", response)


def test_version_flags_and_components():
    assert not avd_extras_supported("5.16.2", native=True)
    assert avd_extras_supported("6.0.0", native=True)
    assert avd_extras_supported(None, native=True) is None
    if ctypes.sizeof(ctypes.c_void_p) == 8:
        assert ctypes.sizeof(_OpenParams) == _WatchParams.producer_path.offset == 40
        assert ctypes.sizeof(_WatchParams) == 56
    rows = [
        {"id": ident, "installed": True, "optional": False}
        for ident in ("platform-tools", "system-image", "emulator", "emulator-sdk")
    ]
    _require_next_components(
        {"components": rows}, allows_classic_creation=False, native=True
    )
    with pytest.raises(RuntimeError):
        _require_next_components({"components": rows}, allows_classic_creation=False)
    for i in range(len(rows)):
        with pytest.raises(RuntimeError):
            _require_next_components(
                {"components": rows[:i] + rows[i + 1 :]},
                allows_classic_creation=False,
                native=True,
            )


@pytest.mark.asyncio
async def test_cli_never_sends_dpapi_on_macos(layout, monkeypatch):
    root, _ = layout
    cli = ModAvdCli(root)
    call = AsyncMock(return_value={})
    monkeypatch.setattr(cli, "_call", call)
    monkeypatch.setattr(
        updater, "update_settings", lambda: pytest.fail("serialized host credentials")
    )
    assert updater.Updater(cli)._settings().cdk_dpapi == ""
    await cli.update("check", source="mirrorchyan", cdk_dpapi="no-forward")
    assert call.call_args.args == ("update", "check")
    await cli.list_extras()
    assert call.call_args.args == ("list", "--extras")
