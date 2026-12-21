export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) msg = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  const url = `${API_BASE}${path}`;
  try {
    return await fetch(url, init);
  } catch (err) {
    const target = API_BASE || (typeof window !== "undefined" ? window.location.origin : "the API server");
    const reason = err instanceof Error ? err.message : String(err);
    throw new Error(
      `Cannot reach backend API at ${target} (${reason}). Make sure the MedData360 server is running and NEXT_PUBLIC_API_URL is configured.`
    );
  }
}

export async function apiGet<T>(path: string): Promise<T> {
  const res = await apiFetch(path, { cache: "no-store" });
  return handleResponse<T>(res);
}

export async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  const res = await apiFetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  return handleResponse<T>(res);
}

export async function apiDelete<T>(path: string): Promise<T> {
  const res = await apiFetch(path, { method: "DELETE" });
  return handleResponse<T>(res);
}

export async function apiUpload<T>(path: string, formData: FormData): Promise<T> {
  const res = await apiFetch(path, {
    method: "POST",
    body: formData,
  });
  return handleResponse<T>(res);
}
