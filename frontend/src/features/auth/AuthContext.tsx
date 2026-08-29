import { createContext, ReactNode, useContext, useEffect, useState } from "react";

import { api, setAccessToken, tryRefresh } from "../../api/client";
import { AccessTokenResponse, User } from "../../api/types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // on load, try to silently refresh using the httpOnly cookie from a prior session
    tryRefresh()
      .then((ok) => {
        if (ok) return api.get<User>("/auth/me").then(setUser);
      })
      .finally(() => setLoading(false));
  }, []);

  function applySession(data: AccessTokenResponse) {
    setAccessToken(data.access_token);
    setUser(data.user);
  }

  async function login(email: string, password: string) {
    const data = await api.post<AccessTokenResponse>("/auth/login", { email, password });
    applySession(data);
  }

  async function register(email: string, password: string) {
    const data = await api.post<AccessTokenResponse>("/auth/register", { email, password });
    applySession(data);
  }

  async function logout() {
    await api.post("/auth/logout").catch(() => undefined);
    setAccessToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>{children}</AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
