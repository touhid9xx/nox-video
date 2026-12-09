import { z } from "zod";

import { apiFetch } from "@/lib/api/client";
import {
  tokenPairSchema,
  userSchema,
  type LoginValues,
  type RegisterValues,
} from "@/lib/schemas/auth";

export function loginRequest(values: LoginValues) {
  return apiFetch("/api/v1/auth/login", tokenPairSchema, {
    method: "POST",
    body: values,
  });
}

export function registerRequest(values: RegisterValues) {
  return apiFetch("/api/v1/auth/register", userSchema, {
    method: "POST",
    body: values,
  });
}

export function logoutRequest(refreshToken: string): Promise<void> {
  return apiFetch("/api/v1/auth/logout", z.void(), {
    method: "POST",
    body: { refresh_token: refreshToken },
  });
}

export function meRequest(accessToken: string) {
  return apiFetch("/api/v1/auth/me", userSchema, { token: accessToken });
}
