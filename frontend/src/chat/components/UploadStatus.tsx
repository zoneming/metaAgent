import React from "react";

import type { DocumentUploadEntry } from "../useChatSession";

type UploadStatusProps = {
  uploads: DocumentUploadEntry[];
  onDetach: (documentId: string) => void;
  onRetry: () => void;
};

function statusLabel(status: DocumentUploadEntry["status"]): string {
  if (status === "uploading") {
    return "Uploading";
  }
  if (status === "processing") {
    return "Processing";
  }
  if (status === "ready") {
    return "Ready for Q&A";
  }
  if (status === "failed") {
    return "Failed";
  }
  return "Detached";
}

export function UploadStatus({ uploads, onDetach, onRetry }: UploadStatusProps): React.JSX.Element | null {
  if (!uploads.length) {
    return null;
  }

  return (
    <section aria-label="uploads">
      <h2>Documents</h2>
      <ul>
        {uploads.map((upload) => (
          <li key={upload.documentId}>
            <strong>{upload.filename}</strong>
            <span> - {statusLabel(upload.status)}</span>
            {upload.status === "failed" ? (
              <>
                <p>{upload.message ?? "Upload failed. Please try again."}</p>
                <button type="button" onClick={onRetry}>
                  Re-upload
                </button>
              </>
            ) : null}
            {upload.status === "ready" ? (
              <button type="button" onClick={() => onDetach(upload.documentId)}>
                Detach
              </button>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
