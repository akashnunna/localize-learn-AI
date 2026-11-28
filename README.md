# Localize Learn AI: Textbook Diagram Localizer

## 1. Project Title
**Localize Learn AI: Textbook Diagram Localizer**

## 2. Project Abstract
Localize Learn AI is an AI-powered EdTech image-editing web application that automatically localizes educational textbook diagrams into multiple regional and international languages while preserving their original visual structure. Combining EasyOCR text detection, domain-aware translation, structure-preserving stroke masking, Big-LaMa AI image inpainting, and native Unicode typography reconstruction, the platform eliminates tedious manual graphic redesign for educational publishers.

## 3. Problem Statement
EdTech publishers and curriculum authors regularly adapt STEM textbooks and digital courses for diverse linguistic markets. Manually erasing labels in Photoshop or Illustrator, re-typesetting regional scripts (such as Hindi, Telugu, Tamil, Kannada, and Malayalam), and repairing intersecting arrows or illustrations for every diagram is slow, expensive, and error-prone.

## 4. Objectives
- Automatically detect and extract diagram labels, scientific terms, and annotations with exact bounding coordinates.
- Translate extracted educational labels into 15+ target languages while preserving scientific accuracy.
- Generate tight text-stroke masks that protect surrounding diagram arrows, leader lines, shapes, and illustrations.
- Remove original text cleanly using **Big-LaMa** AI image inpainting.
- Reconstruct localized diagrams with properly shaped Unicode fonts, matching label colors, and adaptive layout wrapping.
- Provide interactive before-and-after comparison (Split Slider, Side-by-Side, and Inpainted Layer views), non-destructive manual translation editing, and one-click image download.

## 5. Proposed Solution
A decoupled React + Vite frontend communicates over REST APIs with a Python Flask backend orchestrating a 7-stage non-destructive localization pipeline:
1. Upload & integrity validation
2. EasyOCR text detection
3. Label, coordinate, and color extraction
4. Scientific translation (Google Gemini API when configured, or `deep-translator` GoogleTranslator)
5. Structure-preserving stroke masking & Big-LaMa AI inpainting
6. Native Unicode text placement & diagram reconstruction
7. Final output export + optional manual label correction & regeneration

## 6. Technology Stack
- **Frontend**: React 18, Vite, HTML5, CSS3, JavaScript, Axios, Lucide React
- **Backend**: Python (3.11–3.13), Flask, Flask-CORS, Pillow, OpenCV, NumPy
- **AI & Image Processing**:
  - **OCR**: EasyOCR (`easyocr`, PyTorch-backed)
  - **Translation**: `deep-translator` (`GoogleTranslator`) and optional Google Gemini REST API (`gemini-2.0-flash`)
  - **Inpainting**: Big-LaMa (`simple-lama-inpainting`, PyTorch TorchScript) with documented OpenCV Navier-Stokes/Telea fallback if model weights are unavailable offline
  - **Typography Rendering**: Windows GDI+ (Uniscribe/DirectWrite complex-script shaping via `Nirmala UI` / `Yu Gothic UI` / `Segoe UI`) on Windows, with Pillow fallback on Linux/macOS

## 7. System Architecture
See [documentation/architecture.md](documentation/architecture.md) for the full Mermaid architecture diagram and design principles.

## 8. Folder Structure
```text
Localize-Learn-AI/
├── frontend/
│   ├── public/samples/          # Sample textbook diagrams for quick studio testing
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   │   ├── Navbar.jsx
│   │   │   ├── Hero.jsx
│   │   │   ├── ImageUploader.jsx
│   │   │   ├── LanguageSelector.jsx
│   │   │   ├── ProcessingLoader.jsx
│   │   │   ├── ImageComparison.jsx
│   │   │   ├── DetectedText.jsx
│   │   │   ├── ResultSection.jsx
│   │   │   └── DownloadButton.jsx
│   │   ├── pages/Home.jsx
│   │   ├── services/api.js
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── index.css
│   ├── package.json
│   └── vite.config.js
├── backend/
│   ├── uploads/
│   ├── outputs/
│   ├── models/
│   ├── scripts/generate_samples.py
│   ├── services/
│   │   ├── ocr_service.py
│   │   ├── translation_service.py
│   │   ├── inpainting_service.py
│   │   ├── text_render_service.py
│   │   └── image_processing.py
│   ├── app.py
│   ├── config.py
│   ├── requirements.txt
│   └── .env.example
├── sample_images/
├── documentation/
│   ├── architecture.md
│   ├── workflow.md
│   ├── api_documentation.md
│   └── testing.md
├── tests/
│   └── test_app.py
├── .gitignore
└── README.md
```

## 9. Frontend Description
The React SPA features a modern EdTech SaaS interface with:
- Sticky `Navbar` with live backend health badge.
- `Hero` section with quick-start action and pipeline summary card.
- `ImageUploader` supporting drag-and-drop, browse, preview, replace/remove, format/size validation, and 4 sample diagrams.
- `LanguageSelector` with 15+ languages, language swap, and duplicate-language protection.
- `ProcessingLoader` polling `GET /api/localize/status/<job_id>` to display genuine backend stage completion without fake timers.
- `ResultSection` combining interactive `ImageComparison` (Split Slider, Side-by-Side, Inpainted Layer), editable `DetectedText` review table with non-destructive regeneration, and `DownloadButton`.

## 10. Backend Description
The Flask server (`backend/app.py`) provides multipart image validation, EXIF normalization, UUID-based file isolation, path-traversal-safe asset serving, real-time job state tracking, non-destructive regeneration (`/api/regenerate`), and automatic cleanup of expired runtime files.

## 11. AI Processing Workflow
Detailed step-by-step workflow and Mermaid flowchart are available in [documentation/workflow.md](documentation/workflow.md).

## 12. OCR Explanation
`OCRService` (`backend/services/ocr_service.py`) lazy-loads `easyocr.Reader` (automatically utilizing CUDA if available). Diagrams with a shortest dimension below 900px are temporarily upscaled up to 2x with bicubic interpolation so compact callout labels are detected accurately, and bounding boxes/polygons are scaled back to exact original pixel coordinates.

## 13. Translation Explanation
`TranslationService` (`backend/services/translation_service.py`) deduplicates labels, preserves pure numbers/formulas, and translates either via Google Gemini (when `GEMINI_API_KEY` is configured in `backend/.env`) with a scientific-terminology prompt, or via `deep-translator` (`GoogleTranslator`) with zero API keys required.

## 14. Image Inpainting Explanation
1. `build_text_mask` isolates foreground text glyph pixels inside each OCR polygon using local border-ring background estimation and Otsu color-distance thresholding, protecting nearby arrows and borders.
2. `InpaintingService` executes **Big-LaMa** (`simple-lama-inpainting`) via PyTorch TorchScript to reconstruct the background behind masked glyphs.
3. `_composite_preserve_unmasked` ensures every pixel outside the masked text glyphs remains identical to the original upload.
4. *Fallback transparency*: If Big-LaMa weights (`big-lama.pt`, ~196 MB) cannot be downloaded or loaded offline, the service falls back to OpenCV Navier-Stokes + Telea blending and explicitly reports `opencv-fallback` in the UI and API response.

## 15. API Documentation
See [documentation/api_documentation.md](documentation/api_documentation.md) for complete request/response schemas and status codes.

## 16. Installation Instructions (Windows & VS Code)

### Prerequisites
- Python 3.11+ (tested on Python 3.11 and 3.13.3 on Windows)
- Node.js 18+ and npm
- Internet connection on first run to download EasyOCR (~80 MB) and Big-LaMa (`big-lama.pt`, ~196 MB) model weights into `backend/models/`.

### Backend Setup (Terminal 1 in VS Code)
```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python app.py
```
*(Note: If you specifically use Python 3.11, you may replace `python -m venv .venv` with `py -3.11 -m venv .venv`.)*

### Frontend Setup (Terminal 2 in VS Code)
```powershell
cd frontend
npm install
npm run dev
```

## 17. Execution Instructions
- Start the Flask backend (`python app.py`) -> runs at `http://127.0.0.1:5000`
- Start the Vite React frontend (`npm run dev`) -> runs at `http://localhost:5173`
- Open `http://localhost:5173` in your browser, upload a diagram (or pick a sample), choose Source and Target languages, and click **Localize Diagram**.

## 18. Testing Instructions
Run the automated pytest suite from the `backend` folder:
```powershell
cd backend
.venv\Scripts\activate
pytest ..\tests\test_app.py -v
```
Run frontend production build verification:
```powershell
cd frontend
npm run build
```

## 19. Limitations
- **First-run model downloads**: EasyOCR recognition models and Big-LaMa (`big-lama.pt`, ~196 MB) download automatically on first inference and require internet access the first time.
- **Translation connectivity**: `GoogleTranslator` and the optional Gemini API require internet access; fully air-gapped environments require configuring a local translation service.
- **EasyOCR script coverage**: Malayalam (`ml`) and Gujarati (`gu`) are fully supported as *target* languages (translation + native Unicode rendering), whereas EasyOCR does not ship dedicated built-in `ml`/`gu` *source* recognition models and falls back to English/Latin OCR when selected as source.
- **Extreme text expansion**: Very long multi-word translations inside tightly packed diagrams may require slight manual shortening using the built-in publisher edit table.

## 20. Future Enhancements
- Integrate angled/vertical text rotation alignment matching arbitrary callout angles.
- Support offline neural translation models (e.g., IndicTrans2 / NLLB) for air-gapped publisher networks.
- Add batch ZIP upload/export for entire textbook chapters.
- Export editable layered SVG/PSD outputs alongside high-resolution PNG.

## 21. Conclusion
Localize Learn AI delivers a complete, practical, and non-destructive textbook diagram localization solution. By pairing accurate OCR grounding, structure-preserving stroke masking, Big-LaMa AI inpainting, native Indic/international Unicode rendering, and manual publisher editing, it dramatically reduces the effort required to bring visual STEM education to every language.
