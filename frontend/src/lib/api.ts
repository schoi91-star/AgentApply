// Thin fetch wrapper. Relies on the Vite dev proxy for /api in development.

export class ApiError extends Error {
  status: number;
  payload: unknown;
  constructor(status: number, message: string, payload: unknown) {
    super(message);
    this.status = status;
    this.payload = payload;
  }
}

async function request<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init.body && !(init.body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
      ...(init.headers ?? {}),
    },
  });
  const contentType = res.headers.get("content-type") ?? "";
  const isJson = contentType.includes("application/json");
  const body = isJson ? await res.json().catch(() => null) : await res.text();
  if (!res.ok) {
    const msg =
      (isJson && body && typeof body === "object" && "detail" in body
        ? String((body as { detail: unknown }).detail)
        : null) || `Request failed: ${res.status}`;
    throw new ApiError(res.status, msg, body);
  }
  return body as T;
}

export const api = {
  get: <T>(path: string) => request<T>(path, { method: "GET" }),
  post: <T>(path: string, data?: unknown) =>
    request<T>(path, {
      method: "POST",
      body: data === undefined ? undefined : JSON.stringify(data),
    }),
  patch: <T>(path: string, data?: unknown) =>
    request<T>(path, {
      method: "PATCH",
      body: data === undefined ? undefined : JSON.stringify(data),
    }),
  upload: <T>(path: string, form: FormData) =>
    request<T>(path, { method: "POST", body: form }),
  /** POST that returns a file. Saves via a click on an object URL. */
  async download(path: string, data: unknown, fallbackName: string) {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      let msg = `Download failed: ${res.status}`;
      try {
        const payload = await res.json();
        if (payload && typeof payload === "object" && "detail" in payload) {
          msg = String((payload as { detail: unknown }).detail);
        }
      } catch {
        /* ignore */
      }
      throw new ApiError(res.status, msg, null);
    }
    const blob = await res.blob();
    const cd = res.headers.get("content-disposition") || "";
    // Prefer RFC 5987 filename* (supports non-ASCII) when present; fall back
    // to the ASCII-only `filename=` form.
    let filename = fallbackName;
    const utf8 = cd.match(/filename\*\s*=\s*UTF-8''([^;]+)/i);
    if (utf8?.[1]) {
      try {
        filename = decodeURIComponent(utf8[1]);
      } catch {
        /* malformed percent-encoding — fall through to ASCII form */
      }
    }
    if (filename === fallbackName) {
      const ascii = cd.match(/filename\s*=\s*"?([^";]+)"?/i);
      if (ascii?.[1]) filename = ascii[1];
    }

    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
};

export type HealthResponse = {
  status: string;
  anthropic_configured: boolean;
  supabase_configured: boolean;
};
