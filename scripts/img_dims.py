"""读取本地封面图的像素尺寸（零第三方依赖，构建期用于 width/height 预留位）。"""
from __future__ import annotations

import struct
from pathlib import Path

_CACHE: dict[str, tuple[int, int] | None] = {}


def image_size(path: Path) -> tuple[int, int] | None:
    try:
        b = path.read_bytes()
    except OSError:
        return None
    # PNG: IHDR width/height at bytes 16..24
    if len(b) >= 24 and b[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", b[16:24])
        return (w, h) if w and h else None
    # JPEG: scan SOF markers
    if len(b) >= 4 and b[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(b):
            if b[i] != 0xFF:
                i += 1
                continue
            marker = b[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", b[i + 5:i + 9])
                return (w, h) if w and h else None
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seg_len = struct.unpack(">H", b[i + 2:i + 4])[0]
            i += 2 + max(seg_len, 2)
        return None
    # WebP: VP8X canvas size (24-bit LE minus 1)
    if len(b) >= 30 and b[:4] == b"RIFF" and b[8:12] == b"WEBP" and b[12:16] == b"VP8X":
        w = int.from_bytes(b[24:27], "little") + 1
        h = int.from_bytes(b[27:30], "little") + 1
        return (w, h) if w and h else None
    return None


def cover_size(cov: str, root: Path) -> tuple[int, int] | None:
    cov = (cov or "").strip()
    if not cov or cov.startswith(("http://", "https://")):
        return None
    if cov in _CACHE:
        return _CACHE[cov]
    for base in (root / "assets_src", root / "site" / "assets"):
        p = base / cov
        if p.is_file():
            size = image_size(p)
            _CACHE[cov] = size
            return size
    _CACHE[cov] = None
    return None
