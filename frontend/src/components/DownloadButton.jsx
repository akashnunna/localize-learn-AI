import React from 'react';
import { Download } from 'lucide-react';

export default function DownloadButton({ downloadUrl, filename }) {
  return (
    <a
      href={downloadUrl}
      download={filename || 'localized-diagram.png'}
      className="btn btn-primary"
    >
      <Download size={18} />
      Download Localized Diagram
    </a>
  );
}
