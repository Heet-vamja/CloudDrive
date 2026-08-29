import { useCallback, useRef, useState } from "react";

import { api, getAccessToken } from "../../api/client";

const CHUNK_SIZE = 4 * 1024 * 1024; // must match the server's CHUNK_SIZE_BYTES
const MAX_CONCURRENT_CHUNKS = 3;

interface CreateUploadResponse {
  upload_id: string;
  total_chunks: number;
  chunk_size_bytes: number;
}

interface UploadStatusResponse {
  upload_id: string;
  total_chunks: number;
  committed_chunk_indices: number[];
}

export type UploadState = "idle" | "uploading" | "done" | "error";

export interface UploadProgress {
  state: UploadState;
  committedChunks: number;
  totalChunks: number;
  error?: string;
}

async function sha256Hex(data: ArrayBuffer): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

async function putChunk(uploadId: string, index: number, blob: Blob): Promise<void> {
  const buffer = await blob.arrayBuffer();
  const hash = await sha256Hex(buffer);

  const headers: Record<string, string> = { "X-Chunk-SHA256": hash };
  const token = getAccessToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`/api/uploads/${uploadId}/chunks/${index}`, {
    method: "PUT",
    headers,
    body: buffer,
    credentials: "include",
  });
  if (!res.ok) throw new Error(`chunk ${index} failed: ${res.status}`);
}

async function runWithConcurrency<T>(items: T[], limit: number, worker: (item: T) => Promise<void>): Promise<void> {
  let cursor = 0;
  async function next(): Promise<void> {
    while (cursor < items.length) {
      const item = items[cursor++];
      await worker(item);
    }
  }
  await Promise.all(Array.from({ length: Math.min(limit, items.length) }, next));
}

export function useResumableUpload() {
  const [progress, setProgress] = useState<UploadProgress>({ state: "idle", committedChunks: 0, totalChunks: 0 });
  const cancelledRef = useRef(false);

  const upload = useCallback(async (file: File, folderId: string | null) => {
    cancelledRef.current = false;
    setProgress({ state: "uploading", committedChunks: 0, totalChunks: 0 });

    try {
      const session = await api.post<CreateUploadResponse>("/uploads", {
        filename: file.name,
        size_bytes: file.size,
        mime_type: file.type || "application/octet-stream",
        folder_id: folderId,
      });

      // resumable in the sense that matters here: if this hook is re-invoked with the
      // same upload_id (e.g. persisted client-side and resumed after a reload), only
      // the chunks NOT already committed get (re-)sent.
      const status = await api.get<UploadStatusResponse>(`/uploads/${session.upload_id}/status`);
      const committed = new Set(status.committed_chunk_indices);

      const pending: number[] = [];
      for (let i = 0; i < session.total_chunks; i++) {
        if (!committed.has(i)) pending.push(i);
      }

      let done = committed.size;
      setProgress({ state: "uploading", committedChunks: done, totalChunks: session.total_chunks });

      await runWithConcurrency(pending, MAX_CONCURRENT_CHUNKS, async (index) => {
        if (cancelledRef.current) return;
        const start = index * CHUNK_SIZE;
        const blob = file.slice(start, start + CHUNK_SIZE);
        await putChunk(session.upload_id, index, blob);
        done += 1;
        setProgress({ state: "uploading", committedChunks: done, totalChunks: session.total_chunks });
      });

      if (cancelledRef.current) return;

      await api.post(`/uploads/${session.upload_id}/complete`);
      setProgress({ state: "done", committedChunks: session.total_chunks, totalChunks: session.total_chunks });
    } catch (err) {
      setProgress((prev) => ({ ...prev, state: "error", error: err instanceof Error ? err.message : "upload failed" }));
    }
  }, []);

  const cancel = useCallback(() => {
    cancelledRef.current = true;
  }, []);

  return { progress, upload, cancel };
}
