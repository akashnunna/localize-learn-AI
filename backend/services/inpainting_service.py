
"""AI image inpainting service using Big-LaMa with CPU execution and OpenCV fallback."""

from __future__ import annotations

import os
import threading
from typing import Any

import cv2
import numpy as np
import torch
from PIL import Image

from config import Config


class InpaintingError(RuntimeError):
    """Raised when image inpainting fails."""


class InpaintingService:
    """Removes original diagram text while preserving surrounding structure."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._lama_model: Any = None
        self._lama_load_error: str | None = None

    def _get_lama(self):
        """Load Big-LaMa using CPU to avoid CUDA compatibility errors."""

        with self._lock:
            if self._lama_model is not None:
                return self._lama_model

            if self._lama_load_error is not None:
                return None

            try:
                Config.MODELS_FOLDER.mkdir(
                    parents=True,
                    exist_ok=True
                )

                os.environ.setdefault(
                    "TORCH_HOME",
                    str(Config.MODELS_FOLDER)
                )

                from simple_lama_inpainting import SimpleLama

                device = torch.device("cpu")

                self._lama_model = SimpleLama(device=device)

                print("[SUCCESS] Big-LaMa loaded successfully on CPU.")

                return self._lama_model

            except Exception as exc:
                self._lama_load_error = str(exc)

                print("[WARNING] LaMa model loading failed.")
                print(self._lama_load_error)

                return None

    def inpaint(
        self,
        image_bgr: np.ndarray,
        mask: np.ndarray,
    ) -> dict[str, Any]:
        """Remove masked text regions from the original diagram."""

        if image_bgr is None or image_bgr.size == 0:
            raise InpaintingError(
                "Cannot inpaint an empty image."
            )

        if mask is None or mask.shape[:2] != image_bgr.shape[:2]:
            raise InpaintingError(
                "Mask dimensions do not match image dimensions."
            )

        if not np.any(mask > 0):
            return {
                "image_bgr": image_bgr.copy(),
                "engine": "none",
                "warning": None,
            }

        engine_pref = getattr(
            Config,
            "INPAINT_ENGINE",
            "lama"
        )

        warning = None

        # Primary engine: Big-LaMa
        if str(engine_pref).lower() == "lama":

            lama = self._get_lama()

            if lama is not None:
                try:
                    print("[INFO] Running Big-LaMa CPU inpainting...")

                    inpainted_bgr = self._run_lama(
                        lama,
                        image_bgr,
                        mask
                    )

                    preserved = self._composite_preserve_unmasked(
                        image_bgr,
                        inpainted_bgr,
                        mask
                    )

                    print("[SUCCESS] Big-LaMa inpainting completed.")

                    return {
                        "image_bgr": preserved,
                        "engine": "big-lama (CPU)",
                        "warning": None,
                    }

                except Exception as exc:
                    warning = (
                        f"LaMa inference failed: {exc}. "
                        "Switching to OpenCV fallback."
                    )

                    print("[WARNING]", warning)

            else:
                warning = (
                    f"LaMa unavailable: {self._lama_load_error}. "
                    "Switching to OpenCV fallback."
                )

                print("[WARNING]", warning)

        # Fallback engine: OpenCV
        print("[INFO] Running OpenCV inpainting fallback...")

        fallback_bgr = self._run_opencv_fallback(
            image_bgr,
            mask
        )

        preserved = self._composite_preserve_unmasked(
            image_bgr,
            fallback_bgr,
            mask
        )

        print("[SUCCESS] OpenCV fallback completed.")

        return {
            "image_bgr": preserved,
            "engine": "opencv-fallback (NS+Telea)",
            "warning": warning,
        }

    @staticmethod
    def _run_lama(
        lama_model: Any,
        image_bgr: np.ndarray,
        mask: np.ndarray
    ) -> np.ndarray:
        """Run Big-LaMa using PIL images."""

        rgb = cv2.cvtColor(
            image_bgr,
            cv2.COLOR_BGR2RGB
        )

        pil_img = Image.fromarray(rgb)

        bin_mask = (
            (mask > 0).astype(np.uint8) * 255
        )

        pil_mask = Image.fromarray(
            bin_mask,
            mode="L"
        )

        result_pil = lama_model(
            pil_img,
            pil_mask
        )

        result_rgb = np.array(
            result_pil.convert("RGB")
        )

        if result_rgb.shape[:2] != image_bgr.shape[:2]:
            result_rgb = cv2.resize(
                result_rgb,
                (
                    image_bgr.shape[1],
                    image_bgr.shape[0]
                ),
                interpolation=cv2.INTER_LANCZOS4
            )

        return cv2.cvtColor(
            result_rgb,
            cv2.COLOR_RGB2BGR
        )

    @staticmethod
    def _run_opencv_fallback(
        image_bgr: np.ndarray,
        mask: np.ndarray
    ) -> np.ndarray:
        """Blend Navier-Stokes and Telea inpainting."""

        bin_mask = (
            (mask > 0).astype(np.uint8) * 255
        )

        ns = cv2.inpaint(
            image_bgr,
            bin_mask,
            inpaintRadius=4,
            flags=cv2.INPAINT_NS
        )

        telea = cv2.inpaint(
            image_bgr,
            bin_mask,
            inpaintRadius=3,
            flags=cv2.INPAINT_TELEA
        )

        return cv2.addWeighted(
            ns,
            0.55,
            telea,
            0.45,
            0
        )

    @staticmethod
    def _composite_preserve_unmasked(
        original_bgr: np.ndarray,
        inpainted_bgr: np.ndarray,
        mask: np.ndarray
    ) -> np.ndarray:
        """Preserve original pixels outside masked regions."""

        hard_mask = (
            mask > 0
        ).astype(np.float32)

        feathered = cv2.GaussianBlur(
            hard_mask,
            (3, 3),
            sigmaX=0.7
        )

        alpha = np.where(
            hard_mask > 0,
            1.0,
            feathered
        )[..., None]

        output = (
            alpha * inpainted_bgr.astype(np.float32)
            +
            (1.0 - alpha) * original_bgr.astype(np.float32)
        )

        return np.clip(
            np.round(output),
            0,
            255
        ).astype(np.uint8)
