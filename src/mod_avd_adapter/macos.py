"""macOS Next uses the programs selected by the paired Manager, never a library search path."""

from __future__ import annotations

import hashlib
import os
import platform
import re
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

LIBRARY = Path("extras/libmodavd_extras.dylib")
CLI = Path("tools/modavd")
ENGINE = Path("sdk/engine-next/emulator")


def supported() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


def native(root: Path) -> bool:
    return supported() and (root / CLI).is_file()


def trusted(
    path: Path, *, directory: bool = False, private: bool = False
) -> os.stat_result:
    info = path.lstat()
    safe = (
        stat.S_ISDIR(info.st_mode)
        if directory
        else (stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    )
    if (
        not safe
        or info.st_uid != os.geteuid()
        or info.st_mode & (0o077 if private else 0o022)
    ):
        raise RuntimeError(f"ModAVD 目录权限或文件类型不安全，请检查 {path.name}")
    return info


def cli_path(root: Path) -> Path:
    root = root.resolve(strict=True)
    trusted(root, directory=True)
    trusted(root / "tools", directory=True)
    path = root / CLI
    if not trusted(path).st_mode & stat.S_IXUSR:
        raise RuntimeError("ModAVD 命令行没有执行权限")
    return path


def _private_directory(key: str) -> Path:
    path = Path.home().resolve(strict=True)
    for part in ("Library", "Application Support", "ModAVD", "AUTO-MAS", key):
        path /= part
        path.mkdir(exist_ok=True, mode=0o700)
        trusted(path, directory=True, private=part in ("AUTO-MAS", key))
    return path


def _checked_read(path: Path, limit: int, *, private: bool = False) -> bytes:
    before = trusted(path, private=private)
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as f:
        if not os.path.samestat(before, os.fstat(f.fileno())) or before.st_size > limit:
            raise RuntimeError("ModAVD 共享画面文件已变更或过大")
        data = f.read(limit + 1)
        if len(data) != before.st_size:
            raise RuntimeError("ModAVD 共享画面文件读取不完整")
        return data


def _store(path: Path, content: bytes, mode: int) -> None:
    if os.path.lexists(path):
        if _checked_read(path, len(content), private=True) != content:
            raise RuntimeError("ModAVD 本地连接文件校验失败")
        return
    # The key includes the complete profile and library digest. Concurrent
    # writers publish identical files, without an intermediate hard link.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        name = Path(temp.name)
        try:
            temp.write(content)
            temp.flush()
            os.fchmod(temp.fileno(), mode)
            os.replace(name, path)
        finally:
            name.unlink(missing_ok=True)


def _verify(path: Path) -> None:
    result = subprocess.run(
        [
            "/usr/bin/codesign",
            "--verify",
            "--strict",
            '-R=identifier "org.modavd.extras"',
            str(path),
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=10,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("ModAVDExtras 签名无效")


@dataclass(frozen=True)
class NextSource:
    library: Path
    producer: Path
    profile: Path
    port: int

    def config(self) -> dict[str, object]:
        return {
            "extras": {
                "modavd": {
                    "enable": True,
                    "lib": str(self.library),
                    "address": "modavd-next:" + str(self.profile),
                    "console_port": self.port,
                }
            }
        }


def prepare_source(root: Path, idx: str, response: object) -> NextSource:
    """Use the Manager's authenticated source, canonical instance path and exact port."""
    root = root.resolve(strict=True)
    if (
        not re.fullmatch("[012346789]", idx)
        or not isinstance(response, dict)
        or response.get("root") != str(root)
        or not isinstance(response.get("instances"), list)
    ):
        raise RuntimeError("ModAVD 安装位置或实例编号无效")
    trusted(root, directory=True)
    matches = [
        row
        for row in response["instances"]
        if isinstance(row, dict) and str(row.get("index")) == idx
    ]
    spec = response.get("modavd_extras")
    if len(matches) != 1 or not isinstance(spec, dict) or spec.get("api_version") != 5:
        raise RuntimeError(
            "需要已验签的 macOS Next 和 ModAVDExtras v5，请检查安装与本机登记"
        )
    item = matches[0]
    avd = root / "avd" / f"mas_{idx}.avd"
    ports = item.get("ports")
    port = ports.get("console") if isinstance(ports, dict) else None
    producer = spec.get("producer_path")
    lib = spec.get("lib")
    digest = spec.get("sha256")
    sdk = response.get("sdk")
    if (
        item.get("engine") != "next"
        or item.get("running") is not True
        or type(port) is not int
        or not 1 <= port <= 65535
        or item.get("path") != str(avd)
        or not isinstance(sdk, str)
        or not Path(sdk).is_absolute()
        or producer != str(Path(sdk) / "engine-next/bin/qemu-system-aarch64")
        or not isinstance(lib, str)
        or not Path(lib).is_absolute()
        or Path(lib).parts[-2:] != LIBRARY.parts
        or not isinstance(digest, str)
        or not re.fullmatch("[a-f0-9]{64}", digest)
        or any(c in str(root) + producer for c in "\r\n\0")
    ):
        raise RuntimeError("ModAVD 共享画面路径、端口或运行状态无效")
    path = Path(lib)
    writer = Path(producer)
    if (
        path.resolve(strict=True) != path
        or writer.resolve(strict=True) != writer
        or avd.resolve(strict=True) != avd
        or not writer.is_file()
    ):
        raise RuntimeError("ModAVD 共享画面路径不能含链接")
    info = trusted(avd, directory=True)
    profile = (
        f"modavd-next-v1\n{port}\n{idx}\n{info.st_dev}:{info.st_ino}\n{root}\n{writer}\n"
    ).encode()
    content = _checked_read(path, 16 << 20)
    if hashlib.sha256(content).hexdigest() != digest:
        raise RuntimeError("ModAVDExtras 文件摘要与 Manager 返回的值不一致")
    target = _private_directory(hashlib.sha256(profile + digest.encode()).hexdigest())
    library = target / LIBRARY.name
    _store(library, content, 0o700)
    _verify(library)
    config = target / "next.conf"
    _store(config, profile, 0o600)
    return NextSource(library, writer, config, port)
