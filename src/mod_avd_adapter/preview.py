"""通过安装目录自带的 ModAVDExtras 读取共享帧。"""

import ctypes as C
from pathlib import Path

from PIL import Image

from . import macos


class _OpenParams(C.Structure):
    _fields_ = [
        ("size", C.c_uint32),
        ("adb_address", C.c_char_p),
        ("console_port", C.c_int),
        ("client_name", C.c_char_p),
        ("flags", C.c_uint32),
        ("timeout_ms", C.c_int),
    ]


class _WatchParams(_OpenParams):
    _fields_ = [
        ("producer_path", C.c_char_p),
        ("console_token_path", C.c_char_p),
    ]


class _FrameInfo(C.Structure):
    _fields_ = [
        ("size", C.c_uint32),
        ("width", C.c_int32),
        ("height", C.c_int32),
        ("stride", C.c_int32),
        ("format", C.c_uint32),
        ("frame_number", C.c_uint32),
        ("timestamp_us", C.c_uint64),
    ]


def capture_frame(
    root: Path,
    console_port: int,
    *,
    portrait: bool = False,
    source: macos.NextSource | None = None,
) -> Image.Image:
    if source is not None:
        from _ctypes import dlclose as close_library

        if source.port != console_port:
            raise RuntimeError("ModAVD 端口不匹配")
        path = source.library
    else:
        from _ctypes import FreeLibrary as close_library

        path = root / "extras" / "modavd_extras.dll"
    sdk = C.CDLL(str(path))
    try:
        sdk.modavd_open.argtypes = [C.POINTER(_OpenParams), C.POINTER(C.c_void_p)]
        sdk.modavd_close.argtypes = [C.c_void_p]
        sdk.modavd_close.restype = None
        sdk.modavd_capture.argtypes = [
            C.c_void_p,
            C.c_int,
            C.c_uint32,
            C.c_uint32,
            C.c_void_p,
            C.c_size_t,
            C.POINTER(_FrameInfo),
        ]
        params: _OpenParams
        if source is not None:
            if sdk.modavd_api_version() < 5:
                raise RuntimeError("Next 共享画面需要 ModAVDExtras v5")
            params = _WatchParams()
            params.flags = 3  # NO_START | WATCH; never start WebRTC or open a console
            params.producer_path = str(source.producer).encode()
        else:
            params = _OpenParams()
        params.size = C.sizeof(params)
        params.console_port = console_port
        params.client_name = b"AUTO-MAS overview"
        params.timeout_ms = 1000
        handle = C.c_void_p()
        if sdk.modavd_open(C.byref(params), C.byref(handle)) != 0:
            raise RuntimeError("ModAVD frame sharing unavailable")
        try:
            info = _FrameInfo(size=C.sizeof(_FrameInfo))
            # MODAVD_FMT_BGRA, 自顶向下。分辨率变化时下次刷新重新查询。
            capture = sdk.modavd_capture
            if capture(handle, 0, 1, 0, None, 0, C.byref(info)):
                raise RuntimeError("ModAVD frame unavailable")
            length = info.height * info.stride
            if (
                min(info.width, info.height) <= 0
                or info.stride < 4 * info.width
                or length > 128 * 1024**2
            ):
                raise RuntimeError("Invalid ModAVD frame dimensions")
            pixels = C.create_string_buffer(length)
            if capture(handle, 0, 1, 0, pixels, length, C.byref(info)):
                raise RuntimeError("ModAVD frame changed during capture")
            image = Image.frombytes(
                "RGB", (info.width, info.height), pixels.raw, "raw", "BGRX", info.stride
            )
            return (
                image.transpose(Image.Transpose.ROTATE_270)
                if portrait and image.width > image.height
                else image
            )
        finally:
            sdk.modavd_close(handle)
    finally:
        close_library(sdk._handle)
