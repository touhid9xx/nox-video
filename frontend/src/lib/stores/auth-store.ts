import { create } from "zustand";

/** UI state only: server data belongs in TanStack Query, never here. */
export type AuthUser = {
  id: string;
  email: string;
  role: "admin" | "operator" | "viewer";
};

type AuthState = {
  accessToken: string | null;
  user: AuthUser | null;
  setSession: (session: { accessToken: string; user: AuthUser }) => void;
  clearSession: () => void;
};

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  setSession: ({ accessToken, user }) => set({ accessToken, user }),
  clearSession: () => set({ accessToken: null, user: null }),
}));
