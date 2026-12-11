#!/usr/bin/env python3
"""Regenerate the MiniMax Code plugin icons (MIT, pawstack-original artwork).

Variant C (owner-selected): Teal Guard Shield Paw on a rounded tile, rendered
with 4x4 supersampling as 8-bit RGBA PNGs via stdlib zlib + struct.

Run from anywhere:

    python -B adapters/mcode/assets/make_icons.py
"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

SIZE = 128
SS = 4  # supersamples per axis

# (tile_bg, shield_border, shield_fill, paw_col) as RGB
THEMES = {
    "icon.png": (
        (241, 245, 249),
        (15, 118, 110),
        (255, 255, 255),
        (15, 23, 42),
    ),
    "icon-dark.png": (
        (15, 23, 42),
        (45, 212, 191),
        (30, 41, 59),
        (240, 253, 250),
    ),
}

TILE_INSET = 0.04
TILE_RADIUS = 0.22
SHIELD_BORDER = 0.042

# (cx, cy, rx, ry, rotation_degrees)
PADS = (
    (0.50, 0.62, 0.155, 0.125, 0.0),
    (0.32, 0.45, 0.058, 0.076, -24.0),
    (0.43, 0.34, 0.060, 0.079, -8.0),
    (0.57, 0.34, 0.060, 0.079, 8.0),
    (0.68, 0.45, 0.058, 0.076, 24.0),
)


def in_tile(x: float, y: float) -> bool:
    lo, hi, r = TILE_INSET, 1.0 - TILE_INSET, TILE_RADIUS
    if not (lo <= x <= hi and lo <= y <= hi):
        return False
    cx = min(max(x, lo + r), hi - r)
    cy = min(max(y, lo + r), hi - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def in_shield(x: float, y: float, inset: float = 0.0) -> bool:
    top = 0.13 + inset
    bot = 0.89 - inset
    if y < top or y > bot:
        return False
    half_top = 0.34 - inset * 0.95
    if half_top <= 0:
        return False
    if y <= 0.50:
        t = (y - top) / max(0.001, 0.50 - top)
        half_w = half_top * (1.0 - 0.06 * t)
    else:
        t = (y - 0.50) / max(0.001, bot - 0.50)
        half_w = half_top * 0.94 * (1.0 - t ** 1.55)
    return abs(x - 0.50) <= half_w


def in_pad(x: float, y: float) -> bool:
    for cx, cy, rx, ry, rot in PADS:
        a = math.radians(rot)
        dx, dy = x - cx, y - cy
        u = dx * math.cos(a) + dy * math.sin(a)
        v = -dx * math.sin(a) + dy * math.cos(a)
        if (u / rx) ** 2 + (v / ry) ** 2 <= 1.0:
            return True
    return False


def render(
    tile_bg: tuple[int, int, int],
    shield_border: tuple[int, int, int],
    shield_fill: tuple[int, int, int],
    paw_col: tuple[int, int, int],
) -> bytes:
    rows = []
    n = SS * SS
    for py in range(SIZE):
        row = bytearray([0])  # PNG filter type 0
        for px in range(SIZE):
            r_sum = g_sum = b_sum = a_sum = 0
            for sy in range(SS):
                for sx in range(SS):
                    x = (px + (sx + 0.5) / SS) / SIZE
                    y = (py + (sy + 0.5) / SS) / SIZE
                    if not in_tile(x, y):
                        continue
                    a_sum += 1
                    if in_shield(x, y, 0.0):
                        if not in_shield(x, y, SHIELD_BORDER):
                            c = shield_border
                        elif in_pad(x, y):
                            c = paw_col
                        else:
                            c = shield_fill
                    else:
                        c = tile_bg
                    r_sum += c[0]
                    g_sum += c[1]
                    b_sum += c[2]
            if a_sum == 0:
                row += b"\x00\x00\x00\x00"
            else:
                row += bytes([
                    round(r_sum / a_sum),
                    round(g_sum / a_sum),
                    round(b_sum / a_sum),
                    round(255 * a_sum / n),
                ])
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def main() -> int:
    out_dir = Path(__file__).resolve().parent
    for name, colors in THEMES.items():
        data = render(*colors)
        (out_dir / name).write_bytes(data)
        print(f"wrote {name}: {len(data)} B ({SIZE}x{SIZE})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
