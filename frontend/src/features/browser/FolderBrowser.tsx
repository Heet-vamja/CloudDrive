import {
  ChevronRight,
  Download,
  File as FileIcon,
  Folder as FolderIcon,
  FolderPlus,
  Home,
  Link2,
  Loader2,
  Trash2,
  Upload,
} from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";

import { api, ApiError } from "../../api/client";
import { downloadFile } from "../../api/download";
import { FileItem, Folder } from "../../api/types";
import { Alert, Button, Input } from "../../components/ui";
import { ShareDialog } from "../share/ShareDialog";
import { useResumableUpload } from "../upload/useResumableUpload";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let value = bytes / 1024;
  let unitIndex = 0;
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024;
    unitIndex++;
  }
  return `${value.toFixed(1)} ${units[unitIndex]}`;
}

export function FolderBrowser() {
  const [stack, setStack] = useState<Folder[]>([]);
  const [childFolders, setChildFolders] = useState<Folder[]>([]);
  const [childFiles, setChildFiles] = useState<FileItem[]>([]);
  const [creatingFolder, setCreatingFolder] = useState(false);
  const [newFolderName, setNewFolderName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [dragActive, setDragActive] = useState(false);
  const [sharingResource, setSharingResource] = useState<{ type: "file" | "folder"; id: string; name: string } | null>(
    null,
  );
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
      setCreatingFolder(false);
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

  function startUpload(file: File) {
    upload(file, currentFolder?.id ?? null);
  }

  function handleFileSelected(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) startUpload(file);
    e.target.value = "";
  }

  function handleDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) startUpload(file);
  }

  const isEmpty = !loading && childFolders.length === 0 && childFiles.length === 0;

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDragActive(true);
      }}
      onDragLeave={() => setDragActive(false)}
      onDrop={handleDrop}
      className="relative"
    >
      {/* breadcrumbs */}
      <nav className="mb-4 flex items-center gap-1 text-sm text-slate-500">
        <button
          onClick={() => setStack([])}
          className="flex items-center gap-1 rounded-md px-1.5 py-1 hover:bg-slate-100 hover:text-slate-900"
        >
          <Home size={14} /> My Drive
        </button>
        {stack.map((f, i) => (
          <span key={f.id} className="flex items-center gap-1">
            <ChevronRight size={14} className="text-slate-300" />
            <button
              onClick={() => setStack(stack.slice(0, i + 1))}
              className="rounded-md px-1.5 py-1 hover:bg-slate-100 hover:text-slate-900"
            >
              {f.name}
            </button>
          </span>
        ))}
      </nav>

      {/* action bar */}
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Button variant="primary" icon={<Upload size={15} />} onClick={() => fileInputRef.current?.click()}>
          Upload file
        </Button>
        <input ref={fileInputRef} type="file" className="hidden" onChange={handleFileSelected} />

        {creatingFolder ? (
          <form onSubmit={handleCreateFolder} className="flex items-center gap-2">
            <Input
              autoFocus
              placeholder="Folder name"
              value={newFolderName}
              onChange={(e) => setNewFolderName(e.target.value)}
              className="w-48"
              onBlur={() => !newFolderName && setCreatingFolder(false)}
            />
            <Button type="submit" variant="secondary">
              Create
            </Button>
          </form>
        ) : (
          <Button variant="secondary" icon={<FolderPlus size={15} />} onClick={() => setCreatingFolder(true)}>
            New folder
          </Button>
        )}

        {currentFolder && (
          <Button
            variant="ghost"
            icon={<Link2 size={15} />}
            onClick={() => setSharingResource({ type: "folder", id: currentFolder.id, name: currentFolder.name })}
          >
            Share this folder
          </Button>
        )}
      </div>

      {/* upload progress */}
      {progress.state === "uploading" && progress.totalChunks > 0 && (
        <div className="mb-4 rounded-lg border border-brand-200 bg-brand-50 p-3">
          <div className="mb-1.5 flex items-center justify-between text-xs font-medium text-brand-700">
            <span className="flex items-center gap-1.5">
              <Loader2 size={13} className="animate-spin" /> Uploading...
            </span>
            <span>
              {progress.committedChunks}/{progress.totalChunks} chunks
            </span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-brand-100">
            <div
              className="h-full rounded-full bg-brand-600 transition-all"
              style={{ width: `${(progress.committedChunks / progress.totalChunks) * 100}%` }}
            />
          </div>
        </div>
      )}
      {progress.state === "error" && <div className="mb-4"><Alert>Upload failed: {progress.error}</Alert></div>}

      {error && <div className="mb-4"><Alert>{error}</Alert></div>}

      {/* drag overlay */}
      {dragActive && (
        <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center rounded-xl border-2 border-dashed border-brand-400 bg-brand-50/80 backdrop-blur-sm">
          <div className="flex flex-col items-center gap-2 text-brand-600">
            <Upload size={28} />
            <span className="text-sm font-medium">Drop to upload</span>
          </div>
        </div>
      )}

      {/* content */}
      {loading ? (
        <div className="flex items-center justify-center py-16 text-slate-400">
          <Loader2 size={20} className="animate-spin" />
        </div>
      ) : isEmpty ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 py-16 text-center">
          <FolderIcon size={32} className="mb-2 text-slate-300" />
          <p className="text-sm font-medium text-slate-600">This folder is empty</p>
          <p className="text-xs text-slate-400">Drag a file here or use Upload</p>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-card">
          <ul className="divide-y divide-slate-100">
            {childFolders.map((folder) => (
              <li key={folder.id} className="group flex items-center gap-3 px-4 py-2.5 hover:bg-slate-50">
                <FolderIcon size={18} className="shrink-0 text-brand-500" />
                <button
                  onClick={() => setStack([...stack, folder])}
                  className="flex-1 truncate text-left text-sm font-medium text-slate-800 hover:text-brand-600"
                >
                  {folder.name}
                </button>
                <div className="hidden items-center gap-1 group-hover:flex">
                  <Button
                    variant="ghost"
                    className="!px-2 !py-1"
                    onClick={() => setSharingResource({ type: "folder", id: folder.id, name: folder.name })}
                    title="Share"
                  >
                    <Link2 size={15} />
                  </Button>
                  <Button variant="danger" className="!px-2 !py-1" onClick={() => handleDeleteFolder(folder)} title="Delete">
                    <Trash2 size={15} />
                  </Button>
                </div>
              </li>
            ))}

            {childFiles.map((file) => (
              <li key={file.id} className="group flex items-center gap-3 px-4 py-2.5 hover:bg-slate-50">
                <FileIcon size={18} className="shrink-0 text-slate-400" />
                <span className="flex-1 truncate text-sm text-slate-700">{file.name}</span>
                <span className="w-16 shrink-0 text-right text-xs text-slate-400">{formatBytes(file.size_bytes)}</span>
                <div className="flex items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100">
                  <Button variant="ghost" className="!px-2 !py-1" onClick={() => downloadFile(file.id, file.name)} title="Download">
                    <Download size={15} />
                  </Button>
                  <Button
                    variant="ghost"
                    className="!px-2 !py-1"
                    onClick={() => setSharingResource({ type: "file", id: file.id, name: file.name })}
                    title="Share"
                  >
                    <Link2 size={15} />
                  </Button>
                  <Button variant="danger" className="!px-2 !py-1" onClick={() => handleDeleteFile(file)} title="Delete">
                    <Trash2 size={15} />
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {sharingResource && (
        <ShareDialog
          resourceType={sharingResource.type}
          resourceId={sharingResource.id}
          resourceName={sharingResource.name}
          onClose={() => setSharingResource(null)}
        />
      )}
    </div>
  );
}
