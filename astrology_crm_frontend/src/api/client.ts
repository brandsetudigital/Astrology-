import type { TokenResponse } from "../types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";

const STORAGE_KEYS = {
  access: "oib_astro_access_token",
  refresh: "oib_astro_refresh_token",
  user: "oib_astro_staff_user",
};

export class ApiError extends Error {
  status: number;
  code: string;
  details: Record<string, any> | undefined;

  constructor(status: number, message: string, code = "API_ERROR", details?: Record<string, any>) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function getStoredTokens() {
  return {
    accessToken: localStorage.getItem(STORAGE_KEYS.access),
    refreshToken: localStorage.getItem(STORAGE_KEYS.refresh),
  };
}

export function setStoredSession(tokenResp: TokenResponse) {
  localStorage.setItem(STORAGE_KEYS.access, tokenResp.access_token);
  localStorage.setItem(STORAGE_KEYS.refresh, tokenResp.refresh_token);
  localStorage.setItem(STORAGE_KEYS.user, JSON.stringify(tokenResp.user));
}

export function clearStoredSession() {
  localStorage.removeItem(STORAGE_KEYS.access);
  localStorage.removeItem(STORAGE_KEYS.refresh);
  localStorage.removeItem(STORAGE_KEYS.user);
}

let refreshPromise: Promise<string | null> | null = null;

async function tryRefreshAccessToken(): Promise<string | null> {
  const { refreshToken } = getStoredTokens();
  if (!refreshToken) return null;
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!res.ok) {
          clearStoredSession();
          return null;
        }
        const data = (await res.json()) as TokenResponse;
        setStoredSession(data);
        return data.access_token;
      } catch {
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

async function parseError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    if (body?.error) {
      return new ApiError(
        res.status,
        body.error.message || `HTTP ${res.status}`,
        body.error.code || "HTTP_ERROR",
        body.error.details
      );
    }
    if (body?.detail) {
      const msg = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      return new ApiError(res.status, msg, "VALIDATION_ERROR");
    }
  } catch {
    // ignore JSON parse errors
  }
  return new ApiError(res.status, `Request failed with HTTP ${res.status}`, "HTTP_ERROR");
}

export async function apiRequest<T>(
  path: string,
  options: {
    method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
    body?: unknown;
    formData?: FormData;
    auth?: boolean;
  } = {}
): Promise<T> {
  const { method = "GET", body, formData, auth = true } = options;
  const headers: Record<string, string> = {};
  if (auth) {
    const { accessToken } = getStoredTokens();
    if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;
  }
  let fetchBody: BodyInit | undefined;
  if (formData) {
    fetchBody = formData;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    fetchBody = JSON.stringify(body);
  }

  const url = path.startsWith("http") ? path : `${API_BASE}/api/v1${path.startsWith("/") ? path : `/${path}`}`;
  let res = await fetch(url, { method, headers, body: fetchBody });

  if (res.status === 401 && auth && !path.includes("/auth/login") && !path.includes("/auth/refresh")) {
    const freshToken = await tryRefreshAccessToken();
    if (freshToken) {
      headers["Authorization"] = `Bearer ${freshToken}`;
      res = await fetch(url, { method, headers, body: fetchBody });
    }
  }

  if (!res.ok) {
    throw await parseError(res);
  }
  return (await res.json()) as T;
}

export async function downloadAuthorizedUrl(path: string, fallbackFilename: string): Promise<{ blob: Blob; filename: string }> {
  const { accessToken } = getStoredTokens();
  const url = path.startsWith("http") ? path : `${API_BASE}/api/v1${path.startsWith("/") ? path : `/${path}`}`;
  const headers: Record<string, string> = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;
  let res = await fetch(url, { headers });
  if (res.status === 401) {
    const fresh = await tryRefreshAccessToken();
    if (fresh) {
      headers["Authorization"] = `Bearer ${fresh}`;
      res = await fetch(url, { headers });
    }
  }
  if (!res.ok) throw await parseError(res);
  const disp = res.headers.get("Content-Disposition") || "";
  const m = disp.match(/filename="?([^"]+)"?/i);
  const filename = m?.[1] || fallbackFilename;
  return { blob: await res.blob(), filename };
}

export async function downloadAuthorizedPdf(reportId: string): Promise<{ blob: Blob; filename: string }> {
  return downloadAuthorizedUrl(`/reports/${reportId}/download`, `kundli-report-${reportId}.pdf`);
}

export async function postDownloadPdf(
  path: string,
  body: unknown,
  fallbackFilename: string
): Promise<{ blob: Blob; filename: string }> {
  const { accessToken } = getStoredTokens();
  const url = path.startsWith("http") ? path : `${API_BASE}/api/v1${path.startsWith("/") ? path : `/${path}`}`;
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;
  let res = await fetch(url, { method: "POST", headers, body: JSON.stringify(body) });
  if (res.status === 401) {
    const fresh = await tryRefreshAccessToken();
    if (fresh) {
      headers["Authorization"] = `Bearer ${fresh}`;
      res = await fetch(url, { method: "POST", headers, body: JSON.stringify(body) });
    }
  }
  if (!res.ok) throw await parseError(res);
  const disp = res.headers.get("Content-Disposition") || "";
  const m = disp.match(/filename="?([^"]+)"?/i);
  return { blob: await res.blob(), filename: m?.[1] || fallbackFilename };
}
