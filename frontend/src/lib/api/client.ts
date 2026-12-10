import { z } from "zod";

import { tokenPairSchema } from "@/lib/schemas/auth";
import { useAuthStore } from "@/lib/stores/auth-store";

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const errorEnvelopeSchema = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    request_id: z.string().optional(),
  }),
});

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;

  constructor(message: string, options: { status: number; code: string; requestId?: string }) {
    super(message);
    this.name = "ApiError";
    this.status = options.status;
    this.code = options.code;
    this.requestId = options.requestId;
  }
}

export type ApiRequestInit = Omit<RequestInit, "body"> & {
  body?: unknown;
  token?: string | null;
};

let refreshInFlight: Promise<string | null> | null = null;

/** The persisted store hydrates after the first render; never call the API before that. */
async function waitForAuthHydration(): Promise<void> {
  if (typeof window === "undefined" || useAuthStore.persist.hasHydrated()) return;
  await new Promise<void>((resolve) => {
    const unsubscribe = useAuthStore.persist.onFinishHydration(() => {
      unsubscribe();
      resolve();
    });
  });
}

async function performRefresh(): Promise<string | null> {
  const { refreshToken, setTokens, clearSession } = useAuthStore.getState();
  if (!refreshToken) return null;
  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (!response.ok) {
      clearSession();
      return null;
    }
    const tokens = tokenPairSchema.parse(await response.json());
    setTokens({ accessToken: tokens.access_token, refreshToken: tokens.refresh_token });
    return tokens.access_token;
  } catch {
    clearSession();
    return null;
  }
}

/** Single-flight: concurrent 401s share one refresh (rotation would kill the others). */
function refreshAccessToken(): Promise<string | null> {
  refreshInFlight ??= performRefresh().finally(() => {
    refreshInFlight = null;
  });
  return refreshInFlight;
}

function sendRequest(path: string, init: ApiRequestInit): Promise<Response> {
  const { body, token, headers, ...rest } = init;
  const isFormData = body instanceof FormData;
  return fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: {
      Accept: "application/json",
      ...(body !== undefined && !isFormData ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...headers,
    },
    body: body === undefined ? undefined : isFormData ? body : JSON.stringify(body),
  });
}

async function authorizedFetch(path: string, init: ApiRequestInit): Promise<Response> {
  await waitForAuthHydration();
  // Resolve the token at request time: render-time snapshots can predate hydration.
  const token = init.token ?? useAuthStore.getState().accessToken;
  let response = await sendRequest(path, { ...init, token });
  if (response.status === 401 && token) {
    const refreshedToken = await refreshAccessToken();
    if (refreshedToken) {
      response = await sendRequest(path, { ...init, token: refreshedToken });
    }
  }
  return response;
}

async function parseResponse<T>(response: Response, schema: z.ZodType<T>): Promise<T> {
  if (!response.ok) {
    let code = `http_${response.status}`;
    let message = response.statusText || "Request failed";
    let requestId: string | undefined;
    try {
      const parsed = errorEnvelopeSchema.parse(await response.json());
      code = parsed.error.code;
      message = parsed.error.message;
      requestId = parsed.error.request_id;
    } catch {
      // Non-JSON error body: keep the status-derived defaults.
    }
    throw new ApiError(message, { status: response.status, code, requestId });
  }
  if (response.status === 204) {
    return schema.parse(undefined);
  }
  return schema.parse(await response.json());
}

/** Typed JSON fetch: auth + refresh-on-401 + error envelope + Zod validation. */
export async function apiFetch<T>(
  path: string,
  schema: z.ZodType<T>,
  init: ApiRequestInit = {},
): Promise<T> {
  return parseResponse(await authorizedFetch(path, init), schema);
}

/** Multipart variant (FormData body; the browser sets the boundary). */
export async function apiUpload<T>(
  path: string,
  formData: FormData,
  schema: z.ZodType<T>,
  init: Omit<ApiRequestInit, "body"> = {},
): Promise<T> {
  return parseResponse(
    await authorizedFetch(path, { ...init, method: "POST", body: formData }),
    schema,
  );
}
