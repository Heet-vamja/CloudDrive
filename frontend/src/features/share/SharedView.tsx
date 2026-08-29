import { CloudUpload, Download, File as FileIcon, Folder as FolderIcon, Loader2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { Alert, Badge, Button, Card } from "../../components/ui";

interface SharedFile {
  id: string;
  name: string;
  size_bytes: number;
  mime_type: string;
}

interface SharedFolder {
  id: string;
  name: string;
}

interface SharedResource {
  role: "viewer" | "editor";
  resource_type: "file" | "folder";
  file: SharedFile | null;
  folder: SharedFolder | null;
  files: SharedFile[];
  subfolders: SharedFolder[];
}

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

async function fetchShare(token: string, folderId: string | null): Promise<SharedResource> {
  const params = folderId ? `?folder_id=${folderId}` : "";
  const res = await fetch(`/api/share/${token}${params}`);
  if (!res.ok) throw new Error((await res.json().catch(() => ({ detail: res.statusText }))).detail);
  return res.json();
}

async function downloadSharedFile(token: string, fileId: string, filename: string): Promise<void> {
  const res = await fetch(`/api/share/${token}/download/${fileId}`);
  if (!res.ok) throw new Error(`download failed: ${res.status}`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function Header() {
  return (
    <div className="mb-6 flex items-center gap-2 font-semibold text-slate-900">
      <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-600 text-white">
        <CloudUpload size={16} />
      </div>
      CloudDrive
    </div>
  );
}

export function SharedView() {
  const { token } = useParams<{ token: string }>();
  const [folderStack, setFolderStack] = useState<SharedFolder[]>([]);
  const [resource, setResource] = useState<SharedResource | null>(null);
  const [error, setError] = useState<string | null>(null);

  const currentFolderId = folderStack.at(-1)?.id ?? null;

  useEffect(() => {
    if (!token) return;
    setError(null);
    fetchShare(token, currentFolderId)
      .then(setResource)
      .catch((err) => setError(err instanceof Error ? err.message : "failed to load"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, currentFolderId]);

  if (!token) return null;

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-10">
      <div className="mx-auto max-w-xl">
        <Header />

        {error && <Alert>{error}</Alert>}

        {!error && !resource && (
          <div className="flex justify-center py-16 text-slate-400">
            <Loader2 size={20} className="animate-spin" />
          </div>
        )}

        {resource && resource.resource_type === "file" && resource.file && (
          <Card className="p-6">
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-slate-100 text-slate-500">
                <FileIcon size={20} />
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium text-slate-900">{resource.file.name}</p>
                <p className="text-xs text-slate-400">{formatBytes(resource.file.size_bytes)}</p>
              </div>
              <Badge tone="brand">{resource.role}</Badge>
            </div>
            <Button
              variant="primary"
              className="mt-4 w-full"
              icon={<Download size={15} />}
              onClick={() => downloadSharedFile(token, resource.file!.id, resource.file!.name)}
            >
              Download
            </Button>
          </Card>
        )}

        {resource && resource.resource_type === "folder" && (
          <Card className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <div className="flex items-center gap-2 text-sm text-slate-500">
                <button onClick={() => setFolderStack([])} className="hover:text-brand-600">
                  {resource.folder?.name ?? "Shared folder"}
                </button>
                {folderStack.map((f, i) => (
                  <span key={f.id} className="flex items-center gap-2">
                    <span>/</span>
                    <button onClick={() => setFolderStack(folderStack.slice(0, i + 1))} className="hover:text-brand-600">
                      {f.name}
                    </button>
                  </span>
                ))}
              </div>
              <Badge tone="brand">{resource.role}</Badge>
            </div>

            <ul className="divide-y divide-slate-100">
              {resource.subfolders.map((f) => (
                <li key={f.id} className="flex items-center gap-3 px-4 py-2.5 hover:bg-slate-50">
                  <FolderIcon size={17} className="text-brand-500" />
                  <button onClick={() => setFolderStack([...folderStack, f])} className="text-sm font-medium text-slate-700 hover:text-brand-600">
                    {f.name}
                  </button>
                </li>
              ))}
              {resource.files.map((f) => (
                <li key={f.id} className="flex items-center gap-3 px-4 py-2.5 hover:bg-slate-50">
                  <FileIcon size={17} className="text-slate-400" />
                  <span className="flex-1 truncate text-sm text-slate-700">{f.name}</span>
                  <span className="text-xs text-slate-400">{formatBytes(f.size_bytes)}</span>
                  <button onClick={() => downloadSharedFile(token, f.id, f.name)} className="text-slate-400 hover:text-brand-600">
                    <Download size={15} />
                  </button>
                </li>
              ))}
              {resource.subfolders.length === 0 && resource.files.length === 0 && (
                <li className="px-4 py-6 text-center text-sm text-slate-400">This folder is empty</li>
              )}
            </ul>
          </Card>
        )}
      </div>
    </div>
  );
}
