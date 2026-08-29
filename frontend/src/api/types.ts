export interface User {
  id: string;
  email: string;
}

export interface AccessTokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Folder {
  id: string;
  owner_id: string;
  parent_id: string | null;
  name: string;
  path: string;
  depth: number;
  created_at: string;
}

export interface FileItem {
  id: string;
  owner_id: string;
  folder_id: string | null;
  name: string;
  size_bytes: number;
  mime_type: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ShareLink {
  id: string;
  token: string;
  resource_type: "file" | "folder";
  resource_id: string;
  role: "viewer" | "editor";
  expires_at: string | null;
  revoked_at: string | null;
  created_at: string;
}
