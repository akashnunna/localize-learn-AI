"""Image validation, smart structure-preserving text masking, and color analysis."""

from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from config import Config


class ImageValidationError(ValueError):
    """Raised when an uploaded image fails format, size, or integrity validation."""


def allowed_file(filename: str) -> bool:
    """Return True if filename has an allowed image extension."""
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in Config.ALLOWED_EXTENSIONS


def validate_and_save_upload(
    file_bytes: bytes,
    original_filename: str,
    upload_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate uploaded image bytes, normalize EXIF orientation, and persist raw file.

    Returns metadata dict with saved_path, filename, width, height, format, size_bytes.
    """
    if not original_filename or not allowed_file(original_filename):
        raise ImageValidationError(
            "Unsupported file type. Please upload a PNG, JPG, or JPEG image."
        )

    if not file_bytes:
        raise ImageValidationError("Uploaded file is empty.")

    if len(file_bytes) > Config.MAX_CONTENT_LENGTH:
        raise ImageValidationError(
            f"File exceeds maximum allowed size of {Config.MAX_FILE_MB} MB."
        )

    # Verify image integrity with Pillow first
    try:
        from io import BytesIO

        with Image.open(BytesIO(file_bytes)) as img_check:
            img_check.verify()
        with Image.open(BytesIO(file_bytes)) as img:
            img_format = (img.format or "").upper()
            if img_format not in {"PNG", "JPEG", "JPG"}:
                raise ImageValidationError(
                    f"Unsupported image format '{img_format}'. Only PNG and JPEG are supported."
                )
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")
            width, height = img.size
            if width < Config.MIN_IMAGE_DIM or height < Config.MIN_IMAGE_DIM:
                raise ImageValidationError(
                    f"Image dimensions ({width}x{height}) are too small. Minimum is {Config.MIN_IMAGE_DIM}px."
                )
            if width > Config.MAX_IMAGE_DIM or height > Config.MAX_IMAGE_DIM:
                raise ImageValidationError(
                    f"Image dimensions ({width}x{height}) exceed maximum {Config.MAX_IMAGE_DIM}px."
                )

            target_dir = upload_dir or Config.UPLOAD_FOLDER
            target_dir.mkdir(parents=True, exist_ok=True)
            ext = "png" if img_format == "PNG" else "jpg"
            unique_name = f"upload_{uuid.uuid4().hex[:12]}.{ext}"
            saved_path = target_dir / unique_name

            if ext == "png":
                img.save(saved_path, format="PNG")
            else:
                img.convert("RGB").save(saved_path, format="JPEG", quality=95)
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageValidationError(
            f"Invalid or corrupted image file: {exc}"
        ) from exc

    # Verify OpenCV readability
    bgr = cv2.imread(str(saved_path), cv2.IMREAD_COLOR)
    if bgr is None or bgr.size == 0:
        saved_path.unlink(missing_ok=True)
        raise ImageValidationError("Failed to decode uploaded image with OpenCV.")

    return {
        "saved_path": saved_path,
        "filename": unique_name,
        "original_filename": Path(original_filename).name,
        "width": width,
        "height": height,
        "format": img_format,
        "size_bytes": len(file_bytes),
    }


def load_image_bgr(image_path: Path | str) -> np.ndarray:
    """Load an image from disk as a BGR uint8 NumPy array."""
    bgr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if bgr is None or bgr.size == 0:
        raise FileNotFoundError(f"Could not read image at {image_path}")
    return bgr


def estimate_region_colors(
    image_bgr: np.ndarray,
    bbox: list[int],
    polygon: list[list[int]] | None = None,
) -> dict[str, Any]:
    """Estimate background color, text foreground color, and contrast for a label box."""
    h, w = image_bgr.shape[:2]
    x1, y1, x2, y2 = [int(round(v)) for v in bbox]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, max(x1 + 1, x2)), min(h, max(y1 + 1, y2))

    # Tight border (2-4px) to sample immediate background without crossing pill/box borders
    pad = max(2, min(4, int(0.10 * max(1, y2 - y1))))
    bx1, by1 = max(0, x1 - pad), max(0, y1 - pad)
    bx2, by2 = min(w, x2 + pad), min(h, y2 + pad)

    border_pixels = []
    if by1 < y1:
        border_pixels.append(image_bgr[by1:y1, bx1:bx2].reshape(-1, 3))
    if y2 < by2:
        border_pixels.append(image_bgr[y2:by2, bx1:bx2].reshape(-1, 3))
    if bx1 < x1:
        border_pixels.append(image_bgr[y1:y2, bx1:x1].reshape(-1, 3))
    if x2 < bx2:
        border_pixels.append(image_bgr[y1:y2, x2:bx2].reshape(-1, 3))

    roi = image_bgr[y1:y2, x1:x2]
    if border_pixels:
        border_stack = np.vstack(border_pixels)
        bg_bgr = np.median(border_stack, axis=0)
        bg_std = float(np.mean(np.std(border_stack, axis=0)))
    else:
        bg_bgr = np.median(roi.reshape(-1, 3), axis=0)
        bg_std = float(np.mean(np.std(roi.reshape(-1, 3), axis=0)))

    # Foreground pixels are those furthest from bg_bgr inside the core ROI
    diff = np.linalg.norm(roi.astype(np.float32) - bg_bgr.astype(np.float32), axis=2)
    threshold = max(22.0, float(np.percentile(diff, 72)))
    fg_mask = diff >= threshold

    if np.any(fg_mask):
        fg_bgr = np.median(roi[fg_mask], axis=0)
    else:
        # Fallback: pick high-contrast dark or white depending on bg luminance
        bg_lum = 0.114 * bg_bgr[0] + 0.587 * bg_bgr[1] + 0.299 * bg_bgr[2]
        fg_bgr = np.array([245, 245, 245]) if bg_lum < 128 else np.array([24, 24, 32])

    bg_rgb = (int(bg_bgr[2]), int(bg_bgr[1]), int(bg_bgr[0]))
    text_rgb = (int(fg_bgr[2]), int(fg_bgr[1]), int(fg_bgr[0]))

    # Ensure sufficient contrast between text_rgb and bg_rgb
    bg_lum = 0.299 * bg_rgb[0] + 0.587 * bg_rgb[1] + 0.114 * bg_rgb[2]
    txt_lum = 0.299 * text_rgb[0] + 0.587 * text_rgb[1] + 0.114 * text_rgb[2]
    if abs(bg_lum - txt_lum) < 55:
        text_rgb = (248, 250, 252) if bg_lum < 135 else (20, 24, 35)

    return {
        "text_color": list(text_rgb),
        "bg_color": list(bg_rgb),
        "is_dark_bg": bg_lum < 135,
        "has_uniform_bg": bg_std < 18.0,
    }


def build_text_mask(
    image_bgr: np.ndarray,
    detections: list[dict[str, Any]],
) -> np.ndarray:
    """Create a binary mask (0 or 255) tightly targeting text strokes while preserving arrows/lines.

    Strategy:
    1. Use the OCR polygon/bbox to isolate each text region.
    2. Compute local background color from a narrow border ring around the region.
    3. Segment foreground text strokes inside the OCR polygon using color-distance + Otsu.
    4. Dilate only the segmented text strokes slightly (2-4px based on text height) to cover
       anti-aliased halos without erasing nearby arrows, diagram borders, or illustrations.
    """
    h, w = image_bgr.shape[:2]
    full_mask = np.zeros((h, w), dtype=np.uint8)

    for det in detections:
        bbox = det.get("bbox")
        if not bbox or len(bbox) != 4:
            continue
        x1, y1, x2, y2 = [int(round(v)) for v in bbox]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, max(x1 + 1, x2)), min(h, max(y1 + 1, y2))

        box_h = max(1, y2 - y1)
        box_w = max(1, x2 - x1)
        pad = max(2, min(6, int(round(box_h * 0.12))))
        rx1, ry1 = max(0, x1 - pad), max(0, y1 - pad)
        rx2, ry2 = min(w, x2 + pad), min(h, y2 + pad)

        roi = image_bgr[ry1:ry2, rx1:rx2]
        rh, rw = roi.shape[:2]

        # Build tight polygon mask in ROI coordinates
        poly_mask = np.zeros((rh, rw), dtype=np.uint8)
        poly = det.get("polygon")
        if poly and len(poly) >= 3:
            pts = np.array(
                [[int(round(p[0] - rx1)), int(round(p[1] - ry1))] for p in poly],
                dtype=np.int32,
            )
            cv2.fillPoly(poly_mask, [pts], 255)
        else:
            cv2.rectangle(
                poly_mask,
                (x1 - rx1, y1 - ry1),
                (x2 - rx1, y2 - ry1),
                255,
                -1,
            )

        # Estimate local background from outer ring outside the tight polygon
        outer_ring = cv2.dilate(poly_mask, np.ones((7, 7), np.uint8)) - poly_mask
        if np.any(outer_ring > 0):
            bg_bgr = np.median(roi[outer_ring > 0], axis=0)
        else:
            bg_bgr = np.median(roi.reshape(-1, 3), axis=0)

        # Color distance from local background
        dist = np.linalg.norm(roi.astype(np.float32) - bg_bgr.astype(np.float32), axis=2)
        dist_u8 = np.clip(dist, 0, 255).astype(np.uint8)

        # Adaptive threshold inside polygon (captures soft anti-aliased glyph edges)
        poly_vals = dist_u8[poly_mask > 0]
        if poly_vals.size > 0:
            otsu_thresh, _ = cv2.threshold(
                poly_vals.reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
            )
            thresh = max(14.0, min(68.0, float(otsu_thresh) * 0.62))
        else:
            thresh = 20.0

        fg_binary = ((dist >= thresh) & (poly_mask > 0)).astype(np.uint8) * 255

        # Fallback: if stroke extraction captured < 3% of the polygon (very faint text),
        # fall back to the polygon itself
        poly_area = max(1, int(np.count_nonzero(poly_mask)))
        fg_area = int(np.count_nonzero(fg_binary))
        if fg_area < max(8, int(0.03 * poly_area)):
            fg_binary = poly_mask.copy()

        # Dilate strokes slightly to cover subpixel anti-aliasing
        dilate_k = 3 if box_h < 22 else (5 if box_h < 34 else 7)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dilate_k, dilate_k))
        refined = cv2.dilate(fg_binary, kernel, iterations=1)

        # Clip to padded polygon so dilation never leaks onto neighboring arrows/borders
        clip_k = 5 if box_h < 34 else 7
        max_allowed = cv2.dilate(poly_mask, np.ones((clip_k, clip_k), np.uint8))
        refined = cv2.bitwise_and(refined, max_allowed)

        full_mask[ry1:ry2, rx1:rx2] = cv2.bitwise_or(
            full_mask[ry1:ry2, rx1:rx2], refined
        )

    return full_mask


def cleanup_old_files(directories: list[Path], max_age_hours: int = 24) -> int:
    """Delete temporary runtime files older than max_age_hours; preserves .gitkeep."""
    cutoff = time.time() - max(1, max_age_hours) * 3600
    removed = 0
    for directory in directories:
        if not directory.exists():
            continue
        for item in directory.iterdir():
            if item.name == ".gitkeep" or not item.is_file():
                continue
            try:
                if item.stat().st_mtime < cutoff:
                    item.unlink(missing_ok=True)
                    removed += 1
            except OSError:
                continue
    return removed
