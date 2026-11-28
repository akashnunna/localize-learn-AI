# Testing Documentation — Localize Learn AI

## Automated Test Suite (`tests/test_app.py`)

Run from the project root using the backend virtual environment:

```powershell
cd backend
.\.venv\Scripts\pytest.exe ..\tests\test_app.py -v
```

## Covered Scenarios

1. **Server Status & Health Checks**: `GET /`, `GET /api/health`, `GET /api/languages`.
2. **Input & File Validation**:
   - Rejects missing file (`400`).
   - Rejects invalid extension / non-image file (`400`).
   - Rejects spoofed `.png` containing corrupted bytes (`400`).
   - Rejects oversized payload exceeding `MAX_CONTENT_LENGTH` (`413`).
   - Rejects identical `source_lang` and `target_lang` (`400`).
3. **Smart Text-Region Masking (`build_text_mask`)**:
   - Verifies text glyphs inside OCR polygons are masked while adjacent diagram lines/arrows outside the text strokes remain unmasked.
4. **Translation Error Handling & Scientific Terminology**:
   - Verifies clean `TranslationError` when invalid languages are requested or provider fails.
   - Verifies real English-to-Hindi, English-to-Telugu, and English-to-Tamil translations on scientific labels.
5. **Inpainting Failure & Fallback Resilience**:
   - Verifies `InpaintingService` preserves unmasked pixels and handles dimension mismatch errors cleanly.
6. **Multilingual Complex-Script Rendering**:
   - Verifies Hindi, Telugu, Tamil, Kannada, Malayalam, and English rendering produces visible glyphs without errors.
7. **End-to-End Integration (`POST /api/localize`, `POST /api/regenerate`, `GET /api/download/<filename>`)**:
   - Uploads a real sample diagram (`water_cycle.png`), runs OCR -> translation -> masking -> inpainting -> text rendering -> manual edit regeneration -> file download verification.
