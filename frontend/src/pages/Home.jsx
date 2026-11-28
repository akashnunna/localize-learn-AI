import React, { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  BookOpen,
  Cpu,
  Layers,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-react';
import Navbar from '../components/Navbar';
import Hero from '../components/Hero';
import ImageUploader from '../components/ImageUploader';
import LanguageSelector from '../components/LanguageSelector';
import ProcessingLoader from '../components/ProcessingLoader';
import ResultSection from '../components/ResultSection';
import {
  checkBackendHealth,
  extractApiError,
  fetchLanguages,
  getLocalizationStatus,
  regenerateLocalizedDiagram,
  startLocalizationJob,
} from '../services/api';

const DEFAULT_SOURCE_LANGUAGES = [
  { code: 'auto', name: 'Auto Detect' },
  { code: 'en', name: 'English' },
  { code: 'hi', name: 'Hindi' },
  { code: 'te', name: 'Telugu' },
  { code: 'ta', name: 'Tamil' },
  { code: 'kn', name: 'Kannada' },
  { code: 'ml', name: 'Malayalam' },
  { code: 'mr', name: 'Marathi' },
  { code: 'bn', name: 'Bengali' },
  { code: 'gu', name: 'Gujarati' },
  { code: 'es', name: 'Spanish' },
  { code: 'fr', name: 'French' },
  { code: 'de', name: 'German' },
  { code: 'ja', name: 'Japanese' },
  { code: 'pt', name: 'Portuguese' },
  { code: 'ar', name: 'Arabic' },
];

const DEFAULT_TARGET_LANGUAGES = DEFAULT_SOURCE_LANGUAGES.filter(
  (l) => l.code !== 'auto'
);

export default function Home() {
  const studioRef = useRef(null);
  const pollTimerRef = useRef(null);

  const [backendStatus, setBackendStatus] = useState('checking');
  const [sourceLanguages, setSourceLanguages] = useState(DEFAULT_SOURCE_LANGUAGES);
  const [targetLanguages, setTargetLanguages] = useState(DEFAULT_TARGET_LANGUAGES);

  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [imageMeta, setImageMeta] = useState(null);

  const [sourceLang, setSourceLang] = useState('en');
  const [targetLang, setTargetLang] = useState('hi');

  const [isProcessing, setIsProcessing] = useState(false);
  const [uploadPercent, setUploadPercent] = useState(0);
  const [stageIndex, setStageIndex] = useState(0);
  const [statusMessage, setStatusMessage] = useState('');
  const [apiError, setApiError] = useState('');

  const [result, setResult] = useState(null);
  const [isRegenerating, setIsRegenerating] = useState(false);

  useEffect(() => {
    let active = true;
    const init = async () => {
      try {
        await checkBackendHealth();
        if (active) setBackendStatus('online');
        const langs = await fetchLanguages();
        if (active && langs?.source_languages?.length) {
          setSourceLanguages(langs.source_languages);
          setTargetLanguages(langs.target_languages);
        }
      } catch {
        if (active) setBackendStatus('offline');
      }
    };
    init();
    return () => {
      active = false;
      if (pollTimerRef.current) clearInterval(pollTimerRef.current);
    };
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const handleFileSelect = (file) => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    const objUrl = URL.createObjectURL(file);
    setSelectedFile(file);
    setPreviewUrl(objUrl);
    setImageMeta(null);
    setResult(null);
    setApiError('');
    setStageIndex(0);
    setStatusMessage('');

    const img = new Image();
    img.onload = () => {
      setImageMeta({ width: img.naturalWidth, height: img.naturalHeight });
    };
    img.src = objUrl;
  };

  const handleClearFile = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(null);
    setPreviewUrl('');
    setImageMeta(null);
    setResult(null);
    setApiError('');
    setStageIndex(0);
    setStatusMessage('');
  };

  const handleSwapLanguages = () => {
    if (sourceLang === 'auto') return;
    setSourceLang(targetLang);
    setTargetLang(sourceLang);
  };

  const handleLocalize = async () => {
    if (!selectedFile) return;
    if (sourceLang !== 'auto' && sourceLang === targetLang) {
      setApiError('Source and target languages cannot be the same.');
      return;
    }

    setApiError('');
    setResult(null);
    setIsProcessing(true);
    setUploadPercent(0);
    setStageIndex(1);
    setStatusMessage('Uploading image...');

    try {
      const startRes = await startLocalizationJob(
        selectedFile,
        sourceLang,
        targetLang,
        (pct) => setUploadPercent(pct)
      );
      setBackendStatus('online');
      const jobId = startRes.job_id;

      // Poll real backend stage progress until completed or failed
      await new Promise((resolve, reject) => {
        pollTimerRef.current = setInterval(async () => {
          try {
            const snapshot = await getLocalizationStatus(jobId);
            if (snapshot.stage_index) setStageIndex(snapshot.stage_index);
            if (snapshot.message) setStatusMessage(snapshot.message);

            if (snapshot.status === 'completed' && snapshot.result) {
              clearInterval(pollTimerRef.current);
              pollTimerRef.current = null;
              setResult(snapshot.result);
              setStageIndex(7);
              setStatusMessage('Localization complete!');
              resolve();
            } else if (snapshot.status === 'failed') {
              clearInterval(pollTimerRef.current);
              pollTimerRef.current = null;
              reject(new Error(snapshot.error || 'Localization pipeline failed.'));
            }
          } catch (pollErr) {
            clearInterval(pollTimerRef.current);
            pollTimerRef.current = null;
            reject(pollErr);
          }
        }, 350);
      });
    } catch (err) {
      if (err?.code === 'ERR_NETWORK' || err?.message === 'Network Error') {
        setBackendStatus('offline');
      }
      setApiError(extractApiError(err));
    } finally {
      setIsProcessing(false);
    }
  };

  const handleRegenerate = async (editedRegions) => {
    if (!result?.job_id) return;
    setIsRegenerating(true);
    setApiError('');
    try {
      const updated = await regenerateLocalizedDiagram(
        result.job_id,
        result.target_lang,
        editedRegions
      );
      setResult((prev) => ({
        ...prev,
        output_filename: updated.output_filename,
        output_url: updated.output_url,
        download_url: updated.download_url,
        translated_text: updated.translated_text,
        regions: updated.regions,
      }));
    } catch (err) {
      setApiError(extractApiError(err));
    } finally {
      setIsRegenerating(false);
    }
  };

  const targetLanguageName =
    targetLanguages.find((l) => l.code === (result?.target_lang || targetLang))?.name ||
    targetLang;

  const canStart =
    Boolean(selectedFile) && !(sourceLang !== 'auto' && sourceLang === targetLang);

  return (
    <div>
      <Navbar backendStatus={backendStatus} />

      <Hero
        onGetStarted={() =>
          studioRef.current?.scrollIntoView({ behavior: 'smooth' })
        }
      />

      <main id="studio" ref={studioRef} className="studio-section">
        <div className="container">
          <div className="section-header">
            <h2>Localization Studio</h2>
            <p>
              Upload a textbook diagram, select your target language, and generate a
              structure-preserved localized edition.
            </p>
          </div>

          <div className="studio-grid">
            <ImageUploader
              selectedFile={selectedFile}
              previewUrl={previewUrl}
              imageMeta={imageMeta}
              onFileSelect={handleFileSelect}
              onClearFile={handleClearFile}
              disabled={isProcessing}
            />

            <div className="card">
              <LanguageSelector
                sourceLanguages={sourceLanguages}
                targetLanguages={targetLanguages}
                sourceLang={sourceLang}
                targetLang={targetLang}
                onSourceChange={setSourceLang}
                onTargetChange={setTargetLang}
                onSwap={handleSwapLanguages}
                disabled={isProcessing}
              />

              <ProcessingLoader
                canStart={canStart}
                isProcessing={isProcessing}
                currentStageIndex={stageIndex}
                statusMessage={statusMessage}
                uploadPercent={uploadPercent}
                onStart={handleLocalize}
              />

              {apiError && (
                <div className="alert alert-error" role="alert">
                  <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
                  <span>{apiError}</span>
                </div>
              )}
            </div>
          </div>

          <ResultSection
            result={result}
            targetLanguageName={targetLanguageName}
            onRegenerate={handleRegenerate}
            isRegenerating={isRegenerating}
            onResetAll={handleClearFile}
          />
        </div>
      </main>

      <section id="how-it-works" className="info-section alt">
        <div className="container">
          <div className="section-header">
            <h2>How It Works</h2>
            <p>
              A four-stage computer vision and generative inpainting pipeline built for
              educational publishers.
            </p>
          </div>
          <div className="steps-grid">
            <div className="step-card">
              <div className="step-num">1</div>
              <h3>OCR Text Detection</h3>
              <p>
                EasyOCR scans upscaled diagram regions to locate annotations, scientific
                terms, and exact bounding polygons.
              </p>
            </div>
            <div className="step-card">
              <div className="step-num">2</div>
              <h3>Scientific Translation</h3>
              <p>
                Translates detected labels into Indian and international languages while
                preserving technical meaning and chemical notation.
              </p>
            </div>
            <div className="step-card">
              <div className="step-num">3</div>
              <h3>Smart Mask & LaMa Inpaint</h3>
              <p>
                Segments text strokes away from nearby arrows and borders, then erases
                original text via Big-LaMa AI inpainting.
              </p>
            </div>
            <div className="step-card">
              <div className="step-num">4</div>
              <h3>Unicode Reconstruction</h3>
              <p>
                Shapes and places translated text with matching colors, automatic wrapping,
                and instant publisher editing.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section id="features" className="info-section">
        <div className="container">
          <div className="section-header">
            <h2>Key Capabilities</h2>
            <p>
              Designed specifically for multi-market textbook, worksheet, and e-learning
              localization.
            </p>
          </div>
          <div className="features-grid">
            <div className="feature-card">
              <div className="feature-icon">
                <Layers size={21} />
              </div>
              <h3>Non-Destructive Visual Preservation</h3>
              <p>
                Pixels outside the text stroke mask remain untouched from your original
                artwork, keeping arrows, leader lines, and cells crisp.
              </p>
            </div>
            <div className="feature-card">
              <div className="feature-icon">
                <BookOpen size={21} />
              </div>
              <h3>Full Indian Script Shaping</h3>
              <p>
                Native Unicode rendering supports Hindi, Telugu, Tamil, Kannada,
                Malayalam, Marathi, Bengali, Gujarati, and Japanese without tofu boxes.
              </p>
            </div>
            <div className="feature-card">
              <div className="feature-icon">
                <SlidersHorizontal size={21} />
              </div>
              <h3>Split-Slider Verification</h3>
              <p>
                Inspect original, AI-inpainted, and localized diagrams side-by-side or
                with an interactive swipe divider.
              </p>
            </div>
            <div className="feature-card">
              <div className="feature-icon">
                <Sparkles size={21} />
              </div>
              <h3>Publisher Manual Correction</h3>
              <p>
                Edit any translated label directly in the review table and regenerate the
                output image in milliseconds.
              </p>
            </div>
            <div className="feature-card">
              <div className="feature-icon">
                <Cpu size={21} />
              </div>
              <h3>LaMa Neural Inpainting</h3>
              <p>
                Uses Fourier Convolution LaMa inpainting on PyTorch (with GPU support
                when available) to reconstruct gradients and textures cleanly.
              </p>
            </div>
            <div className="feature-card">
              <div className="feature-icon">
                <ShieldCheck size={21} />
              </div>
              <h3>Validated & Secure Handling</h3>
              <p>
                Strict image header checks, UUID filenames, size limits, and automatic
                temporary file cleanup keep workflows reliable.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section id="about" className="info-section alt">
        <div className="container">
          <div className="about-box">
            <div>
              <span className="eyebrow" style={{ marginBottom: 12 }}>
                About Localize Learn AI
              </span>
              <h2 style={{ fontSize: '1.7rem', marginBottom: 8 }}>
                Accelerating Multilingual EdTech Publishing
              </h2>
              <p>
                Localize Learn AI eliminates the slow manual graphic-design bottleneck
                faced by textbook publishers translating STEM diagrams for regional and
                global classrooms. Built with React, Vite, Flask, EasyOCR, and Big-LaMa
                inpainting.
              </p>
            </div>
            <div className="about-stats">
              <div className="stat-tile">
                <strong>15+</strong>
                <span>Target Languages</span>
              </div>
              <div className="stat-tile">
                <strong>LaMa AI</strong>
                <span>Structure Inpainting</span>
              </div>
              <div className="stat-tile">
                <strong>7-Stage</strong>
                <span>Live Pipeline Tracking</span>
              </div>
              <div className="stat-tile">
                <strong>100%</strong>
                <span>Non-Destructive Edits</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <footer className="footer">
        <div className="container">
          Localize Learn AI — Textbook Diagram Localizer • Built with React, Flask,
          EasyOCR &amp; Big-LaMa Inpainting
        </div>
      </footer>
    </div>
  );
}
