import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, tokenStore } from "./services/api";
import type { User } from "./types/api";

interface Ctx { user: User | null; loading: boolean; signIn: (token: string) => Promise<void>; signOut: () => void }
const AuthCtx = createContext<Ctx>({ user: null, loading: true, signIn: async () => {}, signOut: () => {} });
export const useAuth = () => useContext(AuthCtx);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const load = useCallback(async () => {
    if (!tokenStore.get()) { setUser(null); setLoading(false); return; }
    try { setUser(await api.me()); } catch { tokenStore.clear(); setUser(null); } finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); const h = () => setUser(null); window.addEventListener("auth:expired", h); return () => window.removeEventListener("auth:expired", h); }, [load]);
  const signIn = async (t: string) => { tokenStore.set(t); setLoading(true); await load(); };
  const signOut = () => { tokenStore.clear(); setUser(null); };
  return <AuthCtx.Provider value={{ user, loading, signIn, signOut }}>{children}</AuthCtx.Provider>;
}
