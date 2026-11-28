# End-to-End Localization Workflow

## Pipeline Stages

```mermaid
flowchart LR
    S1["1. Upload & Validate"] --> S2["2. OCR Text Detection"]
    S2 --> S3["3. Extract Labels & Colors"]
    S3 --> S4["4. Scientific Translation"]
    S4 --> S5["5. Smart Mask & LaMa Inpainting"]
    S5 --> S6["6. Unicode Typography Placement"]
    S6 --> S7["7. Final Image & Manual Review"]
```

### Stage Details

1. **Image Upload & Validation (`POST /api/localize` or `/api/localize/start`)**
   - Accepts `.png`, `.jpg`, `.jpeg` up to 15 MB.
   - Verifies magic headers via Pillow `verify()`, applies EXIF orientation correction, and enforces dimension limits (`32px` to `8000px`).
2. **OCR Text Detection (`services/ocr_service.py`)**
   - Uses EasyOCR (GPU-accelerated if CUDA is available, otherwise CPU).
   - Upscales compact diagrams up to 2x during OCR inference for small callout readability, then maps coordinates back to exact original pixel coordinates.
3. **Label & Color Extraction (`services/image_processing.py`)**
   - Records `bbox`, `normalized_bbox`, `polygon`, and confidence score.
   - Samples the surrounding border ring of each box to determine `bg_color`, `text_color`, and background uniformity.
4. **Domain-Aware Translation (`services/translation_service.py`)**
   - If `GEMINI_API_KEY` is configured in `backend/.env`, sends batched labels to Gemini with a STEM-terminology prompt.
   - Otherwise uses `deep-translator` (`GoogleTranslator`) with deduplication caching and numeric/formula preservation.
5. **Text-Region Masking & AI Inpainting (`services/inpainting_service.py`)**
   - Generates a tight glyph-stroke mask inside each OCR polygon.
   - Runs **Big-LaMa** (`simple-lama-inpainting` PyTorch TorchScript) to reconstruct the underlying texture/gradient behind removed text.
   - If LaMa weights are unavailable (e.g., offline first run), automatically falls back to OpenCV Navier-Stokes + Telea blending and explicitly reports `opencv-fallback` in response telemetry.
6. **Translated Text Placement (`services/text_render_service.py`)**
   - Fits translated text into original label bounds, allowing modest width expansion and smart multi-line word wrapping when regional translations are longer than English originals.
   - Preserves original label colors and adds a subtle 1px background-matched halo on textured backgrounds.
7. **Comparison, Manual Correction & Download**
   - Frontend displays Split-Slider, Side-by-Side, and Inpainted-Layer comparison views.
   - Users can edit any label in the translation table and invoke `POST /api/regenerate` to re-render onto the saved inpainted layer instantly.
