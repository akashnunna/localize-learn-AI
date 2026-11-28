import React from 'react';
import { AlertTriangle, ArrowLeftRight, Languages } from 'lucide-react';

export default function LanguageSelector({
  sourceLanguages,
  targetLanguages,
  sourceLang,
  targetLang,
  onSourceChange,
  onTargetChange,
  onSwap,
  disabled,
}) {
  const isSameLanguage = sourceLang !== 'auto' && sourceLang === targetLang;

  return (
    <div>
      <div className="card-title">
        <Languages size={20} color="#4f46e5" />
        <span>2. Select Localization Languages</span>
      </div>

      <div className="lang-grid">
        <div className="form-field">
          <label htmlFor="source-lang">Source Language</label>
          <select
            id="source-lang"
            className="select-input"
            value={sourceLang}
            onChange={(e) => onSourceChange(e.target.value)}
            disabled={disabled}
          >
            {sourceLanguages.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.name}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          className="swap-btn"
          title="Swap source and target languages"
          onClick={onSwap}
          disabled={disabled || sourceLang === 'auto'}
        >
          <ArrowLeftRight size={17} />
        </button>

        <div className="form-field">
          <label htmlFor="target-lang">Target Language</label>
          <select
            id="target-lang"
            className="select-input"
            value={targetLang}
            onChange={(e) => onTargetChange(e.target.value)}
            disabled={disabled}
          >
            {targetLanguages.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {isSameLanguage && (
        <div className="alert alert-warning" role="alert">
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
          <span>
            Source and target languages cannot be the same. Choose a different target
            language.
          </span>
        </div>
      )}
    </div>
  );
}
