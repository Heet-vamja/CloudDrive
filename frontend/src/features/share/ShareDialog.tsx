import { useState } from "react";

import { api, ApiError } from "../../api/client";
import { ShareLink } from "../../api/types";

interface ShareDialogProps {
  resourceType: "file" | "folder";
  resourceId: string;
  onClose: () => void;
}

export function ShareDialog({ resourceType, resourceId, onClose }: ShareDialogProps) {
  const [role, setRole] = useState<"viewer" | "editor">("viewer");
  const [expiresInDays, setExpiresInDays] = useState<string>("");
  const [link, setLink] = useState<ShareLink | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleCreate() {
    setError(null);
    try {
      const expires_at = expiresInDays
        ? new Date(Date.now() + Number(expiresInDays) * 86400_000).toISOString()
        : null;
      const created = await api.post<ShareLink>("/share", {
        resource_type: resourceType,
        resource_id: resourceId,
        role,
        expires_at,
      });
      setLink(created);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "failed to create share link");
    }
  }

  const shareUrl = link ? `${window.location.origin}/share/${link.token}` : null;

  return (
    <div style={{ border: "1px solid #ccc", padding: "1rem", marginTop: "0.5rem" }}>
      <h3>Share {resourceType}</h3>
      {!link ? (
        <>
          <label>
            Role:{" "}
            <select value={role} onChange={(e) => setRole(e.target.value as "viewer" | "editor")}>
              <option value="viewer">Viewer (read-only)</option>
              <option value="editor">Editor (can delete)</option>
            </select>
          </label>
          <br />
          <label>
            Expires in (days, blank = never):{" "}
            <input
              type="number"
              min={1}
              value={expiresInDays}
              onChange={(e) => setExpiresInDays(e.target.value)}
              style={{ width: "4rem" }}
            />
          </label>
          <br />
          {error && <p style={{ color: "crimson" }}>{error}</p>}
          <button onClick={handleCreate}>Create link</button>{" "}
          <button onClick={onClose}>Cancel</button>
        </>
      ) : (
        <>
          <p>
            Share link ({link.role}
            {link.expires_at ? `, expires ${new Date(link.expires_at).toLocaleDateString()}` : ", no expiry"}):
          </p>
          <input readOnly value={shareUrl ?? ""} style={{ width: "100%" }} onFocus={(e) => e.target.select()} />
          <br />
          <button onClick={onClose}>Done</button>
        </>
      )}
    </div>
  );
}
