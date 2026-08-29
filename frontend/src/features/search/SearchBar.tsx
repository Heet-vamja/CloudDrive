import { FormEvent, useState } from "react";

import { api, ApiError } from "../../api/client";
import { FileItem } from "../../api/types";
import { downloadFile } from "../../api/download";

export function SearchBar() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<FileItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleSearch(e: FormEvent) {
    e.preventDefault();
    if (!query.trim()) {
      setResults(null);
      return;
    }
    setError(null);
    try {
      const files = await api.get<FileItem[]>(`/search/files?q=${encodeURIComponent(query.trim())}`);
      setResults(files);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "search failed");
    }
  }

  return (
    <div style={{ marginBottom: "1rem" }}>
      <form onSubmit={handleSearch}>
        <input placeholder="Search files..." value={query} onChange={(e) => setQuery(e.target.value)} />
        <button type="submit">Search</button>
      </form>
      {error && <p style={{ color: "crimson" }}>{error}</p>}
      {results && (
        <ul>
          {results.map((f) => (
            <li key={f.id}>
              {f.name} ({(f.size_bytes / 1024).toFixed(1)} KB){" "}
              <button onClick={() => downloadFile(f.id, f.name)}>Download</button>
            </li>
          ))}
          {results.length === 0 && <li>No matches.</li>}
        </ul>
      )}
    </div>
  );
}
