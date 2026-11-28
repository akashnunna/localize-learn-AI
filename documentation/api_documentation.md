# REST API Documentation — Localize Learn AI

Base URL (local development): `http://127.0.0.1:5000`

## Endpoints

### `GET /`
Returns backend service status and endpoint summary.

### `GET /api/health`
Returns runtime diagnostics:
```json
{
  "status": "healthy",
  "python_version": "3.13.3",
  "torch_version": "2.14.1+cu130",
  "cuda_available": true,
  "ocr_engine": "easyocr",
  "inpainting_engine": "lama",
  "translation_provider": "google-translator",
  "max_file_mb": 15,
  "supported_formats": ["jpeg", "jpg", "png"]
}
```

### `GET /api/languages`
Returns supported `source_languages` and `target_languages` arrays with `{ code, name }`.

### `POST /api/localize`
Synchronous multipart localization endpoint.
- **Form Fields**:
  - `image`: PNG/JPG/JPEG file (required)
  - `source_lang`: language code or `"auto"` (default `"auto"`)
  - `target_lang`: target language code (required, cannot match `source_lang`)
- **Responses**:
  - `200 OK`: JSON containing `job_id`, `original_url`, `output_url`, `inpainted_url`, `download_url`, `detected_text`, `translated_text`, `regions`, `warnings`, `processing_details`.
  - `400 Bad Request`: Missing/invalid file, unsupported format, or invalid language pair.
  - `413 Payload Too Large`: File exceeds `MAX_FILE_MB`.
  - `422 Unprocessable Entity`: OCR, translation, or inpainting stage error.

### `POST /api/localize/start` & `GET /api/localize/status/<job_id>`
Asynchronous job endpoints used by the React frontend to display real-time backend pipeline stages (`stage_index` 1–7, `message`, `status`, and final `result`).

### `POST /api/regenerate`
Non-destructively re-renders manually edited translations onto the preserved inpainted image.
- **JSON Body**: `{ "job_id": "...", "target_lang": "hi", "regions": [{ "id": "LBL-01", "translated_text": "..." }] }`
- **Response `200 OK`**: Updated `output_url`, `download_url`, `translated_text`, and `regions`.

### `GET /api/download/<filename>`
Serves the localized output PNG as a downloadable attachment (`Content-Disposition: attachment`).
