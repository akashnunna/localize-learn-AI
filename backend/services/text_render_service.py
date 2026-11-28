"""Multilingual translated text rendering service with full Indic & CJK script shaping.

Uses Windows GDI+ (Uniscribe/DirectWrite-backed) on Windows for flawless complex-script
rendering (Hindi, Telugu, Tamil, Kannada, Malayalam, Bengali, Gujarati, Japanese, Arabic,
and Latin) without tofu boxes or broken vowel signs, and falls back to Pillow on other OSes.
"""

from __future__ import annotations

import ctypes
import sys
import textwrap
from ctypes import wintypes
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from config import Config


# ---------------------------------------------------------------------------
# Windows GDI+ Complex-Script Text Rasterizer
# ---------------------------------------------------------------------------
if sys.platform == "win32":
    _gdiplus = ctypes.WinDLL("gdiplus")

    class _GdiplusStartupInput(ctypes.Structure):
        _fields_ = [
            ("GdiplusVersion", ctypes.c_uint32),
            ("DebugEventCallback", ctypes.c_void_p),
            ("SuppressBackgroundThreads", ctypes.c_int32),
            ("SuppressExternalCodecs", ctypes.c_int32),
        ]

    class _RectF(ctypes.Structure):
        _fields_ = [
            ("X", ctypes.c_float),
            ("Y", ctypes.c_float),
            ("Width", ctypes.c_float),
            ("Height", ctypes.c_float),
        ]

    class _BitmapData(ctypes.Structure):
        _fields_ = [
            ("Width", ctypes.c_uint32),
            ("Height", ctypes.c_uint32),
            ("Stride", ctypes.c_int32),
            ("PixelFormat", ctypes.c_int32),
            ("Scan0", ctypes.c_void_p),
            ("Reserved", ctypes.c_void_p),
        ]

    _PIXEL_FORMAT_32BPP_ARGB = 0x26200A
    _UNIT_PIXEL = 2
    _TEXT_RENDERING_ANTIALIAS_GRID_FIT = 4
    _SMOOTHING_MODE_HIGH_QUALITY = 2
    _STRING_ALIGN_NEAR = 0
    _STRING_ALIGN_CENTER = 1

    _gdiplus.GdiplusStartup.argtypes = [
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(_GdiplusStartupInput),
        ctypes.c_void_p,
    ]
    _gdiplus.GdiplusStartup.restype = ctypes.c_int32

    _gdiplus.GdipCreateBitmapFromScan0.argtypes = [
        ctypes.c_int32,
        ctypes.c_int32,
        ctypes.c_int32,
        ctypes.c_int32,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    _gdiplus.GdipGetImageGraphicsContext.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    _gdiplus.GdipSetTextRenderingHint.argtypes = [ctypes.c_void_p, ctypes.c_int32]
    _gdiplus.GdipSetSmoothingMode.argtypes = [ctypes.c_void_p, ctypes.c_int32]
    _gdiplus.GdipGraphicsClear.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    _gdiplus.GdipCreateFontFamilyFromName.argtypes = [
        ctypes.c_wchar_p,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    _gdiplus.GdipCreateFont.argtypes = [
        ctypes.c_void_p,
        ctypes.c_float,
        ctypes.c_int32,
        ctypes.c_int32,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    _gdiplus.GdipCreateStringFormat.argtypes = [
        ctypes.c_int32,
        ctypes.c_uint16,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    _gdiplus.GdipSetStringFormatAlign.argtypes = [ctypes.c_void_p, ctypes.c_int32]
    _gdiplus.GdipSetStringFormatLineAlign.argtypes = [ctypes.c_void_p, ctypes.c_int32]
    _gdiplus.GdipMeasureString.argtypes = [
        ctypes.c_void_p,
        ctypes.c_wchar_p,
        ctypes.c_int32,
        ctypes.c_void_p,
        ctypes.POINTER(_RectF),
        ctypes.c_void_p,
        ctypes.POINTER(_RectF),
        ctypes.POINTER(ctypes.c_int32),
        ctypes.POINTER(ctypes.c_int32),
    ]
    _gdiplus.GdipCreateSolidFill.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
    _gdiplus.GdipDrawString.argtypes = [
        ctypes.c_void_p,
        ctypes.c_wchar_p,
        ctypes.c_int32,
        ctypes.c_void_p,
        ctypes.POINTER(_RectF),
        ctypes.c_void_p,
        ctypes.c_void_p,
    ]
    _gdiplus.GdipBitmapLockBits.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_int32,
        ctypes.POINTER(_BitmapData),
    ]
    _gdiplus.GdipBitmapUnlockBits.argtypes = [ctypes.c_void_p, ctypes.POINTER(_BitmapData)]
    _gdiplus.GdipDeleteBrush.argtypes = [ctypes.c_void_p]
    _gdiplus.GdipDeleteStringFormat.argtypes = [ctypes.c_void_p]
    _gdiplus.GdipDeleteFont.argtypes = [ctypes.c_void_p]
    _gdiplus.GdipDeleteFontFamily.argtypes = [ctypes.c_void_p]
    _gdiplus.GdipDeleteGraphics.argtypes = [ctypes.c_void_p]
    _gdiplus.GdipDisposeImage.argtypes = [ctypes.c_void_p]

    _gdip_token = ctypes.c_void_p()
    _gdip_startup = _GdiplusStartupInput(1, None, 0, 0)
    _gdiplus.GdiplusStartup(ctypes.byref(_gdip_token), ctypes.byref(_gdip_startup), None)


def _argb(r: int, g: int, b: int, a: int = 255) -> int:
    return ((a & 0xFF) << 24) | ((r & 0xFF) << 16) | ((g & 0xFF) << 8) | (b & 0xFF)


def _select_windows_font_family(target_lang: str) -> list[str]:
    script = Config.LANGUAGES.get(target_lang, {}).get("script", "latin")
    if script in {
        "devanagari",
        "telugu",
        "tamil",
        "kannada",
        "malayalam",
        "bengali",
        "gujarati",
    }:
        return ["Nirmala UI", "Segoe UI", "Arial"]
    if script == "cjk":
        return ["Yu Gothic UI", "Meiryo", "MS Gothic", "Nirmala UI"]
    if script == "arabic":
        return ["Segoe UI", "Tahoma", "Arial"]
    return ["Segoe UI", "Arial", "Nirmala UI"]


def _gdip_create_font(family_candidates: list[str], size_px: float, bold: bool = True):
    font_family = ctypes.c_void_p()
    for name in family_candidates:
        status = _gdiplus.GdipCreateFontFamilyFromName(name, None, ctypes.byref(font_family))
        if status == 0 and font_family:
            break
    style = 1 if bold else 0
    font = ctypes.c_void_p()
    _gdiplus.GdipCreateFont(
        font_family, ctypes.c_float(size_px), style, _UNIT_PIXEL, ctypes.byref(font)
    )
    return font_family, font


def _gdip_measure_text(
    text: str,
    font_family_candidates: list[str],
    size_px: float,
    max_width: float = 4000.0,
    bold: bool = True,
) -> tuple[float, float]:
    bmp = ctypes.c_void_p()
    gfx = ctypes.c_void_p()
    _gdiplus.GdipCreateBitmapFromScan0(16, 16, 0, _PIXEL_FORMAT_32BPP_ARGB, None, ctypes.byref(bmp))
    _gdiplus.GdipGetImageGraphicsContext(bmp, ctypes.byref(gfx))
    _gdiplus.GdipSetTextRenderingHint(gfx, _TEXT_RENDERING_ANTIALIAS_GRID_FIT)

    ff, font = _gdip_create_font(font_family_candidates, size_px, bold=bold)
    fmt = ctypes.c_void_p()
    _gdiplus.GdipCreateStringFormat(0, 0, ctypes.byref(fmt))
    layout = _RectF(0.0, 0.0, float(max_width), 4000.0)
    bounds = _RectF()
    codepoints = ctypes.c_int32()
    lines = ctypes.c_int32()
    _gdiplus.GdipMeasureString(
        gfx,
        text,
        -1,
        font,
        ctypes.byref(layout),
        fmt,
        ctypes.byref(bounds),
        ctypes.byref(codepoints),
        ctypes.byref(lines),
    )

    _gdiplus.GdipDeleteStringFormat(fmt)
    _gdiplus.GdipDeleteFont(font)
    _gdiplus.GdipDeleteFontFamily(ff)
    _gdiplus.GdipDeleteGraphics(gfx)
    _gdiplus.GdipDisposeImage(bmp)
    return float(bounds.Width), float(bounds.Height)


def _gdip_render_rgba(
    text: str,
    width: int,
    height: int,
    font_family_candidates: list[str],
    size_px: float,
    text_rgb: tuple[int, int, int],
    halo_rgb: tuple[int, int, int] | None = None,
    bold: bool = True,
) -> Image.Image:
    width = max(4, int(width))
    height = max(4, int(height))

    bmp = ctypes.c_void_p()
    gfx = ctypes.c_void_p()
    _gdiplus.GdipCreateBitmapFromScan0(
        width, height, 0, _PIXEL_FORMAT_32BPP_ARGB, None, ctypes.byref(bmp)
    )
    _gdiplus.GdipGetImageGraphicsContext(bmp, ctypes.byref(gfx))
    _gdiplus.GdipSetTextRenderingHint(gfx, _TEXT_RENDERING_ANTIALIAS_GRID_FIT)
    _gdiplus.GdipSetSmoothingMode(gfx, _SMOOTHING_MODE_HIGH_QUALITY)
    _gdiplus.GdipGraphicsClear(gfx, 0x00000000)

    ff, font = _gdip_create_font(font_family_candidates, size_px, bold=bold)
    fmt = ctypes.c_void_p()
    _gdiplus.GdipCreateStringFormat(0, 0, ctypes.byref(fmt))
    _gdiplus.GdipSetStringFormatAlign(fmt, _STRING_ALIGN_CENTER)
    _gdiplus.GdipSetStringFormatLineAlign(fmt, _STRING_ALIGN_CENTER)

    # Optional subtle 1px halo for textured backgrounds
    if halo_rgb is not None:
        halo_brush = ctypes.c_void_p()
        _gdiplus.GdipCreateSolidFill(
            _argb(halo_rgb[0], halo_rgb[1], halo_rgb[2], 185), ctypes.byref(halo_brush)
        )
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            rect_h = _RectF(float(dx), float(dy), float(width), float(height))
            _gdiplus.GdipDrawString(
                gfx, text, -1, font, ctypes.byref(rect_h), fmt, halo_brush
            )
        _gdiplus.GdipDeleteBrush(halo_brush)

    brush = ctypes.c_void_p()
    _gdiplus.GdipCreateSolidFill(
        _argb(text_rgb[0], text_rgb[1], text_rgb[2], 255), ctypes.byref(brush)
    )
    rect = _RectF(0.0, 0.0, float(width), float(height))
    _gdiplus.GdipDrawString(gfx, text, -1, font, ctypes.byref(rect), fmt, brush)

    bdata = _BitmapData()
    _gdiplus.GdipBitmapLockBits(bmp, None, 1, _PIXEL_FORMAT_32BPP_ARGB, ctypes.byref(bdata))
    buf_size = abs(bdata.Stride) * bdata.Height
    raw = (ctypes.c_ubyte * buf_size).from_address(bdata.Scan0)
    arr = np.ctypeslib.as_array(raw).reshape((height, abs(bdata.Stride)))
    bgra = arr[:, : width * 4].reshape((height, width, 4)).copy()
    _gdiplus.GdipBitmapUnlockBits(bmp, ctypes.byref(bdata))

    _gdiplus.GdipDeleteBrush(brush)
    _gdiplus.GdipDeleteStringFormat(fmt)
    _gdiplus.GdipDeleteFont(font)
    _gdiplus.GdipDeleteFontFamily(ff)
    _gdiplus.GdipDeleteGraphics(gfx)
    _gdiplus.GdipDisposeImage(bmp)

    rgba = bgra[:, :, [2, 1, 0, 3]]
    return Image.fromarray(rgba, mode="RGBA")


# ---------------------------------------------------------------------------
# Cross-platform Pillow Fallback
# ---------------------------------------------------------------------------
def _find_pillow_font_path(target_lang: str) -> str | None:
    script = Config.LANGUAGES.get(target_lang, {}).get("script", "latin")
    win_fonts = Path("C:/Windows/Fonts")
    candidates: list[Path] = []
    if script in {
        "devanagari",
        "telugu",
        "tamil",
        "kannada",
        "malayalam",
        "bengali",
        "gujarati",
    }:
        candidates.extend(
            [
                win_fonts / "Nirmala.ttc",
                Path("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
            ]
        )
    elif script == "cjk":
        candidates.extend([win_fonts / "YuGothM.ttc", win_fonts / "msgothic.ttc"])
    else:
        candidates.extend(
            [
                win_fonts / "segoeuib.ttf",
                win_fonts / "arialbd.ttf",
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            ]
        )
    for path in candidates:
        if path.exists():
            return str(path)
    return None


class TextRenderService:
    """Renders translated labels intelligently into original diagram coordinates."""

    def render_labels(
        self,
        inpainted_bgr: np.ndarray,
        regions: list[dict[str, Any]],
        target_lang: str,
    ) -> np.ndarray:
        """Render all translated labels onto inpainted_bgr and return BGR result."""
        rgb = cv2.cvtColor(inpainted_bgr, cv2.COLOR_BGR2RGB)
        canvas = Image.fromarray(rgb).convert("RGBA")
        img_w, img_h = canvas.size

        for region in regions:
            translated = str(region.get("translated_text") or "").strip()
            bbox = region.get("bbox")
            if not translated or not bbox or len(bbox) != 4:
                continue

            x1, y1, x2, y2 = [int(round(v)) for v in bbox]
            box_w = max(12, x2 - x1)
            box_h = max(12, y2 - y1)
            cx = (x1 + x2) / 2.0
            cy = (y1 + y2) / 2.0

            text_rgb = tuple(region.get("text_color") or [24, 28, 38])
            bg_rgb = tuple(region.get("bg_color") or [255, 255, 255])
            has_uniform_bg = bool(region.get("has_uniform_bg", True))
            halo_rgb = None if has_uniform_bg else bg_rgb

            rendered_text, target_rect = self._fit_and_rasterize(
                text=translated,
                box_w=box_w,
                box_h=box_h,
                cx=cx,
                cy=cy,
                img_w=img_w,
                img_h=img_h,
                target_lang=target_lang,
                text_rgb=text_rgb,  # type: ignore[arg-type]
                halo_rgb=halo_rgb,  # type: ignore[arg-type]
            )
            rx, ry = target_rect[0], target_rect[1]
            canvas.alpha_composite(rendered_text, dest=(rx, ry))

        out_rgb = np.array(canvas.convert("RGB"))
        return cv2.cvtColor(out_rgb, cv2.COLOR_RGB2BGR)

    def _fit_and_rasterize(
        self,
        text: str,
        box_w: int,
        box_h: int,
        cx: float,
        cy: float,
        img_w: int,
        img_h: int,
        target_lang: str,
        text_rgb: tuple[int, int, int],
        halo_rgb: tuple[int, int, int] | None,
    ) -> tuple[Image.Image, tuple[int, int]]:
        """Choose font size, wrapping, and expanded placement without overflowing image bounds."""
        use_gdip = sys.platform == "win32"
        families = _select_windows_font_family(target_lang)
        pil_font_path = None if use_gdip else _find_pillow_font_path(target_lang)

        # Target font size proportional to original label height
        start_size = float(max(12, min(64, round(box_h * 0.72))))
        min_size = float(max(10, min(14, round(box_h * 0.48))))

        # Allow modest horizontal expansion (up to 1.4x) for longer translations
        max_avail_w = min(img_w - 8, max(box_w + 12, int(round(box_w * 1.42))))
        max_avail_h = min(img_h - 8, max(box_h + 10, int(round(box_h * 2.1))))

        chosen_text = text
        chosen_size = start_size
        measured_w = float(box_w)
        measured_h = float(box_h)

        # Try fitting on 1 line, then wrapped 2-3 lines while scaling down smoothly
        found_fit = False
        size = start_size
        while size >= min_size:
            mw, mh = self._measure(text, families, pil_font_path, size, max_avail_w * 2)
            if mw <= max_avail_w and mh <= max_avail_h:
                chosen_text = text
                chosen_size = size
                measured_w, measured_h = mw, mh
                found_fit = True
                break

            # Try wrapping into 2-3 lines if string has spaces
            if " " in text:
                approx_chars = max(6, int(max_avail_w / max(5.0, size * 0.56)))
                wrapped = textwrap.fill(text, width=approx_chars)
                wmw, wmh = self._measure(
                    wrapped, families, pil_font_path, size, max_avail_w
                )
                if wmw <= max_avail_w and wmh <= max_avail_h:
                    chosen_text = wrapped
                    chosen_size = size
                    measured_w, measured_h = wmw, wmh
                    found_fit = True
                    break
            size -= 1.5

        if not found_fit:
            chosen_size = min_size
            if " " in text:
                approx_chars = max(6, int(max_avail_w / max(5.0, chosen_size * 0.54)))
                chosen_text = textwrap.fill(text, width=approx_chars)
            else:
                chosen_text = text
            measured_w, measured_h = self._measure(
                chosen_text, families, pil_font_path, chosen_size, max_avail_w
            )

        render_w = min(img_w, max(box_w, int(np.ceil(measured_w)) + 10))
        render_h = min(img_h, max(box_h, int(np.ceil(measured_h)) + 8))

        dest_x = int(round(cx - render_w / 2.0))
        dest_y = int(round(cy - render_h / 2.0))
        dest_x = max(2, min(img_w - render_w - 2, dest_x))
        dest_y = max(2, min(img_h - render_h - 2, dest_y))

        if use_gdip:
            patch = _gdip_render_rgba(
                text=chosen_text,
                width=render_w,
                height=render_h,
                font_family_candidates=families,
                size_px=chosen_size,
                text_rgb=text_rgb,
                halo_rgb=halo_rgb,
                bold=True,
            )
        else:
            patch = self._pillow_render_rgba(
                text=chosen_text,
                width=render_w,
                height=render_h,
                font_path=pil_font_path,
                size_px=int(round(chosen_size)),
                text_rgb=text_rgb,
                halo_rgb=halo_rgb,
            )

        return patch, (dest_x, dest_y)

    @staticmethod
    def _measure(
        text: str,
        families: list[str],
        pil_font_path: str | None,
        size_px: float,
        max_w: float,
    ) -> tuple[float, float]:
        if sys.platform == "win32":
            return _gdip_measure_text(text, families, size_px, max_width=max_w, bold=True)
        font = (
            ImageFont.truetype(pil_font_path, int(round(size_px)))
            if pil_font_path
            else ImageFont.load_default()
        )
        dummy = Image.new("RGBA", (16, 16))
        draw = ImageDraw.Draw(dummy)
        box = draw.multiline_textbbox((0, 0), text, font=font, align="center")
        return float(box[2] - box[0]), float(box[3] - box[1])

    @staticmethod
    def _pillow_render_rgba(
        text: str,
        width: int,
        height: int,
        font_path: str | None,
        size_px: int,
        text_rgb: tuple[int, int, int],
        halo_rgb: tuple[int, int, int] | None,
    ) -> Image.Image:
        patch = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(patch)
        font = (
            ImageFont.truetype(font_path, size_px)
            if font_path
            else ImageFont.load_default()
        )
        cx, cy = width / 2.0, height / 2.0
        if halo_rgb is not None:
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                draw.multiline_text(
                    (cx + dx, cy + dy),
                    text,
                    font=font,
                    fill=(*halo_rgb, 185),
                    anchor="mm",
                    align="center",
                )
        draw.multiline_text(
            (cx, cy),
            text,
            font=font,
            fill=(*text_rgb, 255),
            anchor="mm",
            align="center",
        )
        return patch
