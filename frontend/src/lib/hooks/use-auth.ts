"use client";

import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { toast } from "sonner";

import { loginRequest, logoutRequest, registerRequest } from "@/lib/api/auth";
import type { LoginValues, RegisterValues } from "@/lib/schemas/auth";
import { useAuthStore } from "@/lib/stores/auth-store";

const SESSION_COOKIE = "vsr_session";
const SESSION_MAX_AGE_SECONDS = 60 * 60 * 24 * 7;

/** Presence cookie for the proxy redirect only; the API still enforces the bearer token. */
export function setSessionCookie(): void {
  document.cookie = `${SESSION_COOKIE}=1; path=/; max-age=${SESSION_MAX_AGE_SECONDS}; samesite=lax`;
}

export function clearSessionCookie(): void {
  document.cookie = `${SESSION_COOKIE}=; path=/; max-age=0; samesite=lax`;
}

export function useLogin() {
  const router = useRouter();
  const setSession = useAuthStore((state) => state.setSession);
  return useMutation({
    mutationFn: loginRequest,
    onSuccess: (tokens) => {
      setSession({ accessToken: tokens.access_token, refreshToken: tokens.refresh_token });
      setSessionCookie();
      toast.success("Welcome back");
      router.push("/dashboard");
      router.refresh();
    },
  });
}

export function useRegister() {
  const router = useRouter();
  return useMutation({
    mutationFn: registerRequest,
    onSuccess: (user) => {
      toast.success(`Account created for ${user.email}`);
      router.push("/login");
    },
  });
}

export function useLogout() {
  const router = useRouter();
  const refreshToken = useAuthStore((state) => state.refreshToken);
  const clearSession = useAuthStore((state) => state.clearSession);
  return useMutation({
    mutationFn: async () => {
      if (!refreshToken) return;
      try {
        await logoutRequest(refreshToken);
      } catch {
        // Local logout still proceeds if the backend token was already invalid.
      }
    },
    onSettled: () => {
      clearSession();
      clearSessionCookie();
      toast.success("Signed out");
      router.push("/login");
      router.refresh();
    },
  });
}

export type { LoginValues, RegisterValues };
