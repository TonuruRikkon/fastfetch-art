"""Image to Text Art converter using GdkPixbuf (zero external pip dependencies)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf


ASCII_SIMPLE = " .:-=+*#%@"
ASCII_DETAILED = (
    " .'`^\",:;Il!i><~+_-?][}{1)(|/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"
)
SHADE_BLOCKS = " ░▒▓█"


@dataclass
class ConvertSettings:
    mode: str = "halfblock"  # ascii, ascii_detailed, blocks, halfblock, braille
    color_mode: str = "ansi24"  # none, ansi24, ansi256, mono_color
    width: int = 44
    aspect_ratio: float = 0.50  # character height/width compensation
    brightness: float = 0.0  # -100 to 100
    contrast: float = 0.0  # -100 to 100
    invert: bool = False
    edge_boost: bool = False
    alpha_threshold: int = 40  # 0..255
    braille_threshold: int = 128  # 0..255
    respect_alpha: bool = True
    mono_rgb: Tuple[int, int, int] = (122, 162, 247)  # Tokyo Night blue
    charset: str = ""  # optional custom charset override


@dataclass
class PixelGrid:
    width: int
    height: int
    pixels: List[Tuple[int, int, int, int]]  # RGBA

    def get(self, x: int, y: int) -> Tuple[int, int, int, int]:
        return self.pixels[y * self.width + x]


@dataclass
class ArtResult:
    ansi_text: str
    plain_text: str
    rows: List[List[Tuple[str, Optional[Tuple[int, int, int]], Optional[Tuple[int, int, int]]]]]
    char_width: int
    char_height: int
    uses_ansi: bool


def load_image(path: str) -> GdkPixbuf.Pixbuf:
    """Load an image file into a GdkPixbuf with alpha channel ensured."""
    pixbuf = GdkPixbuf.Pixbuf.new_from_file(path)
    if pixbuf is None:
        raise ValueError(f"Không thể đọc ảnh: {path}")
    if not pixbuf.get_has_alpha():
        pixbuf = pixbuf.add_alpha(False, 0, 0, 0)
    return pixbuf


def _clamp(v: float, lo: float = 0.0, hi: float = 255.0) -> int:
    if v < lo:
        return int(lo)
    if v > hi:
        return int(hi)
    return int(round(v))


def _apply_bc(
    r: int, g: int, b: int, brightness: float, contrast: float, invert: bool
) -> Tuple[int, int, int]:
    # Contrast factor standard formula
    c = max(-99.0, min(99.0, contrast)) * 2.55
    factor = (259.0 * (c + 255.0)) / (255.0 * (259.0 - c))
    b_shift = brightness * 2.55

    nr = _clamp(factor * (r - 128.0) + 128.0 + b_shift)
    ng = _clamp(factor * (g - 128.0) + 128.0 + b_shift)
    nb = _clamp(factor * (b - 128.0) + 128.0 + b_shift)

    if invert:
        nr, ng, nb = 255 - nr, 255 - ng, 255 - nb
    return nr, ng, nb


def _luminance(r: int, g: int, b: int) -> float:
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _scale_pixbuf(pixbuf: GdkPixbuf.Pixbuf, target_w: int, target_h: int) -> PixelGrid:
    target_w = max(1, int(target_w))
    target_h = max(1, int(target_h))
    scaled = pixbuf.scale_simple(target_w, target_h, GdkPixbuf.InterpType.BILINEAR)
    if scaled is None:
        raise RuntimeError("Không thể thay đổi kích thước ảnh")
    if not scaled.get_has_alpha():
        scaled = scaled.add_alpha(False, 0, 0, 0)

    data = scaled.get_pixels()
    rowstride = scaled.get_rowstride()
    n_channels = scaled.get_n_channels()
    w = scaled.get_width()
    h = scaled.get_height()

    pixels: List[Tuple[int, int, int, int]] = []
    for y in range(h):
        row_start = y * rowstride
        for x in range(w):
            idx = row_start + x * n_channels
            r = data[idx]
            g = data[idx + 1]
            b = data[idx + 2]
            a = data[idx + 3] if n_channels >= 4 else 255
            pixels.append((r, g, b, a))
    return PixelGrid(w, h, pixels)


def _apply_edge_boost(grid: PixelGrid) -> PixelGrid:
    """Apply a simple Sobel edge filter blending magnitude into RGB."""
    w, h = grid.width, grid.height
    lums = [_luminance(p[0], p[1], p[2]) for p in grid.pixels]

    def lum_at(x: int, y: int) -> float:
        x = max(0, min(w - 1, x))
        y = max(0, min(h - 1, y))
        return lums[y * w + x]

    out: List[Tuple[int, int, int, int]] = []
    for y in range(h):
        for x in range(w):
            r, g, b, a = grid.get(x, y)
            gx = (
                -lum_at(x - 1, y - 1)
                + lum_at(x + 1, y - 1)
                - 2 * lum_at(x - 1, y)
                + 2 * lum_at(x + 1, y)
                - lum_at(x - 1, y + 1)
                + lum_at(x + 1, y + 1)
            )
            gy = (
                -lum_at(x - 1, y - 1)
                - 2 * lum_at(x, y - 1)
                - lum_at(x + 1, y - 1)
                + lum_at(x - 1, y + 1)
                + 2 * lum_at(x, y + 1)
                + lum_at(x + 1, y + 1)
            )
            mag = min(255.0, math.hypot(gx, gy))
            # Blend edge luminance while preserving tint
            scale = 0.25 + (mag / 255.0) * 1.15
            out.append((_clamp(r * scale), _clamp(g * scale), _clamp(b * scale), a))
    return PixelGrid(w, h, out)


def rgb_to_ansi256(r: int, g: int, b: int) -> int:
    if r == g == b:
        if r < 8:
            return 16
        if r > 248:
            return 231
        return round(((r - 8) / 247) * 24) + 232
    ri = round(r / 255 * 5)
    gi = round(g / 255 * 5)
    bi = round(b / 255 * 5)
    return 16 + 36 * ri + 6 * gi + bi


def _ansi_fg(rgb: Tuple[int, int, int], color_mode: str) -> str:
    r, g, b = rgb
    if color_mode == "ansi256":
        return f"\x1b[38;5;{rgb_to_ansi256(r, g, b)}m"
    return f"\x1b[38;2;{r};{g};{b}m"


def _ansi_bg(rgb: Tuple[int, int, int], color_mode: str) -> str:
    r, g, b = rgb
    if color_mode == "ansi256":
        return f"\x1b[48;5;{rgb_to_ansi256(r, g, b)}m"
    return f"\x1b[48;2;{r};{g};{b}m"


def _encode_ansi_rows(
    rows: List[List[Tuple[str, Optional[Tuple[int, int, int]], Optional[Tuple[int, int, int]]]]],
    color_mode: str,
) -> Tuple[str, str]:
    ansi_lines: List[str] = []
    plain_lines: List[str] = []
    effective_mode = "ansi24" if color_mode == "mono_color" else color_mode

    for row in rows:
        plain_chars: List[str] = []
        if color_mode == "none":
            ansi_lines.append("".join(ch for ch, _, _ in row))
            plain_lines.append("".join(ch for ch, _, _ in row))
            continue

        parts: List[str] = []
        last_fg: Optional[Tuple[int, int, int]] = None
        last_bg: Optional[Tuple[int, int, int]] = None
        is_reset = True

        for ch, fg, bg in row:
            plain_chars.append(ch)
            if fg is None and bg is None:
                if not is_reset:
                    parts.append("\x1b[0m")
                    last_fg = None
                    last_bg = None
                    is_reset = True
                parts.append(ch)
                continue

            codes = ""
            if fg != last_fg:
                if fg is None:
                    codes += "\x1b[39m"
                else:
                    codes += _ansi_fg(fg, effective_mode)
                last_fg = fg
            if bg != last_bg:
                if bg is None:
                    codes += "\x1b[49m"
                else:
                    codes += _ansi_bg(bg, effective_mode)
                last_bg = bg
            if codes:
                parts.append(codes)
                is_reset = False
            parts.append(ch)

        if not is_reset:
            parts.append("\x1b[0m")
        ansi_lines.append("".join(parts))
        plain_lines.append("".join(plain_chars))

    return "\n".join(ansi_lines), "\n".join(plain_lines)


def _preprocess_grid(grid: PixelGrid, settings: ConvertSettings) -> PixelGrid:
    pixels = []
    for r, g, b, a in grid.pixels:
        nr, ng, nb = _apply_bc(
            r, g, b, settings.brightness, settings.contrast, settings.invert
        )
        pixels.append((nr, ng, nb, a))
    out = PixelGrid(grid.width, grid.height, pixels)
    if settings.edge_boost:
        out = _apply_edge_boost(out)
    return out


def convert_pixbuf(pixbuf: GdkPixbuf.Pixbuf, settings: ConvertSettings) -> ArtResult:
    """Convert a GdkPixbuf into text art according to ConvertSettings."""
    src_w = max(1, pixbuf.get_width())
    src_h = max(1, pixbuf.get_height())
    char_w = max(8, min(160, int(settings.width)))

    mode = settings.mode
    color_mode = settings.color_mode
    rows: List[List[Tuple[str, Optional[Tuple[int, int, int]], Optional[Tuple[int, int, int]]]]] = []

    if mode == "halfblock":
        # Each character cell holds 1x2 pixels using ▀ (upper half block)
        px_h = max(2, int(round(char_w * (src_h / src_w) * settings.aspect_ratio * 2.0)))
        if px_h % 2 != 0:
            px_h += 1
        grid = _preprocess_grid(_scale_pixbuf(pixbuf, char_w, px_h), settings)
        for y in range(0, grid.height, 2):
            row = []
            for x in range(grid.width):
                tr, tg, tb, ta = grid.get(x, y)
                br, bg, bb, ba = grid.get(x, y + 1)
                top_vis = (not settings.respect_alpha) or (ta >= settings.alpha_threshold)
                bot_vis = (not settings.respect_alpha) or (ba >= settings.alpha_threshold)

                if not top_vis and not bot_vis:
                    row.append((" ", None, None))
                elif color_mode == "none":
                    tl = _luminance(tr, tg, tb) if top_vis else 0
                    bl = _luminance(br, bg, bb) if bot_vis else 0
                    if top_vis and not bot_vis:
                        row.append(("▀", None, None))
                    elif not top_vis and bot_vis:
                        row.append(("▄", None, None))
                    elif tl > 160 and bl > 160:
                        row.append(("█", None, None))
                    elif tl > 110 and bl <= 110:
                        row.append(("▀", None, None))
                    elif bl > 110 and tl <= 110:
                        row.append(("▄", None, None))
                    elif (tl + bl) / 2 > 80:
                        row.append(("▒", None, None))
                    else:
                        row.append((" ", None, None))
                else:
                    fg_top = settings.mono_rgb if color_mode == "mono_color" else (tr, tg, tb)
                    fg_bot = settings.mono_rgb if color_mode == "mono_color" else (br, bg, bb)
                    if top_vis and bot_vis:
                        row.append(("▀", fg_top, fg_bot))
                    elif top_vis:
                        row.append(("▀", fg_top, None))
                    else:
                        row.append(("▄", fg_bot, None))
            rows.append(row)

    elif mode == "braille":
        # Each braille char represents a 2x4 pixel block
        px_w = char_w * 2
        px_h = max(4, int(round(char_w * (src_h / src_w) * settings.aspect_ratio * 4.0)))
        px_h = max(4, (px_h + 3) // 4 * 4)
        grid = _preprocess_grid(_scale_pixbuf(pixbuf, px_w, px_h), settings)
        dot_map = [
            (0, 0, 0x01),
            (0, 1, 0x02),
            (0, 2, 0x04),
            (1, 0, 0x08),
            (1, 1, 0x10),
            (1, 2, 0x20),
            (0, 3, 0x40),
            (1, 3, 0x80),
        ]
        threshold = settings.braille_threshold
        for y in range(0, grid.height, 4):
            row = []
            for x in range(0, grid.width, 2):
                bits = 0
                sr = sg = sb = count = 0
                vis_count = 0
                for dx, dy, bit in dot_map:
                    r, g, b, a = grid.get(x + dx, y + dy)
                    if settings.respect_alpha and a < settings.alpha_threshold:
                        continue
                    vis_count += 1
                    sr += r
                    sg += g
                    sb += b
                    count += 1
                    if _luminance(r, g, b) >= threshold:
                        bits |= bit
                if vis_count == 0 or bits == 0:
                    row.append((" ", None, None))
                else:
                    ch = chr(0x2800 + bits)
                    if color_mode == "none":
                        row.append((ch, None, None))
                    elif color_mode == "mono_color":
                        row.append((ch, settings.mono_rgb, None))
                    else:
                        avg = (sr // count, sg // count, sb // count)
                        row.append((ch, avg, None))
            rows.append(row)

    else:
        # Character ramp modes: ascii, ascii_detailed, blocks
        if settings.charset.strip():
            ramp = settings.charset
        elif mode == "ascii_detailed":
            ramp = ASCII_DETAILED
        elif mode == "blocks":
            ramp = SHADE_BLOCKS
        else:
            ramp = ASCII_SIMPLE

        char_h = max(4, int(round(char_w * (src_h / src_w) * settings.aspect_ratio)))
        grid = _preprocess_grid(_scale_pixbuf(pixbuf, char_w, char_h), settings)
        ramp_max = len(ramp) - 1

        for y in range(grid.height):
            row = []
            for x in range(grid.width):
                r, g, b, a = grid.get(x, y)
                if settings.respect_alpha and a < settings.alpha_threshold:
                    row.append((" ", None, None))
                    continue
                lum = _luminance(r, g, b)
                idx = min(ramp_max, max(0, int(round((lum / 255.0) * ramp_max))))
                ch = ramp[idx]
                if ch == " " and color_mode == "none":
                    row.append((" ", None, None))
                elif color_mode == "none":
                    row.append((ch, None, None))
                elif color_mode == "mono_color":
                    row.append((ch, settings.mono_rgb, None))
                else:
                    row.append((ch, (r, g, b), None))
            rows.append(row)

    # Trim completely empty trailing lines only if huge, keep overall shape
    ansi_text, plain_text = _encode_ansi_rows(rows, color_mode)
    return ArtResult(
        ansi_text=ansi_text,
        plain_text=plain_text,
        rows=rows,
        char_width=char_w,
        char_height=len(rows),
        uses_ansi=(color_mode != "none"),
    )
