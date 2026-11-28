"""Localize Learn AI — Flask REST API Backend for Textbook Diagram Localization."""

from __future__ import annotations

import json
import os
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import cv2
import torch
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from config import Config
from services.image_processing import (
    ImageValidationError,
    build_text_mask,
    cleanup_old_files,
    load_image_bgr,
    validate_and_save_upload,
)
from services.inpainting_service import InpaintingError, InpaintingService
from services.ocr_service import OCRError, OCRService
from services.text_render_service import TextRenderService
from services.translation_service import TranslationError, TranslationService


def create_app() -> Flask:
    """Application factory creating and configuring the Flask instance."""
    Config.ensure_directories()
    cleanup_old_files(
        [Config.UPLOAD_FOLDER, Config.OUTPUT_FOLDER],
        max_age_hours=Config.CLEANUP_MAX_AGE_HOURS,
    )

    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = Config.MAX_CONTENT_LENGTH

    CORS(
        app,
        resources={r"/api/*": {"origins": Config.CORS_ORIGINS}, r"/": {"origins": Config.CORS_ORIGINS}},
    )

    ocr_service = OCRService()
    translation_service = TranslationService()
    inpainting_service = InpaintingService()
    text_render_service = TextRenderService()

    # In-memory job registry protected by a lock for real-time stage tracking
    jobs_lock = threading.Lock()
    jobs: dict[str, dict[str, Any]] = {}

    def _update_job(job_id: str, **updates: Any) -> None:
        with jobs_lock:
            if job_id in jobs:
                jobs[job_id].update(updates)

    def _run_pipeline(
        job_id: str,
        upload_meta: dict[str, Any],
        source_lang: str,
        target_lang: str,
    ) -> dict[str, Any]:
        """Execute the full localization pipeline, updating real job stages at each step."""
        t0 = time.perf_counter()
        warnings: list[str] = []
        saved_path: Path = upload_meta["saved_path"]

        try:
            # Stage 2: Detecting text
            _update_job(
                job_id,
                status="processing",
                stage="detecting_text",
                stage_index=2,
                message="Detecting text regions and diagram annotations with OCR...",
            )
            image_bgr = load_image_bgr(saved_path)
            ocr_res = ocr_service.detect_text(image_bgr, source_lang=source_lang)
            if ocr_res.get("warning"):
                warnings.append(ocr_res["warning"])
            detections = ocr_res["detections"]

            # Stage 3: Extracting labels
            _update_job(
                job_id,
                stage="extracting_labels",
                stage_index=3,
                message=f"Extracted {len(detections)} text label(s) and bounding coordinates.",
            )

            if not detections:
                # No text found — return graceful copy with clear notice
                out_name = f"localized_{job_id}.png"
                out_path = Config.OUTPUT_FOLDER / out_name
                cv2.imwrite(str(out_path), image_bgr)
                inpaint_name = f"inpainted_{job_id}.png"
                cv2.imwrite(str(Config.OUTPUT_FOLDER / inpaint_name), image_bgr)

                payload = {
                    "success": True,
                    "job_id": job_id,
                    "source_lang": source_lang,
                    "target_lang": target_lang,
                    "original_filename": upload_meta["original_filename"],
                    "original_url": f"/api/uploads/{upload_meta['filename']}",
                    "output_filename": out_name,
                    "output_url": f"/api/outputs/{out_name}",
                    "inpainted_url": f"/api/outputs/{inpaint_name}",
                    "download_url": f"/api/download/{out_name}",
                    "detected_text": [],
                    "translated_text": [],
                    "regions": [],
                    "warnings": warnings
                    + ["No text labels were detected in this image. Returned original diagram unchanged."],
                    "processing_details": {
                        "image_width": upload_meta["width"],
                        "image_height": upload_meta["height"],
                        "labels_count": 0,
                        "ocr_engine": ocr_res["engine"],
                        "translation_provider": "none",
                        "inpainting_engine": "none",
                        "elapsed_seconds": round(time.perf_counter() - t0, 2),
                    },
                }
                _update_job(
                    job_id,
                    status="completed",
                    stage="completed",
                    stage_index=7,
                    message="Processing completed (no text labels detected).",
                    result=payload,
                )
                return payload

            # Stage 4: Translating content
            _update_job(
                job_id,
                stage="translating",
                stage_index=4,
                message=f"Translating {len(detections)} label(s) into {Config.LANGUAGES[target_lang]['name']}...",
            )
            source_texts = [d["text"] for d in detections]
            trans_res = translation_service.translate_labels(
                labels=source_texts,
                source_lang=source_lang,
                target_lang=target_lang,
            )
            if trans_res.get("warning"):
                warnings.append(trans_res["warning"])
            translated_texts = trans_res["translations"]

            regions: list[dict[str, Any]] = []
            for det, trans_txt in zip(detections, translated_texts):
                regions.append({**det, "translated_text": trans_txt})

            # Stage 5: Removing original text (masking + AI inpainting)
            _update_job(
                job_id,
                stage="removing_text",
                stage_index=5,
                message="Creating structure-preserving masks and running AI inpainting...",
            )
            text_mask = build_text_mask(image_bgr, regions)
            inpaint_res = inpainting_service.inpaint(image_bgr, text_mask)
            if inpaint_res.get("warning"):
                warnings.append(inpaint_res["warning"])
            inpainted_bgr = inpaint_res["image_bgr"]

            inpaint_name = f"inpainted_{job_id}.png"
            inpaint_path = Config.OUTPUT_FOLDER / inpaint_name
            cv2.imwrite(str(inpaint_path), inpainted_bgr)

            # Stage 6: Reconstructing diagram with translated text
            _update_job(
                job_id,
                stage="reconstructing",
                stage_index=6,
                message="Rendering localized typography and reconstructing diagram...",
            )
            localized_bgr = text_render_service.render_labels(
                inpainted_bgr=inpainted_bgr,
                regions=regions,
                target_lang=target_lang,
            )

            # Stage 7: Generating final image
            _update_job(
                job_id,
                stage="generating_final",
                stage_index=7,
                message="Finalizing output image...",
            )
            out_name = f"localized_{job_id}.png"
            out_path = Config.OUTPUT_FOLDER / out_name
            cv2.imwrite(str(out_path), localized_bgr)

            # Persist job metadata for non-destructive manual edits & regeneration
            meta_file = Config.OUTPUT_FOLDER / f"meta_{job_id}.json"
            job_meta = {
                "job_id": job_id,
                "source_lang": source_lang,
                "target_lang": target_lang,
                "original_filename": upload_meta["original_filename"],
                "upload_filename": upload_meta["filename"],
                "inpainted_filename": inpaint_name,
                "width": upload_meta["width"],
                "height": upload_meta["height"],
                "regions": regions,
                "ocr_engine": ocr_res["engine"],
                "translation_provider": trans_res["provider"],
                "inpainting_engine": inpaint_res["engine"],
            }
            meta_file.write_text(json.dumps(job_meta, ensure_ascii=False, indent=2), encoding="utf-8")

            elapsed = round(time.perf_counter() - t0, 2)
            payload = {
                "success": True,
                "job_id": job_id,
                "source_lang": source_lang,
                "target_lang": target_lang,
                "original_filename": upload_meta["original_filename"],
                "original_url": f"/api/uploads/{upload_meta['filename']}",
                "output_filename": out_name,
                "output_url": f"/api/outputs/{out_name}",
                "inpainted_url": f"/api/outputs/{inpaint_name}",
                "download_url": f"/api/download/{out_name}",
                "detected_text": source_texts,
                "translated_text": translated_texts,
                "regions": regions,
                "warnings": warnings,
                "processing_details": {
                    "image_width": upload_meta["width"],
                    "image_height": upload_meta["height"],
                    "labels_count": len(regions),
                    "ocr_engine": ocr_res["engine"],
                    "translation_provider": trans_res["provider"],
                    "inpainting_engine": inpaint_res["engine"],
                    "elapsed_seconds": elapsed,
                },
            }
            _update_job(
                job_id,
                status="completed",
                stage="completed",
                stage_index=7,
                message="Diagram localization complete.",
                result=payload,
            )
            return payload

        except (OCRError, TranslationError, InpaintingError) as exc:
            _update_job(
                job_id,
                status="failed",
                stage="error",
                error=str(exc),
                message=str(exc),
            )
            raise
        except Exception as exc:
            _update_job(
                job_id,
                status="failed",
                stage="error",
                error=f"Unexpected pipeline failure: {exc}",
                message=f"Unexpected pipeline failure: {exc}",
            )
            raise

    def _parse_localization_request() -> tuple[dict[str, Any], str, str]:
        """Validate uploaded image and language fields from multipart request."""
        file_obj = request.files.get("image") or request.files.get("file")
        if file_obj is None:
            raise ImageValidationError("No image file provided. Use form field 'image'.")

        source_lang = (request.form.get("source_lang") or "auto").strip().lower()
        target_lang = (request.form.get("target_lang") or "").strip().lower()

        if source_lang not in Config.LANGUAGES:
            raise TranslationError(f"Unsupported source language '{source_lang}'.")
        if not target_lang or target_lang not in Config.LANGUAGES or target_lang == "auto":
            raise TranslationError("Please select a valid target language.")
        if source_lang != "auto" and source_lang == target_lang:
            raise TranslationError("Source and target languages cannot be the same.")

        file_bytes = file_obj.read()
        upload_meta = validate_and_save_upload(
            file_bytes=file_bytes,
            original_filename=file_obj.filename or "",
        )
        return upload_meta, source_lang, target_lang

    # -----------------------------------------------------------------------
    # Error Handlers
    # -----------------------------------------------------------------------
    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_err):
        return (
            jsonify(
                {
                    "success": False,
                    "error": f"Uploaded image exceeds maximum size of {Config.MAX_FILE_MB} MB.",
                }
            ),
            413,
        )

    # -----------------------------------------------------------------------
    # Core API Routes
    # -----------------------------------------------------------------------
    @app.route("/", methods=["GET"])
    def index():
        """Backend root status endpoint."""
        return jsonify(
            {
                "service": "Localize Learn AI Backend",
                "status": "running",
                "version": "1.0.0",
                "endpoints": {
                    "health": "GET /api/health",
                    "languages": "GET /api/languages",
                    "localize": "POST /api/localize",
                    "localize_async": "POST /api/localize/start",
                    "job_status": "GET /api/localize/status/<job_id>",
                    "regenerate": "POST /api/regenerate",
                    "download": "GET /api/download/<filename>",
                },
            }
        )

    @app.route("/api/health", methods=["GET"])
    def health():
        """Return detailed backend health and runtime diagnostics."""
        return jsonify(
            {
                "status": "healthy",
                "python_version": sys.version.split()[0],
                "torch_version": torch.__version__,
                "cuda_available": bool(torch.cuda.is_available()),
                "ocr_engine": Config.OCR_ENGINE,
                "inpainting_engine": Config.INPAINT_ENGINE,
                "translation_provider": (
                    "gemini"
                    if (Config.TRANSLATION_PROVIDER in ("auto", "gemini") and Config.GEMINI_API_KEY)
                    else "google-translator"
                ),
                "max_file_mb": Config.MAX_FILE_MB,
                "supported_formats": sorted(Config.ALLOWED_EXTENSIONS),
            }
        )

    @app.route("/api/languages", methods=["GET"])
    def get_languages():
        """Return supported source and target language options."""
        return jsonify(
            {
                "source_languages": [
                    {"code": code, "name": Config.LANGUAGES[code]["name"]}
                    for code in Config.SOURCE_LANGUAGES
                ],
                "target_languages": [
                    {"code": code, "name": Config.LANGUAGES[code]["name"]}
                    for code in Config.TARGET_LANGUAGES
                ],
            }
        )

    @app.route("/api/localize", methods=["POST"])
    def localize_sync():
        """Synchronous localization endpoint executing the complete AI pipeline."""
        try:
            upload_meta, source_lang, target_lang = _parse_localization_request()
        except ImageValidationError as exc:
            return jsonify({"success": False, "error": str(exc)}), 400
        except TranslationError as exc:
            return jsonify({"success": False, "error": str(exc)}), 400

        job_id = uuid.uuid4().hex[:12]
        _update_job_init = {
            "job_id": job_id,
            "status": "processing",
            "stage": "uploading",
            "stage_index": 1,
            "message": "Image uploaded and validated.",
        }
        with jobs_lock:
            jobs[job_id] = _update_job_init

        try:
            payload = _run_pipeline(job_id, upload_meta, source_lang, target_lang)
            return jsonify(payload), 200
        except (OCRError, TranslationError, InpaintingError) as exc:
            return jsonify({"success": False, "job_id": job_id, "error": str(exc)}), 422
        except Exception as exc:
            return (
                jsonify({"success": False, "job_id": job_id, "error": f"Server error: {exc}"}),
                500,
            )

    @app.route("/api/localize/start", methods=["POST"])
    def localize_async():
        """Start localization in a background thread for real-time stage polling."""
        try:
            upload_meta, source_lang, target_lang = _parse_localization_request()
        except ImageValidationError as exc:
            return jsonify({"success": False, "error": str(exc)}), 400
        except TranslationError as exc:
            return jsonify({"success": False, "error": str(exc)}), 400

        job_id = uuid.uuid4().hex[:12]
        with jobs_lock:
            jobs[job_id] = {
                "job_id": job_id,
                "status": "processing",
                "stage": "uploading",
                "stage_index": 1,
                "message": "Image uploaded and validated.",
                "result": None,
                "error": None,
            }

        def worker():
            try:
                _run_pipeline(job_id, upload_meta, source_lang, target_lang)
            except Exception:
                # Error already recorded on job state inside _run_pipeline
                pass

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        return jsonify({"success": True, "job_id": job_id}), 202

    @app.route("/api/localize/status/<job_id>", methods=["GET"])
    def localize_status(job_id: str):
        """Return live stage progress and final payload for a localization job."""
        safe_id = secure_filename(job_id)
        with jobs_lock:
            job = jobs.get(safe_id)
            if job is None:
                return jsonify({"success": False, "error": "Localization job not found."}), 404
            snapshot = dict(job)
        return jsonify(snapshot), 200

    @app.route("/api/regenerate", methods=["POST"])
    def regenerate_labels():
        """Non-destructively re-render manually edited translations onto the inpainted diagram."""
        data = request.get_json(silent=True) or {}
        job_id = secure_filename(str(data.get("job_id") or ""))
        if not job_id:
            return jsonify({"success": False, "error": "Missing 'job_id'."}), 400

        meta_file = Config.OUTPUT_FOLDER / f"meta_{job_id}.json"
        if not meta_file.exists():
            return jsonify({"success": False, "error": "Job metadata not found for regeneration."}), 404

        job_meta = json.loads(meta_file.read_text(encoding="utf-8"))
        inpaint_path = Config.OUTPUT_FOLDER / job_meta["inpainted_filename"]
        if not inpaint_path.exists():
            return jsonify({"success": False, "error": "Inpainted background image missing."}), 404

        edits_list = data.get("regions")
        edits_map: dict[str, str] = {}
        if isinstance(edits_list, list):
            for item in edits_list:
                if isinstance(item, dict) and item.get("id"):
                    edits_map[str(item["id"])] = str(item.get("translated_text") or "")

        regions = job_meta["regions"]
        for reg in regions:
            if reg["id"] in edits_map:
                reg["translated_text"] = edits_map[reg["id"]].strip()

        target_lang = str(data.get("target_lang") or job_meta["target_lang"])
        inpainted_bgr = load_image_bgr(inpaint_path)
        updated_bgr = text_render_service.render_labels(
            inpainted_bgr=inpainted_bgr,
            regions=regions,
            target_lang=target_lang,
        )

        rev_name = f"localized_{job_id}_{uuid.uuid4().hex[:6]}.png"
        cv2.imwrite(str(Config.OUTPUT_FOLDER / rev_name), updated_bgr)
        job_meta["regions"] = regions
        meta_file.write_text(json.dumps(job_meta, ensure_ascii=False, indent=2), encoding="utf-8")

        return jsonify(
            {
                "success": True,
                "job_id": job_id,
                "output_filename": rev_name,
                "output_url": f"/api/outputs/{rev_name}",
                "download_url": f"/api/download/{rev_name}",
                "translated_text": [r["translated_text"] for r in regions],
                "regions": regions,
            }
        )

    @app.route("/api/uploads/<path:filename>", methods=["GET"])
    def serve_upload(filename: str):
        """Serve validated uploaded diagram safely."""
        safe_name = secure_filename(filename)
        file_path = Config.UPLOAD_FOLDER / safe_name
        if not safe_name or not file_path.is_file():
            return jsonify({"success": False, "error": "Uploaded image not found."}), 404
        return send_from_directory(Config.UPLOAD_FOLDER, safe_name)

    @app.route("/api/outputs/<path:filename>", methods=["GET"])
    def serve_output(filename: str):
        """Serve generated localized or inpainted image safely."""
        safe_name = secure_filename(filename)
        file_path = Config.OUTPUT_FOLDER / safe_name
        if not safe_name or not file_path.is_file():
            return jsonify({"success": False, "error": "Output image not found."}), 404
        return send_from_directory(Config.OUTPUT_FOLDER, safe_name)

    @app.route("/api/download/<path:filename>", methods=["GET"])
    def download_output(filename: str):
        """Download localized diagram image as an attachment."""
        safe_name = secure_filename(filename)
        file_path = Config.OUTPUT_FOLDER / safe_name
        if not safe_name or not file_path.is_file():
            return jsonify({"success": False, "error": "Requested download file not found."}), 404
        return send_from_directory(
            Config.OUTPUT_FOLDER,
            safe_name,
            as_attachment=True,
            download_name=safe_name,
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", Config.PORT)),
        debug=False,
    )
