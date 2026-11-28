import React from 'react';
import { CheckCircle2, Circle, Loader2, Sparkles } from 'lucide-react';

const STAGES = [
  { key: 'uploading', index: 1, label: 'Uploading image' },
  { key: 'detecting_text', index: 2, label: 'Detecting text' },
  { key: 'extracting_labels', index: 3, label: 'Extracting labels' },
  { key: 'translating', index: 4, label: 'Translating content' },
  { key: 'removing_text', index: 5, label: 'Removing original text' },
  { key: 'reconstructing', index: 6, label: 'Reconstructing diagram' },
  { key: 'generating_final', index: 7, label: 'Generating final image' },
];

export default function ProcessingLoader({
  canStart,
  isProcessing,
  currentStageIndex,
  statusMessage,
  uploadPercent,
  onStart,
}) {
  const isCompletedAll = !isProcessing && currentStageIndex === 7;
  const pct =
    currentStageIndex <= 1
      ? Math.max(5, Math.min(14, Math.round((uploadPercent || 0) * 0.14)))
      : Math.min(100, Math.round((currentStageIndex / STAGES.length) * 100));

  return (
    <div style={{ marginTop: 18 }}>
      <button
        type="button"
        className="btn btn-primary localize-cta"
        disabled={!canStart || isProcessing}
        onClick={onStart}
      >
        {isProcessing ? (
          <>
            <Loader2 size={19} className="spin" />
            Localizing Diagram...
          </>
        ) : (
          <>
            <Sparkles size={19} />
            Localize Diagram
          </>
        )}
      </button>

      {(isProcessing || currentStageIndex > 0) && (
        <div className="stages-panel" aria-live="polite">
          <div className="stages-header">
            <span>{statusMessage || 'Starting localization pipeline...'}</span>
            <span>{isCompletedAll ? '100%' : `${pct}%`}</span>
          </div>

          <div className="progress-track">
            <div
              className="progress-fill"
              style={{ width: `${isCompletedAll ? 100 : pct}%` }}
            />
          </div>

          <div className="stage-list">
            {STAGES.map((stage) => {
              const isDone =
                isCompletedAll || currentStageIndex > stage.index;
              const isActive =
                isProcessing && currentStageIndex === stage.index;

              return (
                <div
                  key={stage.key}
                  className={`stage-row ${isDone ? 'done' : isActive ? 'active' : ''}`}
                >
                  {isDone ? (
                    <CheckCircle2 size={16} />
                  ) : isActive ? (
                    <Loader2 size={16} className="spin" />
                  ) : (
                    <Circle size={15} />
                  )}
                  <span>
                    {stage.index}. {stage.label}
                    {stage.index === 1 && isActive && uploadPercent > 0
                      ? ` (${uploadPercent}%)`
                      : ''}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
