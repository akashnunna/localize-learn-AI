import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Cpu,
  RotateCcw,
  Tag,
} from 'lucide-react';
import { resolveAssetUrl } from '../services/api';
import ImageComparison from './ImageComparison';
import DetectedText from './DetectedText';
import DownloadButton from './DownloadButton';

export default function ResultSection({
  result,
  targetLanguageName,
  onRegenerate,
  isRegenerating,
  onResetAll,
}) {
  if (!result) return null;

  const originalUrl = resolveAssetUrl(result.original_url);
  const localizedUrl = resolveAssetUrl(result.output_url);
  const inpaintedUrl = resolveAssetUrl(result.inpainted_url);
  const downloadUrl = resolveAssetUrl(result.download_url);
  const details = result.processing_details || {};

  return (
    <section className="results-section" aria-label="Localization Results">
      <div className="card">
        <div className="results-toolbar">
          <div>
            <div className="card-title" style={{ marginBottom: 6 }}>
              <CheckCircle2 size={21} color="#16a34a" />
              <span>Localized Diagram Ready</span>
            </div>
            <div className="telemetry-badges">
              <span className="badge">
                <Tag size={13} />
                {details.labels_count ?? 0} labels localized
              </span>
              {details.ocr_engine && (
                <span className="badge">
                  <Cpu size={13} />
                  OCR: {details.ocr_engine}
                </span>
              )}
              {details.inpainting_engine && (
                <span className="badge">Inpaint: {details.inpainting_engine}</span>
              )}
              {details.elapsed_seconds !== undefined && (
                <span className="badge">
                  <Clock size={13} />
                  {details.elapsed_seconds}s
                </span>
              )}
            </div>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
            <DownloadButton
              downloadUrl={downloadUrl}
              filename={result.output_filename}
            />
            <button
              type="button"
              className="btn btn-secondary"
              onClick={onResetAll}
            >
              <RotateCcw size={17} />
              Process Another Image
            </button>
          </div>
        </div>

        {result.warnings && result.warnings.length > 0 && (
          <div className="alert alert-warning" style={{ marginBottom: 16 }}>
            <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
            <div>
              {result.warnings.map((w, idx) => (
                <div key={idx}>{w}</div>
              ))}
            </div>
          </div>
        )}

        <ImageComparison
          originalUrl={originalUrl}
          localizedUrl={localizedUrl}
          inpaintedUrl={inpaintedUrl}
          targetLanguageName={targetLanguageName}
        />
      </div>

      <DetectedText
        regions={result.regions}
        onRegenerate={onRegenerate}
        isRegenerating={isRegenerating}
      />
    </section>
  );
}
