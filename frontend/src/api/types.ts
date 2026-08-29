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
