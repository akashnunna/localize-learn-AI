import axios from 'axios';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5000';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000,
});

/**
 * Fetch backend health status.
 */
export async function checkBackendHealth() {
  const { data } = await api.get('/api/health', { timeout: 6000 });
  return data;
}

/**
 * Fetch supported source and target languages.
 */
export async function fetchLanguages() {
  const { data } = await api.get('/api/languages', { timeout: 6000 });
  return data;
}

/**
 * Start asynchronous diagram localization job so UI can track real backend stages.
 */
export async function startLocalizationJob(file, sourceLang, targetLang, onUploadProgress) {
  const formData = new FormData();
  formData.append('image', file);
  formData.append('source_lang', sourceLang);
  formData.append('target_lang', targetLang);

  const { data } = await api.post('/api/localize/start', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (progressEvent) => {
      if (onUploadProgress && progressEvent.total) {
        const pct = Math.round((progressEvent.loaded * 100) / progressEvent.total);
        onUploadProgress(pct);
      }
    },
  });
  return data;
}

/**
 * Poll live job status from backend.
 */
export async function getLocalizationStatus(jobId) {
  const { data } = await api.get(`/api/localize/status/${encodeURIComponent(jobId)}`, {
    timeout: 10000,
  });
  return data;
}

/**
 * Non-destructively regenerate localized image after manual translation edits.
 */
export async function regenerateLocalizedDiagram(jobId, targetLang, regions) {
  const { data } = await api.post('/api/regenerate', {
    job_id: jobId,
    target_lang: targetLang,
    regions,
  });
  return data;
}

/**
 * Build full URL for backend-hosted assets (uploads, outputs, downloads).
 */
export function resolveAssetUrl(relativePath) {
  if (!relativePath) return '';
  if (relativePath.startsWith('http://') || relativePath.startsWith('https://')) {
    return relativePath;
  }
  return `${API_BASE_URL}${relativePath}`;
}

/**
 * Extract human-readable error message from Axios error responses.
 */
export function extractApiError(err) {
  if (err?.response?.data?.error) {
    return err.response.data.error;
  }
  if (err?.code === 'ERR_NETWORK' || err?.message === 'Network Error') {
    return `Cannot connect to backend server at ${API_BASE_URL}. Please ensure the Flask server is running.`;
  }
  if (err?.code === 'ECONNABORTED') {
    return 'Request timed out while processing the diagram. Please try a smaller image or retry.';
  }
  return err?.message || 'An unexpected error occurred during processing.';
}

export default api;
