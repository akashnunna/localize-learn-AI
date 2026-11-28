import React, { useEffect, useState } from 'react';
import { Check, Loader2, PencilLine, RotateCcw } from 'lucide-react';

export default function DetectedText({
  regions,
  onRegenerate,
  isRegenerating,
}) {
  const [drafts, setDrafts] = useState([]);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    setDrafts(
      (regions || []).map((r) => ({
        id: r.id,
        text: r.text,
        translated_text: r.translated_text,
        confidence: r.confidence,
      }))
    );
    setDirty(false);
  }, [regions]);

  const handleEdit = (id, value) => {
    setDrafts((prev) =>
      prev.map((item) =>
        item.id === id ? { ...item, translated_text: value } : item
      )
    );
    setDirty(true);
  };

  const handleReset = () => {
    setDrafts(
      (regions || []).map((r) => ({
        id: r.id,
        text: r.text,
        translated_text: r.translated_text,
        confidence: r.confidence,
      }))
    );
    setDirty(false);
  };

  if (!regions || regions.length === 0) {
    return (
      <div className="card labels-card">
        <div className="card-title">
          <PencilLine size={19} color="#4f46e5" />
          <span>Detected Diagram Labels</span>
        </div>
        <p style={{ margin: 0, color: '#64748b', fontSize: '0.9rem' }}>
          No readable text labels were detected in this diagram.
        </p>
      </div>
    );
  }

  return (
    <div className="card labels-card">
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: 12,
          marginBottom: 14,
        }}
      >
        <div>
          <div className="card-title" style={{ marginBottom: 4 }}>
            <PencilLine size={19} color="#4f46e5" />
            <span>Detected Labels & Manual Translation Review ({regions.length})</span>
          </div>
          <p style={{ margin: 0, fontSize: '0.84rem', color: '#64748b' }}>
            Review OCR detections and refine any translated term below, then regenerate
            without altering the underlying diagram.
          </p>
        </div>

        <div style={{ display: 'flex', gap: 8 }}>
          {dirty && (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={handleReset}
              disabled={isRegenerating}
            >
              <RotateCcw size={14} />
              Reset Edits
            </button>
          )}
          <button
            type="button"
            className="btn btn-indigo btn-sm"
            disabled={!dirty || isRegenerating}
            onClick={() => onRegenerate(drafts)}
          >
            {isRegenerating ? (
              <>
                <Loader2 size={14} className="spin" />
                Regenerating...
              </>
            ) : (
              <>
                <Check size={14} />
                Apply Edits & Regenerate
              </>
            )}
          </button>
        </div>
      </div>

      <div className="labels-table-wrap">
        <table className="labels-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Detected Original Text</th>
              <th>Confidence</th>
              <th>Translated Label (Editable)</th>
            </tr>
          </thead>
          <tbody>
            {drafts.map((item) => (
              <tr key={item.id}>
                <td>
                  <span className="label-id-pill">{item.id}</span>
                </td>
                <td style={{ fontWeight: 600 }}>{item.text}</td>
                <td>{Math.round((item.confidence || 0) * 100)}%</td>
                <td>
                  <input
                    type="text"
                    className="edit-translation-input"
                    value={item.translated_text}
                    onChange={(e) => handleEdit(item.id, e.target.value)}
                    disabled={isRegenerating}
                    aria-label={`Translated text for ${item.text}`}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
