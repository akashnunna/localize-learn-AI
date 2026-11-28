# System Architecture — Localize Learn AI

## 1. Architectural Overview

Localize Learn AI uses a **modular three-tier client-server architecture** separating presentation, REST orchestration, and AI vision/translation/inpainting services:

```mermaid
flowchart TB
    subgraph Client["Client Tier (React 18 + Vite)"]
        UI["Home Studio UI"]
        UP["ImageUploader (Drag & Drop / Validation)"]
        LS["LanguageSelector (15+ Languages)"]
        PL["ProcessingLoader (Live 7-Stage Polling)"]
        IC["ImageComparison (Split Slider / Side-by-Side / Inpainted)"]
        DT["DetectedText (Manual Edit & Regenerate)"]
    end

    subgraph Backend["Application Tier (Python Flask REST API)"]
        API["app.py (Routes, Validation, Job State)"]
        CFG["config.py (Env & Language Registry)"]
        IMG["image_processing.py (EXIF, Masking, Color Analysis)"]
    end

    subgraph AI["AI & Rendering Services Tier"]
        OCR["ocr_service.py (EasyOCR + Upscaling)"]
        TR["translation_service.py (Gemini API / GoogleTranslator)"]
        INP["inpainting_service.py (Big-LaMa PyTorch + OpenCV Fallback)"]
        REN["text_render_service.py (Windows GDI+ / Pillow Unicode)"]
    end

    UI --> UP & LS & PL & IC & DT
    Client -- "Axios Multipart / JSON REST" --> API
    API --> CFG & IMG
    API --> OCR & TR & INP & REN
```

## 2. Core Engineering Principles

1. **Non-Destructive Raw Image Storage**: Uploaded diagrams are verified with Pillow and OpenCV, EXIF-normalized, and stored untouched in `backend/uploads/` using UUID filenames. Manual translation edits regenerate from the preserved `inpainted_<job_id>.png` layer without re-running OCR/inpainting or modifying the original upload.
2. **Coordinate Preservation**: OCR upscales smaller diagrams (<900px min dimension) for sharper small-label detection and maps all polygon and bounding-box coordinates back into original image pixel space and `[ymin, xmin, ymax, xmax]` normalized coordinates.
3. **Structure-Preserving Text Masking**: Rather than erasing whole rectangular boxes (which damages nearby arrows, leader lines, and cell walls), `build_text_mask` isolates foreground text strokes inside each OCR polygon via color-distance + Otsu thresholding and dilates strictly within the local polygon margin.
4. **Pixel-Exact Preservation Outside Mask**: After AI inpainting, `InpaintingService._composite_preserve_unmasked` blends only the masked glyph regions with a 1px feathered alpha border so every arrow, shape, and background pixel outside the text mask remains bit-for-bit identical to the original diagram.
5. **Complex-Script Unicode Shaping**: On Windows, `TextRenderService` renders translated labels via Windows GDI+ (`gdiplus.dll` / Uniscribe-backed shaping with `Nirmala UI` for Indic scripts and `Yu Gothic UI` for Japanese), preventing broken vowel signs or empty tofu boxes.
