import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Me } from "../types/api";

interface SessionState {
  token: string | null;
  me: Me | null;
  setToken: (t: string) => void;
  setMe: (m: Me | null) => void;
  logout: () => void;
}

export const useSession = create<SessionState>()(
  persist(
    (set) => ({
      token: null,
      me: null,
      setToken: (token) => set({ token }),
      setMe: (me) => set({ me }),
      logout: () => set({ token: null, me: null }),
    }),
    { name: "adq-session", partialize: (s) => ({ token: s.token }) },
  ),
);

/** Captura ?token= que deja el callback de Google y lo borra de la URL de inmediato. */
export function captureTokenFromUrl(): boolean {
  const url = new URL(window.location.href);
  const token = url.searchParams.get("token");
  if (!token) return false;
  useSession.getState().setToken(token);
  url.searchParams.delete("token");
  url.searchParams.delete("name");
  window.history.replaceState({}, "", url.pathname + url.search + url.hash);
  return true;
}
