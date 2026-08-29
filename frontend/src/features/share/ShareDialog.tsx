import { Check, Copy, Link2 } from "lucide-react";
import { useState } from "react";

import { api, ApiError } from "../../api/client";
import { ShareLink } from "../../api/types";
import { Alert, Button, Input, Modal } from "../../components/ui";

interface ShareDialogProps {
  resourceType: "file" | "folder";
  resourceId: string;
  resourceName: string;
  onClose: () => void;
}

export function ShareDialog({ resourceType, resourceId, resourceName, onClose }: ShareDialogProps) {
  const [role, setRole] = useState<"viewer" | "editor">("viewer");
  const [expiresInDays, setExpiresInDays] = useState<string>("");
  const [link, setLink] = useState<ShareLink | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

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

  function copyLink() {
    if (!shareUrl) return;
    navigator.clipboard.writeText(shareUrl).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  }

  return (
    <Modal onClose={onClose}>
      <div className="mb-4 flex items-center gap-2">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
          <Link2 size={18} />
        </div>
        <div>
          <h2 className="text-sm font-semibold text-slate-900">Share "{resourceName}"</h2>
          <p className="text-xs text-slate-500">Anyone with the link can access it</p>
        </div>
      </div>

      {!link ? (
        <div className="space-y-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">Access level</label>
            <div className="grid grid-cols-2 gap-2">
              {(["viewer", "editor"] as const).map((r) => (
                <button
                  key={r}
                  onClick={() => setRole(r)}
                  className={`rounded-lg border px-3 py-2 text-left text-sm transition-colors ${
                    role === r ? "border-brand-500 bg-brand-50 text-brand-700" : "border-slate-200 text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  <div className="font-medium capitalize">{r}</div>
                  <div className="text-xs text-slate-400">{r === "viewer" ? "Can view & download" : "Can also delete"}</div>
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">Expires in (days)</label>
            <Input
              type="number"
              min={1}
              placeholder="Never"
              value={expiresInDays}
              onChange={(e) => setExpiresInDays(e.target.value)}
            />
          </div>

          {error && <Alert>{error}</Alert>}

          <div className="flex justify-end gap-2 pt-1">
            <Button variant="ghost" onClick={onClose}>
              Cancel
            </Button>
            <Button variant="primary" onClick={handleCreate}>
              Create link
            </Button>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          <p className="text-xs text-slate-500">
            <span className="font-medium capitalize text-slate-700">{link.role}</span> access
            {link.expires_at ? ` · expires ${new Date(link.expires_at).toLocaleDateString()}` : " · no expiry"}
          </p>
          <div className="flex gap-2">
            <Input readOnly value={shareUrl ?? ""} onFocus={(e) => e.target.select()} />
            <Button variant="secondary" onClick={copyLink} icon={copied ? <Check size={15} /> : <Copy size={15} />}>
              {copied ? "Copied" : "Copy"}
            </Button>
          </div>
          <div className="flex justify-end pt-1">
            <Button variant="primary" onClick={onClose}>
              Done
            </Button>
          </div>
        </div>
      )}
    </Modal>
  );
}
