"""ModAVD v1.9.0 的外置存储状态应保留在宿主真实配置和操作提示中。"""

import json
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from auto_mas_core import config_manager
from auto_mas_core.devices import DeviceStatus

from mod_avd_adapter.cli import ModAvdCli, ProcessOutput
from mod_avd_adapter.config import ModAvdDevice, ModAvdGame
from mod_avd_adapter.control import Control
from mod_avd_adapter.driver import ModAvdDriver


def _instance(index: int, *, external: bool = False, unavailable: bool = False):
    """v1.9.0 Manager instanceInfoSnapshot 的停机行（不触碰真实分区）。"""
    console = 21000 + index * 2
    data = {
        "index": index,
        "name": f"mas_{index}",
        "title": f"instance {index}",
        "status": "offline",
        "running": False,
        "booted": False,
        "window": False,
        "busy": "",
        "pid": 0,
        "creation": "",
        "creation_error": "",
        "serial": f"emulator-{console}",
        "adb_address": f"127.0.0.1:{console + 1}",
        "ports": {"console": console, "adb": console + 1, "grpc": 8554 + index},
        "config": {
            "memory_mb": 6144,
            "cpu": 6,
            "fps": 60,
            "data_partition_gb": 64,
        },
        "initialized": True,
        "launcher": "org.modavd.launcher",
        "renderer": "host",
        "software_renderer": False,
        "path": (
            rf"D:\fake-external\mas_{index}.avd"
            if external
            else rf"C:\fake-root\avd\mas_{index}.avd"
        ),
    }
    if external:
        data["engine"] = "next"
    if unavailable:
        data.update(
            storage_unavailable=True,
            engine_caps={},
            path="",
            title=f"mas_{index}",
            config={},
            initialized=False,
            launcher="",
            renderer="",
        )
    return data


@asynccontextmanager
async def _session(tmp_path: Path, rows: list[dict]):
    package = tmp_path / "package"
    package.mkdir()
    calls = []

    async def runner(args, timeout, timeout_handler=None, breakaway=False, **kwargs):
        command = list(args[args.index("--json") + 1 :])
        calls.append(command)
        if command == ["list"]:
            return ProcessOutput(
                0, json.dumps({"ok": True, "data": {"instances": rows}}), ""
            )
        raise AssertionError(command)

    game = ModAvdGame.model_validate({"info": {"path": str(package)}})
    config_manager.register_root(game, tmp_path / "game.yaml")
    try:
        await game.activate()
        control = Control(config=game)
        game._game_control = control
        control._driver = ModAvdDriver(ModAvdCli(package, runner=runner))
        yield game, control, calls
    finally:
        await config_manager.flush()
        config_manager.unregister_root(game)


def _document(device: ModAvdDevice):
    document = device.model_dump(mode="json", context={"audience": "api"})
    actions = {hint["field"]: hint for hint in document["ui"]["hints"]["action"]}
    details = {hint["field"]: hint for hint in document["ui"]["hints"]["details"]}
    return document, actions, details


def _assert_available(device: ModAvdDevice):
    document, actions, details = _document(device)
    assert device.info.status == DeviceStatus.OFFLINE
    assert actions["open"]["editable"]
    assert actions["delete_instance"]["editable"]
    assert actions["settings"]["editable"]
    assert "storageUnavailable" not in details


def _assert_unavailable(device: ModAvdDevice, status: DeviceStatus):
    document, actions, details = _document(device)
    assert device.info.status == status
    assert document["details"]["storageUnavailable"] is True
    assert not details["storageUnavailable"]["editable"]
    assert "ModAVD" in details["storageUnavailable"]["description"]
    assert actions["settings"]["editable"] is False
    assert actions["delete_instance"]["editable"] is False
    assert all(not hint["editable"] for hint in actions.values())
    assert "forget-storage" not in actions and "resume-delete" not in actions


@pytest.mark.asyncio
async def test_storage_unavailable_is_not_ready_to_start(tmp_path):
    ordinary = _instance(0)
    external = _instance(1, external=True)
    external["storage_unavailable"] = False
    missing = _instance(2, external=True, unavailable=True)
    rows = [ordinary, external, missing]
    async with _session(tmp_path, rows) as (game, control, calls):
        await control.refresh()
        assert len(list(game.devices.values())) == 3
        _assert_available(game.devices["0"])
        _assert_available(game.devices["1"])
        missing_device = game.devices["2"]
        assert missing_device.info.adb_address == missing["adb_address"]
        _assert_unavailable(missing_device, DeviceStatus.ERROR)
        assert await control.overview_statuses() == {
            "0": DeviceStatus.OFFLINE,
            "1": DeviceStatus.OFFLINE,
            "2": DeviceStatus.ERROR,
        }
        assert calls == [["list"], ["list"]]


@pytest.mark.asyncio
async def test_storage_restored_keeps_uuid_and_reenables_controls(tmp_path):
    healthy = _instance(0, external=True)
    rows = [healthy]
    async with _session(tmp_path, rows) as (game, control, calls):
        await control.refresh()
        before = game.devices["0"]
        uid = before.uid
        backup = {"cpu": 2}
        before.session.backup = backup
        await before.commit()
        rows[:] = [_instance(0, external=True, unavailable=True)]
        await control.refresh()
        missing = game.devices["0"]
        assert missing.uid == uid and missing.session.backup == backup
        _assert_unavailable(missing, DeviceStatus.ERROR)

        rows[:] = [healthy]
        await control.refresh()
        restored = game.devices["0"]
        assert restored.uid == uid
        assert restored.session.backup == backup
        assert restored.info.adb_address == healthy["adb_address"]
        _assert_available(restored)
        assert restored.details.storageUnavailable is False
        assert calls == [["list"], ["list"], ["list"]]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,busy,expected",
    [
        ("offline", "starting", DeviceStatus.STARTING),
        ("offline", "stopping", DeviceStatus.CLOSEING),
        ("creating", "", DeviceStatus.CREATING),
    ],
)
async def test_storage_unavailable_retains_transition_but_disables_actions(
    tmp_path, status, busy, expected
):
    row = _instance(0, external=True, unavailable=True)
    row.update(status=status, busy=busy)
    async with _session(tmp_path, [row]) as (game, control, calls):
        await control.refresh()
        _assert_unavailable(game.devices["0"], expected)
        assert calls == [["list"]]


@pytest.mark.asyncio
@pytest.mark.parametrize("flag", ["storage_root_moved", "storage_removing"])
async def test_manager_owns_special_storage_recovery_actions(tmp_path, flag):
    row = _instance(0, external=True, unavailable=True)
    row[flag] = True
    async with _session(tmp_path, [row]) as (game, control, calls):
        await control.refresh()
        _assert_unavailable(game.devices["0"], DeviceStatus.ERROR)
        assert calls == [["list"]]


def test_old_saved_details_without_storage_flag():
    old = ModAvdDevice.model_validate({"details": {"memoryMb": 4096}})
    assert old.details.memoryMb == 4096
    assert getattr(old.details, "storageUnavailable", False) is False
    assert "storageUnavailable" not in _document(old)[2]
