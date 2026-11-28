import React from 'react';
import {
  ArrowRight,
  Eraser,
  Languages,
  ScanText,
  Sparkles,
  Type,
} from 'lucide-react';

export default function Hero({ onGetStarted }) {
  return (
    <section id="home" className="hero">
      <div className="container hero-grid">
        <div>
          <div className="eyebrow">
            <Sparkles size={14} />
            EdTech Visual Localization Engine
          </div>
          <h1>
            Make Every Diagram <span>Speak Every Language.</span>
          </h1>
          <p className="hero-subtitle">
            AI-powered textbook diagram localization that preserves visual structure
            while translating educational content.
          </p>
          <div className="hero-actions">
            <button type="button" className="btn btn-primary" onClick={onGetStarted}>
              Get Started
              <ArrowRight size={18} />
            </button>
            <a href="#how-it-works" className="btn btn-secondary">
              Explore Pipeline
            </a>
          </div>
        </div>

        <div className="hero-card" aria-label="AI Localization Pipeline Overview">
          <div className="hero-card-header">
            <span>Structure-Preserving Pipeline</span>
            <span className="badge">EasyOCR + LaMa + Unicode</span>
          </div>
          <div className="pipeline-mini-steps">
            <div className="pipeline-mini-item">
              <span className="pipeline-mini-icon">
                <ScanText size={16} />
              </span>
              <div>
                <strong>1. OCR Region Grounding</strong>
                <div style={{ fontSize: '0.8rem', color: '#64748b' }}>
                  Detects labels, scientific terms & exact coordinates
                </div>
              </div>
            </div>
            <div className="pipeline-mini-item">
              <span className="pipeline-mini-icon">
                <Languages size={16} />
              </span>
              <div>
                <strong>2. Domain-Aware Translation</strong>
                <div style={{ fontSize: '0.8rem', color: '#64748b' }}>
                  Translates into Hindi, Telugu, Tamil, Kannada & 11+ languages
                </div>
              </div>
            </div>
            <div className="pipeline-mini-item">
              <span className="pipeline-mini-icon">
                <Eraser size={16} />
              </span>
              <div>
                <strong>3. AI Image Inpainting (LaMa)</strong>
                <div style={{ fontSize: '0.8rem', color: '#64748b' }}>
                  Erases original labels while keeping arrows & lines intact
                </div>
              </div>
            </div>
            <div className="pipeline-mini-item">
              <span className="pipeline-mini-icon">
                <Type size={16} />
              </span>
              <div>
                <strong>4. Native Unicode Reconstruction</strong>
                <div style={{ fontSize: '0.8rem', color: '#64748b' }}>
                  Places properly shaped script back into original callouts
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
