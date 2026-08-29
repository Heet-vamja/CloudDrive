import { FormEvent, useEffect, useState } from "react";

import { api, ApiError } from "../../api/client";
import { Folder } from "../../api/types";

export function FolderBrowser() {
  const [stack, setStack] = useState<Folder[]>([]); // breadcrumb trail; empty = root
  const [children, setChildren] = useState<Folder[]>([]);
  const [newFolderName, setNewFolderName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const currentFolder = stack.at(-1) ?? null;

  async function refresh() {
    setLoading(true);
    try {
      const params = currentFolder ? `?parent_id=${currentFolder.id}` : "";
      const folders = await api.get<Folder[]>(`/folders${params}`);
      setChildren(folders);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "failed to load folders");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentFolder?.id]);

  async function handleCreate(e: FormEvent) {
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

  async function handleDelete(folder: Folder) {
    if (!confirm(`Delete "${folder.name}" and everything inside it?`)) return;
    try {
      await api.delete(`/folders/${folder.id}`);
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "failed to delete folder");
    }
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

      <form onSubmit={handleCreate} style={{ marginBottom: "1rem" }}>
        <input
          placeholder="New folder name"
          value={newFolderName}
          onChange={(e) => setNewFolderName(e.target.value)}
        />
        <button type="submit">Create folder</button>
      </form>

      {error && <p style={{ color: "crimson" }}>{error}</p>}
      {loading ? (
        <p>Loading...</p>
      ) : (
        <ul>
          {children.map((folder) => (
            <li key={folder.id}>
              <button onClick={() => setStack([...stack, folder])}>{folder.name}</button>{" "}
              <button onClick={() => handleDelete(folder)}>Delete</button>
            </li>
          ))}
          {children.length === 0 && <li>No folders here yet.</li>}
        </ul>
      )}
    </div>
  );
}
