import React, { useRef, useState } from 'react';
import {
  AlertCircle,
  Image as ImageIcon,
  RefreshCw,
  Trash2,
  UploadCloud,
} from 'lucide-react';

const MAX_BYTES = 15 * 1024 * 1024;
const ALLOWED_MIME = ['image/png', 'image/jpeg', 'image/jpg'];
const ALLOWED_EXT = ['png', 'jpg', 'jpeg'];

const SAMPLE_DIAGRAMS = [
  { id: 'water_cycle', label: 'Water Cycle', path: '/samples/water_cycle.png' },
  { id: 'plant_cell', label: 'Plant Cell', path: '/samples/plant_cell.png' },
  { id: 'solar_system', label: 'Solar System', path: '/samples/solar_system.png' },
  { id: 'respiratory_system', label: 'Respiratory', path: '/samples/respiratory_system.png' },
];

export default function ImageUploader({
  selectedFile,
  previewUrl,
  imageMeta,
  onFileSelect,
  onClearFile,
  disabled,
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [validationError, setValidationError] = useState('');

  const validateAndEmit = (file) => {
    setValidationError('');
    if (!file) return;

    const ext = file.name.split('.').pop()?.toLowerCase() || '';
    if (!ALLOWED_MIME.includes(file.type) && !ALLOWED_EXT.includes(ext)) {
      setValidationError(
        'Unsupported format. Please upload a PNG, JPG, or JPEG diagram image.'
      );
      return;
    }
    if (file.size === 0) {
      setValidationError('The selected file is empty.');
      return;
    }
    if (file.size > MAX_BYTES) {
      setValidationError(
        `File size (${(file.size / (1024 * 1024)).toFixed(2)} MB) exceeds the 15 MB limit.`
      );
      return;
    }

    onFileSelect(file);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    if (disabled) return;
    const file = e.dataTransfer.files?.[0];
    validateAndEmit(file);
  };

  const handleSampleClick = async (sample) => {
    if (disabled) return;
    setValidationError('');
    try {
      const response = await fetch(sample.path);
      if (!response.ok) {
        throw new Error('Sample diagram could not be loaded.');
      }
      const blob = await response.blob();
      const file = new File([blob], `${sample.id}.png`, { type: 'image/png' });
      onFileSelect(file);
    } catch (err) {
      setValidationError(err.message || 'Failed to load sample diagram.');
    }
  };

  return (
    <div className="card">
      <div className="card-title">
        <ImageIcon size={20} color="#0d9488" />
        <span>1. Upload Textbook Diagram</span>
      </div>

      <input
        ref={inputRef}
        type="file"
        accept=".png,.jpg,.jpeg,image/png,image/jpeg"
        style={{ display: 'none' }}
        onChange={(e) => {
          validateAndEmit(e.target.files?.[0]);
          e.target.value = '';
        }}
      />

      {!selectedFile ? (
        <div
          className={`dropzone ${dragging ? 'dragging' : ''}`}
          onDragOver={(e) => {
            e.preventDefault();
            if (!disabled) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          onClick={() => !disabled && inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if ((e.key === 'Enter' || e.key === ' ') && !disabled) {
              inputRef.current?.click();
            }
          }}
        >
          <div className="dropzone-icon">
            <UploadCloud size={26} />
          </div>
          <h3>Drag & drop your diagram here</h3>
          <p>Supports PNG, JPG, JPEG up to 15 MB</p>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={disabled}
            onClick={(e) => {
              e.stopPropagation();
              inputRef.current?.click();
            }}
          >
            Browse Files
          </button>
        </div>
      ) : (
        <div className="preview-box">
          <div className="preview-img-wrap">
            <img src={previewUrl} alt="Uploaded textbook diagram preview" />
          </div>
          <div className="preview-meta">
            <div className="preview-info">
              <strong>{selectedFile.name}</strong>
              <span>
                {(selectedFile.size / 1024).toFixed(1)} KB
                {imageMeta ? ` • ${imageMeta.width} × ${imageMeta.height} px` : ''}
              </span>
            </div>
            <div className="preview-actions">
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={disabled}
                onClick={() => inputRef.current?.click()}
              >
                <RefreshCw size={14} />
                Replace
              </button>
              <button
                type="button"
                className="btn btn-danger-ghost btn-sm"
                disabled={disabled}
                onClick={() => {
                  setValidationError('');
                  onClearFile();
                }}
              >
                <Trash2 size={14} />
                Remove
              </button>
            </div>
          </div>
        </div>
      )}

      {validationError && (
        <div className="alert alert-error" role="alert">
          <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
          <span>{validationError}</span>
        </div>
      )}

      <div className="samples-bar">
        <span className="samples-label">Or load a sample textbook diagram:</span>
        <div className="samples-grid">
          {SAMPLE_DIAGRAMS.map((sample) => (
            <button
              key={sample.id}
              type="button"
              className="sample-chip"
              disabled={disabled}
              onClick={() => handleSampleClick(sample)}
            >
              <img src={sample.path} alt={sample.label} />
              <span>{sample.label}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
