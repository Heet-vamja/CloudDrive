import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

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

  if (!token) return <p>Invalid share link.</p>;
  if (error) return <p style={{ color: "crimson" }}>{error}</p>;
  if (!resource) return <p>Loading...</p>;

  if (resource.resource_type === "file" && resource.file) {
    const file = resource.file;
    return (
      <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem" }}>
        <h1>{file.name}</h1>
        <p>
          {(file.size_bytes / 1024).toFixed(1)} KB &middot; {resource.role}
        </p>
        <button onClick={() => downloadSharedFile(token, file.id, file.name)}>Download</button>
      </main>
    );
  }

  return (
    <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem" }}>
      <h1>{resource.folder?.name ?? "Shared folder"}</h1>
      <p>Access level: {resource.role}</p>

      <nav>
        <button onClick={() => setFolderStack([])}>Root</button>
        {folderStack.map((f, i) => (
          <span key={f.id}>
            {" / "}
            <button onClick={() => setFolderStack(folderStack.slice(0, i + 1))}>{f.name}</button>
          </span>
        ))}
      </nav>

      <h3>Folders</h3>
      <ul>
        {resource.subfolders.map((f) => (
          <li key={f.id}>
            <button onClick={() => setFolderStack([...folderStack, f])}>{f.name}</button>
          </li>
        ))}
        {resource.subfolders.length === 0 && <li>None</li>}
      </ul>

      <h3>Files</h3>
      <ul>
        {resource.files.map((f) => (
          <li key={f.id}>
            {f.name} ({(f.size_bytes / 1024).toFixed(1)} KB){" "}
            <button onClick={() => downloadSharedFile(token, f.id, f.name)}>Download</button>
          </li>
        ))}
        {resource.files.length === 0 && <li>None</li>}
      </ul>
    </main>
  );
}
