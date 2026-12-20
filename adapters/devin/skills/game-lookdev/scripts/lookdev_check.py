#!/usr/bin/env python3
# Adapted from z-stack (MIT), github.com/duolahypercho/z-stack at 61d2853,
# plugins/z-stack/skills/game-cinematic/scripts/cinematic_check.py. Licence notice: NOTICE.md in this skill's folder.
"""Regression signals for lighting and look-development work. Python 3.8+ standard library only.

  stats    <png>                         luminance percentiles, black crush, clipping, dark balance
  compare  --before A.png --after B.png  matched-capture deltas and regression warnings
  squint   <png> --out thumb.png         ~160 px greyscale thumbnail for the value-hierarchy squint test
  curve    [--toe-power ...]             checks a piecewise toe/linear/shoulder tone curve and AgX path to white

Numbers here rank and catch regressions; they never approve a look. Only someone opening the
matched frames (and the owner, for taste) does that.

Exit codes: 0 ok, 1 a check failed (identical before/after, --strict warning, curve invariant,
--expect-identical drift), 2 unusable input (missing file, unsupported PNG, size mismatch).
PNG input: 8-bit or 16-bit, greyscale/RGB/RGBA/palette, non-interlaced; alpha (and any tRNS
transparency) is composited over black, so a transparent pixel counts as black. Convert anything else first,
e.g. `ffmpeg -i in.exr -pix_fmt rgb24 out.png`.
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import zlib
from array import array
from pathlib import Path

LW = (0.2126, 0.7152, 0.0722)  # Rec.709 luminance weights

# AgX Rec.709 inset/outset matrices as rows (out = M * rgb), values as published with Blender/three.js AgX.
AGX_INSET = (
    (0.842479062253094, 0.0784335999999992, 0.0792237451477643),
    (0.0423282422610123, 0.878468636469772, 0.0791661274605434),
    (0.0423756549057051, 0.0784336, 0.879142973793104),
)
AGX_OUTSET = (
    (1.19687900512017, -0.0980208811401368, -0.0990297440797205),
    (-0.0528968517574562, 1.15190312990417, -0.0989611768448433),
    (-0.0529716355144438, -0.0980434501171241, 1.15107367264116),
)


class InputError(Exception):
    pass


# ---------------------------------------------------------------- PNG I/O (stdlib)

def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def read_png_rgb(path: Path, exact=None):
    """Return RGB8 for statistics; optionally keep unrounded RGB16 × alpha16 for exact comparison."""
    if not path.is_file():
        raise InputError(f"{path}: file not found")
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise InputError(f"{path}: not a PNG file")
    pos, idat, palette, trns = 8, bytearray(), None, b""
    w = h = depth = ctype = interlace = None
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if len(chunk) != length:
            raise InputError(f"{path}: truncated {kind!r} chunk")
        if kind == b"IHDR":
            if length != 13:
                raise InputError(f"{path}: malformed IHDR ({length} bytes, expected 13)")
            w, h, depth, ctype, _c, _f, interlace = struct.unpack(">IIBBBBB", chunk)
        elif kind == b"PLTE":
            palette = chunk
        elif kind == b"tRNS":
            trns = chunk
        elif kind == b"IDAT":
            idat.extend(chunk)
        elif kind == b"IEND":
            break
    if w is None:
        raise InputError(f"{path}: PNG without IHDR")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if channels is None or interlace != 0 or depth not in (8, 16) or (ctype == 3 and depth != 8):
        raise InputError(f"{path}: unsupported PNG (bit depth {depth}, colour type {ctype}, interlace {interlace}); "
                         "re-save as 8-bit non-interlaced RGB, e.g. ffmpeg -i in.png -pix_fmt rgb24 out.png")
    if w == 0 or h == 0:
        raise InputError(f"{path}: empty image")
    bpp = channels * depth // 8
    key = None
    if ctype in (0, 2) and len(trns) >= 2 * channels:
        key = struct.unpack(">" + "H" * channels, trns[:2 * channels])
    stride = w * bpp
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error as exc:
        raise InputError(f"{path}: corrupt image data ({exc})") from None
    if len(raw) < h * (stride + 1):
        raise InputError(f"{path}: truncated image data")
    out = bytearray(w * h * 3)
    prev = bytearray(stride)
    o = 0
    sample = struct.Struct(">" + ("H" if depth == 16 else "B") * channels)
    opaque = (1 << depth) - 1
    scale = 65535 // opaque
    shift = depth - 8
    for y in range(h):
        base = y * (stride + 1)
        f = raw[base]
        row = bytearray(raw[base + 1:base + 1 + stride])
        if f == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif f == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                ul = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(left, prev[i], ul)) & 0xFF
        elif f != 0:
            raise InputError(f"{path}: unknown PNG filter {f}")
        for x in range(w):
            px = x * bpp
            if ctype == 3:
                idx = row[px]
                if palette is None or idx * 3 + 2 >= len(palette):
                    raise InputError(f"{path}: palette index out of range")
                r, g, b = palette[idx * 3:idx * 3 + 3]
                alpha = trns[idx] if idx < len(trns) else opaque
            else:
                values = sample.unpack_from(row, px)
                r, g, b = values[:3] if channels >= 3 else (values[0],) * 3
                alpha = values[-1] if channels in (2, 4) else (0 if values == key else opaque)
            if exact is not None:
                factor = alpha * scale * scale
                exact.extend((r * factor, g * factor, b * factor))
            a = alpha >> shift
            out[o] = (r >> shift) * a // 255
            out[o + 1] = (g >> shift) * a // 255
            out[o + 2] = (b >> shift) * a // 255
            o += 3
        prev = row
    return w, h, out


def write_png_grey(path: Path, w: int, h: int, grey: bytes) -> None:
    rows = b"".join(b"\x00" + bytes(grey[y * w:(y + 1) * w]) for y in range(h))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


# ---------------------------------------------------------------- image statistics

def luma_plane(rgb: bytes, n: int) -> bytearray:
    out = bytearray(n)
    for i in range(n):
        b = i * 3
        y = int(round(LW[0] * rgb[b] + LW[1] * rgb[b + 1] + LW[2] * rgb[b + 2]))
        out[i] = 255 if y > 255 else y
    return out


def percentile(hist, total: int, q: float) -> int:
    target = q * (total - 1)
    acc = 0
    for v, c in enumerate(hist):
        acc += c
        if acc > target:
            return v
    return 255


def analyze(w: int, h: int, rgb: bytes) -> dict:
    n = w * h
    lum = luma_plane(rgb, n)
    hist = [0] * 256
    for v in lum:
        hist[v] += 1
    crush = sum(hist[:3])
    deep = sum(hist[:25])
    white = plateau = 0
    dr = dg = db = dn = 0
    for i in range(n):
        b = i * 3
        r, g, bl = rgb[b], rgb[b + 1], rgb[b + 2]
        mx, mn = max(r, g, bl), min(r, g, bl)
        if mn >= 253:
            white += 1
        elif mx >= 253 and mn < 180:
            plateau += 1  # one or two channels clipped while another is far below: hue-collapse risk
        if 10 <= lum[i] <= 55:
            dr += r
            dg += g
            db += bl
            dn += 1
    hf = {"shadow": [0.0, 0], "midtone": [0.0, 0], "highlight": [0.0, 0]}
    stride = 2 if n > 1_000_000 else 1
    for y in range(1, h - 1, stride):
        row = y * w
        for x in range(1, w - 1, stride):
            i = row + x
            c = lum[i]
            dev = abs(c - (lum[i - 1] + lum[i + 1] + lum[i - w] + lum[i + w]) * 0.25)
            zone = "shadow" if 12 <= c < 90 else "midtone" if 90 <= c < 170 else "highlight" if c >= 180 else None
            if zone:
                hf[zone][0] += dev
                hf[zone][1] += 1
    p = {f"p{int(q * 100):02d}": percentile(hist, n, q) for q in (0.01, 0.05, 0.50, 0.95, 0.99)}
    balance = None
    if dn:
        avg = (dr + dg + db) / (3.0 * dn)
        if avg > 0:
            balance = [round(dr / dn / avg, 3), round(dg / dn / avg, 3), round(db / dn / avg, 3)]
    return {
        "size": [w, h],
        "luma_percentiles_255": p,
        "contrast_p95_over_p05": round(p["p95"] / max(p["p05"], 1), 2),
        "black_crush_pct": round(100.0 * crush / n, 3),
        "deep_shadow_pct": round(100.0 * deep / n, 3),
        "white_clip_pct": round(100.0 * white / n, 3),
        "primary_hue_clip_pct": round(100.0 * plateau / n, 3),
        "dark_rgb_balance": balance,
        "hf_microcontrast_255": {k: round(s / c, 3) if c else 0.0 for k, (s, c) in hf.items()},
    }


def changed_pixels(a, b, threshold: int) -> int:
    n = len(a) // 3
    changed = 0
    for i in range(n):
        k = i * 3
        if abs(a[k] - b[k]) > threshold or abs(a[k + 1] - b[k + 1]) > threshold or abs(a[k + 2] - b[k + 2]) > threshold:
            changed += 1
    return changed


def regression_warnings(before: dict, after: dict) -> list:
    out = []
    ap, bp = after["luma_percentiles_255"], before["luma_percentiles_255"]
    if ap["p01"] > 14:
        out.append(f"elevated black floor in after (p01={ap['p01']}/255): look for an ambient, hemisphere or veiling-glare lift")
    if after["black_crush_pct"] > 18.0:
        out.append(f"near-black crush in after ({after['black_crush_pct']}% <= 2/255): removed fill without real bounce?")
    if after["primary_hue_clip_pct"] > before["primary_hue_clip_pct"] + 0.5:
        out.append(f"single-channel highlight clipping rose ({before['primary_hue_clip_pct']}% -> {after['primary_hue_clip_pct']}%): check path to white")
    if after["hf_microcontrast_255"]["highlight"] > before["hf_microcontrast_255"]["highlight"] + 1.5:
        out.append("high-frequency energy rose in highlights (>180/255): grain not rolling off in skies, or specular aliasing")
    if after["contrast_p95_over_p05"] < 0.8 * before["contrast_p95_over_p05"] and ap["p05"] > bp["p05"]:
        out.append(f"contrast fell ({before['contrast_p95_over_p05']} -> {after['contrast_p95_over_p05']}) with a raised p05: shadows lifted")
    return out


# ---------------------------------------------------------------- commands

def cmd_stats(args) -> int:
    w, h, rgb = read_png_rgb(Path(args.image))
    print(json.dumps(analyze(w, h, rgb), indent=2))
    return 0


def cmd_compare(args) -> int:
    if args.threshold is None:
        args.threshold = 0 if args.expect_identical else 2
    if not 0 <= args.threshold <= 255:
        raise InputError("--threshold must be between 0 and 255")
    if not 0 <= args.tolerance <= 100:
        raise InputError("--tolerance must be a finite percentage between 0 and 100")
    exact = args.expect_identical and args.threshold == 0
    eb, ea = (array("I"), array("I")) if exact else (None, None)
    wb, hb, rb = read_png_rgb(Path(args.before), eb)
    wa, ha, ra = read_png_rgb(Path(args.after), ea)
    if (wb, hb) != (wa, ha):
        raise InputError(f"size mismatch: before {wb}x{hb}, after {wa}x{ha}; capture both at the same resolution")
    before, after = analyze(wb, hb, rb), analyze(wa, ha, ra)
    changed = changed_pixels(eb, ea, 0) if exact else changed_pixels(rb, ra, args.threshold)
    diff = 100.0 * changed / (wb * hb)
    warnings = regression_warnings(before, after)
    failures = []
    if args.expect_identical:
        if changed and diff > args.tolerance:
            failures.append(f"{changed} pixels ({diff:.5f}%) changed, expected <= {args.tolerance}% (kill switch off should restore the baseline)")
    elif changed == 0:
        failures.append("0% of pixels changed: the edit or switch did nothing visible in this capture")
    if args.strict:
        failures.extend(warnings)
    result = {"note": "Regression signals only; open the matched frames to judge the look.",
              "before": str(args.before), "after": str(args.after), "changed_pixels": changed, "changed_pixels_pct": diff,
              "before_stats": before, "after_stats": after, "warnings": warnings, "failures": failures}
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    bp, ap = before["luma_percentiles_255"], after["luma_percentiles_255"]
    print(f"compare {wb}x{hb}: {diff:.3f}% of pixels changed ({changed} px, threshold {args.threshold}/255)")
    print(f"luma p01/p05/p50/p95     {bp['p01']}/{bp['p05']}/{bp['p50']}/{bp['p95']}  ->  {ap['p01']}/{ap['p05']}/{ap['p50']}/{ap['p95']}")
    for key, label in (("contrast_p95_over_p05", "contrast p95/p05"), ("black_crush_pct", "near-black crush %"),
                       ("deep_shadow_pct", "deep shadow <25 %"), ("white_clip_pct", "white clip %"),
                       ("primary_hue_clip_pct", "1-2 channel clip %")):
        print(f"{label:<24} {before[key]}  ->  {after[key]}")
    print(f"hf shadow/mid/high       {before['hf_microcontrast_255']}  ->  {after['hf_microcontrast_255']}")
    print(f"dark rgb balance         {before['dark_rgb_balance']}  ->  {after['dark_rgb_balance']}")
    for wmsg in warnings:
        print(f"WARN: {wmsg}")
    for fmsg in failures:
        print(f"FAIL: {fmsg}", file=sys.stderr)
    return 1 if failures else 0


def cmd_squint(args) -> int:
    w, h, rgb = read_png_rgb(Path(args.image))
    lum = luma_plane(rgb, w * h)
    tw = max(8, min(args.width, w))
    th = max(1, round(h * tw / w))
    out = bytearray(tw * th)
    for ty in range(th):
        y0, y1 = ty * h // th, max(ty * h // th + 1, (ty + 1) * h // th)
        for tx in range(tw):
            x0, x1 = tx * w // tw, max(tx * w // tw + 1, (tx + 1) * w // tw)
            s = 0
            for y in range(y0, y1):
                r = y * w
                s += sum(lum[r + x0:r + x1])
            out[ty * tw + tx] = s // ((y1 - y0) * (x1 - x0))
    write_png_grey(Path(args.out), tw, th, out)
    n = tw * th
    hist = [0] * 256
    for v in out:
        hist[v] += 1
    p50, top = percentile(hist, n, 0.50), max(out)
    info = {"thumbnail": str(args.out), "size": [tw, th], "p50": p50, "max": top}
    if top - p50 < 8:
        info.update({"anchor_share": 1.0, "anchor_over_median": 1.0, "anchor_centroid": None,
                     "verdict": "flat: no region stands out from the median"})
    else:
        thr = p50 + 0.5 * (top - p50)
        anchor = [(i % tw, i // tw, v) for i, v in enumerate(out) if v > thr]
        cx = sum(x for x, _, _ in anchor) / len(anchor) / tw
        cy = sum(y for _, y, _ in anchor) / len(anchor) / th
        spread = math.sqrt(sum((x / tw - cx) ** 2 + (y / th - cy) ** 2 for x, y, _ in anchor) / len(anchor))
        share = len(anchor) / n
        info.update({"anchor_share": round(share, 3),
                     "anchor_over_median": round(sum(v for _, _, v in anchor) / len(anchor) / max(p50, 1), 2),
                     "anchor_centroid": [round(cx, 3), round(cy, 3)], "anchor_spread": round(spread, 3),
                     "verdict": "competing: bright area is large or scattered" if share > 0.3 or spread > 0.35 else "one anchor reads first"})
    info["note"] = "Open the thumbnail: the intended focal point should read first. Numbers rank; your eye decides."
    print(json.dumps(info, indent=2))
    return 0


def solve_curve(grey, grey_display, contrast, toe_power, white_x):
    slope = grey_display * contrast / grey
    x0 = (grey - grey_display / slope) / (1.0 - 1.0 / toe_power)
    y0 = slope * x0 / toe_power

    def line(x):
        return y0 + slope * (x - x0)

    def residual(x1):
        return (1.0 - line(x1)) * math.exp(-slope * (white_x - x1) / (1.0 - line(x1)))

    lo, hi = grey, min(x0 + (1.0 - y0) / slope, white_x) - 1e-9
    if hi <= lo:
        return {"x0": x0, "y0": y0, "slope": slope, "toe_power": toe_power, "x1": float("nan"), "y1": float("nan"), "rate": float("nan")}
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if residual(mid) > 1.0 / 1024.0:
            lo = mid
        else:
            hi = mid
    x1 = 0.5 * (lo + hi)
    y1 = line(x1)
    return {"x0": x0, "y0": y0, "slope": slope, "toe_power": toe_power, "x1": x1, "y1": y1, "rate": slope / (1.0 - y1)}


def eval_curve(c, x):
    if x <= 0.0:
        return 0.0
    if x < c["x0"]:
        return c["y0"] * (x / c["x0"]) ** c["toe_power"]
    if x < c["x1"]:
        return c["y0"] + c["slope"] * (x - c["x0"])
    return 1.0 - (1.0 - c["y1"]) * math.exp(-c["rate"] * (x - c["x1"]))


def lin_to_srgb(v):
    v = min(max(v, 0.0), 1.0)
    return 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def mat3(m, v):
    return tuple(m[r][0] * v[0] + m[r][1] * v[1] + m[r][2] * v[2] for r in range(3))


def agx(rgb):
    v = mat3(AGX_INSET, tuple(max(c, 0.0) for c in rgb))
    lo, hi = -12.47393, 4.026069
    out = []
    for ch in v:
        t = (min(max(math.log2(max(ch, 1e-10)), lo), hi) - lo) / (hi - lo)
        t2, t4 = t * t, t ** 4
        s = 15.5 * t4 * t2 - 40.14 * t4 * t + 31.96 * t4 - 6.868 * t2 * t + 0.4298 * t2 + 0.1191 * t - 0.00232
        out.append(min(max(s, 0.0), 1.0) ** 2.2)
    return tuple(min(max(c, 0.0), 1.0) for c in mat3(AGX_OUTSET, out))


def cmd_curve(args) -> int:
    grey = 0.18
    if not (args.contrast > 0 and 0 < args.grey_display < 1 and
            0 < args.grey_display * args.contrast / grey < math.inf):
        print("FAIL: --contrast must be positive and --grey-display between 0 and 1 for a finite positive slope", file=sys.stderr)
        return 1
    if not (args.toe_power > 1.0):
        print(f"FAIL: toe power {args.toe_power} must be > 1 (a power toe at or below 1 lifts or flattens blacks)", file=sys.stderr)
        return 1
    c = solve_curve(grey, args.grey_display, args.contrast, args.toe_power, args.white_x)
    fails = []
    if not (0.0 < c["x0"] < grey):
        fails.append(f"toe end x0={c['x0']:.5f} must sit between 0 and middle grey {grey}")
    if not (c["x1"] == c["x1"] and grey < c["x1"] < args.white_x):
        fails.append(f"shoulder start x1={c['x1']} must sit between middle grey and white_x={args.white_x}")
    if not fails:
        eps = 1e-6

        def d(a: float, b: float) -> float:
            return (eval_curve(c, b) - eval_curve(c, a)) / (b - a)

        if abs(d(c["x0"] - eps, c["x0"]) - d(c["x0"], c["x0"] + eps)) > 1e-3:
            fails.append("toe/linear join is not C1 continuous")
        if abs(d(c["x1"] - eps, c["x1"]) - d(c["x1"], c["x1"] + eps)) > 1e-3:
            fails.append("linear/shoulder join is not C1 continuous")
        if abs(eval_curve(c, grey) - args.grey_display) > 1e-6:
            fails.append("middle grey does not land on --grey-display")
        if eval_curve(c, 0.0) != 0.0:
            fails.append("f(0) != 0: black floor is lifted")
        prev = -1.0
        for i in range(-1200, 801):
            x = grey * 2.0 ** (i / 100.0)
            y = eval_curve(c, x)
            if y > 1.0 or y < prev or (x <= args.white_x and y == prev):
                fails.append(f"not monotonic below white (or above 1.0) near {i / 100:+.2f} EV")
                break
            prev = y
        if eval_curve(c, args.white_x) < 0.995:
            fails.append(f"white_x={args.white_x} maps to {eval_curve(c, args.white_x):.4f} < 0.995: no real white point")
    print(f"curve: toe_power={args.toe_power} contrast={args.contrast} grey_display={args.grey_display} white_x={args.white_x}")
    if not fails:
        print("EV vs grey | scene linear | display | sRGB 8-bit | AgX display (grey ramp)")
        for ev in range(-6, 6):
            x = grey * 2.0 ** ev
            y = eval_curve(c, x)
            print(f"{ev:+10d} | {x:12.5f} | {y:7.4f} | {int(round(lin_to_srgb(y) * 255)):10d} | {agx((x, x, x))[0]:.4f}")
        print("AgX path to white for saturated emitters (display RGB 8-bit):")
        for label, s in (("sodium (12, 3, 0.2)", (12.0, 3.0, 0.2)), ("red neon (15, 0.4, 0.2)", (15.0, 0.4, 0.2)),
                         ("cyan sign (0.2, 8, 12)", (0.2, 8.0, 12.0))):
            o = agx(s)
            print(f"  {label:<24} -> {tuple(int(round(lin_to_srgb(v) * 255)) for v in o)}")
    for f in fails:
        print(f"FAIL: {f}", file=sys.stderr)
    if not fails:
        print("curve invariants: OK (f(0)=0, C1 joins, monotonic, grey anchored, reaches white)")
    return 1 if fails else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Look-development regression signals (stdlib only).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stats", help="Luminance and clipping statistics for one PNG")
    s.add_argument("image")
    c = sub.add_parser("compare", help="Compare matched before/after PNG captures")
    c.add_argument("--before", required=True)
    c.add_argument("--after", required=True)
    c.add_argument("--threshold", type=int, default=None, help="Per-channel change threshold 0..255 (default 2; 0 with --expect-identical, so the kill-switch check is exact)")
    c.add_argument("--json-out", help="Write the full diagnostics as JSON")
    c.add_argument("--strict", action="store_true", help="Exit 1 on any regression warning")
    c.add_argument("--expect-identical", action="store_true", help="Kill-switch check: exit 1 if more than --tolerance %% changed")
    c.add_argument("--tolerance", type=float, default=0.0, help="Allowed changed-pixel %% with --expect-identical (0..100)")
    q = sub.add_parser("squint", help="Greyscale thumbnail and value-hierarchy numbers")
    q.add_argument("image")
    q.add_argument("--out", required=True, help="Thumbnail PNG path")
    q.add_argument("--width", type=int, default=160)
    k = sub.add_parser("curve", help="Check a toe/linear/shoulder tone curve and the AgX path to white")
    k.add_argument("--toe-power", type=float, default=1.6)
    k.add_argument("--grey-display", type=float, default=0.20, help="Display-linear value for scene grey 0.18")
    k.add_argument("--contrast", type=float, default=1.35, help="Mid-tone slope multiplier")
    k.add_argument("--white-x", type=float, default=2.16, help="Scene-linear value that must reach display white")
    args = ap.parse_args(argv)
    try:
        return {"stats": cmd_stats, "compare": cmd_compare, "squint": cmd_squint, "curve": cmd_curve}[args.cmd](args)
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
