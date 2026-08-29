import { FormEvent, useEffect, useRef, useState } from "react";

import { api, ApiError } from "../../api/client";
import { downloadFile } from "../../api/download";
import { FileItem, Folder } from "../../api/types";
import { ShareDialog } from "../share/ShareDialog";
import { useResumableUpload } from "../upload/useResumableUpload";

export function FolderBrowser() {
  const [stack, setStack] = useState<Folder[]>([]); // breadcrumb trail; empty = root
  const [childFolders, setChildFolders] = useState<Folder[]>([]);
  const [childFiles, setChildFiles] = useState<FileItem[]>([]);
  const [newFolderName, setNewFolderName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [sharingResource, setSharingResource] = useState<{ type: "file" | "folder"; id: string } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const { progress, upload } = useResumableUpload();

  const currentFolder = stack.at(-1) ?? null;

  async function refresh() {
    setLoading(true);
    try {
      const folderParam = currentFolder ? `?parent_id=${currentFolder.id}` : "";
      const fileParam = currentFolder ? `?folder_id=${currentFolder.id}` : "";
      const [folders, files] = await Promise.all([
        api.get<Folder[]>(`/folders${folderParam}`),
        api.get<FileItem[]>(`/files${fileParam}`),
      ]);
      setChildFolders(folders);
      setChildFiles(files);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "failed to load");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentFolder?.id]);

  useEffect(() => {
    if (progress.state === "done") refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [progress.state]);

  async function handleCreateFolder(e: FormEvent) {
    e.preventDefault();
    if (!newFolderName.trim()) return;
    try {
      await api.post<Folder>("/folders", { name: newFolderName.trim(), parent_id: currentFolder?.id ?? null });
      setNewFolderName("");
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "failed to create folder");
    }
  }

  async function handleDeleteFolder(folder: Folder) {
    if (!confirm(`Delete "${folder.name}" and everything inside it?`)) return;
    try {
      await api.delete(`/folders/${folder.id}`);
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "failed to delete folder");
    }
  }

  async function handleDeleteFile(file: FileItem) {
    if (!confirm(`Delete "${file.name}"?`)) return;
    try {
      await api.delete(`/files/${file.id}`);
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "failed to delete file");
    }
  }

  function handleFileSelected(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    upload(file, currentFolder?.id ?? null);
    e.target.value = "";
  }

  return (
    <div>
      <nav style={{ marginBottom: "1rem" }}>
        <button onClick={() => setStack([])}>Home</button>
        {stack.map((f, i) => (
          <span key={f.id}>
            {" / "}
            <button onClick={() => setStack(stack.slice(0, i + 1))}>{f.name}</button>
          </span>
        ))}
      </nav>

      <form onSubmit={handleCreateFolder} style={{ marginBottom: "0.5rem" }}>
        <input
          placeholder="New folder name"
          value={newFolderName}
          onChange={(e) => setNewFolderName(e.target.value)}
        />
        <button type="submit">Create folder</button>
        {currentFolder && <button onClick={() => setSharingResource({ type: "folder", id: currentFolder.id })}>Share this folder</button>}
      </form>

      <div style={{ marginBottom: "1rem" }}>
        <input ref={fileInputRef} type="file" onChange={handleFileSelected} />
        {progress.state === "uploading" && (
          <p>
            Uploading... {progress.committedChunks}/{progress.totalChunks} chunks
          </p>
        )}
        {progress.state === "error" && <p style={{ color: "crimson" }}>Upload failed: {progress.error}</p>}
        {progress.state === "done" && <p>Upload complete.</p>}
      </div>

      {error && <p style={{ color: "crimson" }}>{error}</p>}
      {loading ? (
        <p>Loading...</p>
      ) : (
        <>
          <h3>Folders</h3>
          <ul>
            {childFolders.map((folder) => (
              <li key={folder.id}>
                <button onClick={() => setStack([...stack, folder])}>{folder.name}</button>{" "}
                <button onClick={() => setSharingResource({ type: "folder", id: folder.id })}>Share</button>{" "}
                <button onClick={() => handleDeleteFolder(folder)}>Delete</button>
              </li>
            ))}
            {childFolders.length === 0 && <li>No folders here yet.</li>}
          </ul>

          <h3>Files</h3>
          <ul>
            {childFiles.map((file) => (
              <li key={file.id}>
                {file.name} ({(file.size_bytes / 1024).toFixed(1)} KB){" "}
                <button onClick={() => downloadFile(file.id, file.name)}>Download</button>{" "}
                <button onClick={() => setSharingResource({ type: "file", id: file.id })}>Share</button>{" "}
                <button onClick={() => handleDeleteFile(file)}>Delete</button>
              </li>
            ))}
            {childFiles.length === 0 && <li>No files here yet.</li>}
          </ul>
        </>
      )}

      {sharingResource && (
        <ShareDialog
          resourceType={sharingResource.type}
          resourceId={sharingResource.id}
          onClose={() => setSharingResource(null)}
        />
      )}
    </div>
  );
}
