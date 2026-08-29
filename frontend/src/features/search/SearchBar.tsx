import { Download, File as FileIcon, Search, X } from "lucide-react";
import { FormEvent, useState } from "react";

import { api, ApiError } from "../../api/client";
import { downloadFile } from "../../api/download";
import { FileItem } from "../../api/types";

export function SearchBar() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<FileItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState(false);

  async function handleSearch(e: FormEvent) {
    e.preventDefault();
    if (!query.trim()) {
      setResults(null);
      setOpen(false);
      return;
    }
    setError(null);
    try {
      const files = await api.get<FileItem[]>(`/search/files?q=${encodeURIComponent(query.trim())}`);
      setResults(files);
      setOpen(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "search failed");
      setOpen(true);
    }
  }

  function clear() {
    setQuery("");
    setResults(null);
    setOpen(false);
  }

  return (
    <div className="relative w-full max-w-md">
      <form onSubmit={handleSearch}>
        <div className="relative">
          <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search files..."
            className="w-full rounded-lg border border-slate-200 bg-slate-50 py-2 pl-9 pr-8 text-sm text-slate-800 placeholder:text-slate-400 focus:border-brand-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-100"
          />
          {query && (
            <button type="button" onClick={clear} className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-300 hover:text-slate-500">
              <X size={15} />
            </button>
          )}
        </div>
      </form>

      {open && (
        <div className="absolute left-0 right-0 top-full z-20 mt-1.5 max-h-80 overflow-y-auto rounded-lg border border-slate-200 bg-white shadow-lg">
          {error && <p className="px-3 py-2 text-sm text-red-600">{error}</p>}
          {results && results.length === 0 && !error && <p className="px-3 py-3 text-sm text-slate-400">No matches for "{query}"</p>}
          {results && results.length > 0 && (
            <ul className="divide-y divide-slate-100">
              {results.map((f) => (
                <li key={f.id} className="flex items-center gap-2 px-3 py-2 text-sm hover:bg-slate-50">
                  <FileIcon size={15} className="shrink-0 text-slate-400" />
                  <span className="flex-1 truncate text-slate-700">{f.name}</span>
                  <button onClick={() => downloadFile(f.id, f.name)} className="text-slate-400 hover:text-brand-600">
                    <Download size={15} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
