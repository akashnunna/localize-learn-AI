import React, { useRef, useState } from 'react';
import { Columns2, Eraser, MoveHorizontal } from 'lucide-react';

export default function ImageComparison({
  originalUrl,
  localizedUrl,
  inpaintedUrl,
  targetLanguageName,
}) {
  const [mode, setMode] = useState('slider'); // 'slider' | 'side-by-side' | 'inpainted'
  const [sliderPct, setSliderPct] = useState(50);
  const containerRef = useRef(null);
  const draggingRef = useRef(false);

  const updateFromClientX = (clientX) => {
    const el = containerRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    if (rect.width <= 0) return;
    const raw = ((clientX - rect.left) / rect.width) * 100;
    setSliderPct(Math.max(2, Math.min(98, raw)));
  };

  const handlePointerDown = (e) => {
    draggingRef.current = true;
    e.currentTarget.setPointerCapture?.(e.pointerId);
    updateFromClientX(e.clientX);
  };

  const handlePointerMove = (e) => {
    if (!draggingRef.current) return;
    updateFromClientX(e.clientX);
  };

  const handlePointerUp = () => {
    draggingRef.current = false;
  };

  return (
    <div>
      <div className="results-toolbar">
        <div className="view-tabs" role="tablist" aria-label="Comparison view modes">
          <button
            type="button"
            className={`view-tab ${mode === 'slider' ? 'active' : ''}`}
            onClick={() => setMode('slider')}
          >
            <MoveHorizontal size={14} style={{ marginRight: 6, verticalAlign: -2 }} />
            Split Slider
          </button>
          <button
            type="button"
            className={`view-tab ${mode === 'side-by-side' ? 'active' : ''}`}
            onClick={() => setMode('side-by-side')}
          >
            <Columns2 size={14} style={{ marginRight: 6, verticalAlign: -2 }} />
            Side by Side
          </button>
          {inpaintedUrl && (
            <button
              type="button"
              className={`view-tab ${mode === 'inpainted' ? 'active' : ''}`}
              onClick={() => setMode('inpainted')}
            >
              <Eraser size={14} style={{ marginRight: 6, verticalAlign: -2 }} />
              Inpainted Layer
            </button>
          )}
        </div>
      </div>

      {mode === 'slider' && (
        <div
          ref={containerRef}
          className="split-container"
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
        >
          <span className="split-tag left">Original</span>
          <span className="split-tag right">Localized ({targetLanguageName})</span>

          <img
            src={localizedUrl}
            alt="Localized textbook diagram"
            className="split-img-base"
            draggable={false}
          />

          <div
            className="split-overlay"
            style={{ clipPath: `inset(0 ${100 - sliderPct}% 0 0)` }}
          >
            <img
              src={originalUrl}
              alt="Original textbook diagram"
              draggable={false}
            />
          </div>

          <div className="split-handle" style={{ left: `${sliderPct}%` }}>
            <div className="split-knob">
              <MoveHorizontal size={17} />
            </div>
          </div>
        </div>
      )}

      {mode === 'side-by-side' && (
        <div className="side-by-side-grid">
          <div className="compare-pane">
            <div className="compare-pane-head">
              <span>Original Diagram</span>
            </div>
            <img src={originalUrl} alt="Original textbook diagram" />
          </div>
          <div className="compare-pane">
            <div className="compare-pane-head">
              <span>Localized Diagram ({targetLanguageName})</span>
            </div>
            <img src={localizedUrl} alt="Localized textbook diagram" />
          </div>
        </div>
      )}

      {mode === 'inpainted' && inpaintedUrl && (
        <div className="side-by-side-grid">
          <div className="compare-pane">
            <div className="compare-pane-head">
              <span>Original Diagram</span>
            </div>
            <img src={originalUrl} alt="Original textbook diagram" />
          </div>
          <div className="compare-pane">
            <div className="compare-pane-head">
              <span>AI Inpainted (Text Removed, Structure Preserved)</span>
            </div>
            <img src={inpaintedUrl} alt="AI inpainted clean diagram" />
          </div>
        </div>
      )}
    </div>
  );
}
