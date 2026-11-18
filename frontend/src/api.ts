import { storage } from "@/src/utils/storage";

const BASE = `${process.env.EXPO_PUBLIC_BACKEND_URL}/api`;
export const TOKEN_KEY = "hf_token";

async function authHeaders(): Promise<Record<string, string>> {
  const token = await storage.secureGet(TOKEN_KEY, "");
  const h: Record<string, string> = { "Content-Type": "application/json" };
  if (token) h.Authorization = `Bearer ${token}`;
  return h;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

// Set by the auth provider. A sign-in that has expired (14 days) or been ended
// by a password change used to leave every screen failing in silence - and
// a workout looking saved when it was not - with the app still open.
let onSignedOut: (() => void) | null = null;
export function setSignedOutHandler(fn: (() => void) | null) {
  onSignedOut = fn;
}

async function handle(res: Response) {
  if (res.status === 401 && onSignedOut && (await storage.secureGet(TOKEN_KEY, ""))) {
    onSignedOut();
  }
  const text = await res.text();
  let data: any = {};
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      throw new ApiError(
        res.status,
        "Can't reach the HYPERFIT360 server. Please close and reopen the app from the latest link, then try again."
      );
    }
  }
  if (!res.ok) {
    throw new ApiError(res.status, data?.detail || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  async get(path: string) {
    const res = await fetch(`${BASE}${path}`, { headers: await authHeaders() });
    return handle(res);
  },
  async post(path: string, body?: any) {
    const res = await fetch(`${BASE}${path}`, {
      method: "POST",
      headers: await authHeaders(),
      body: body ? JSON.stringify(body) : undefined,
    });
    return handle(res);
  },
  async patch(path: string, body?: any) {
    const res = await fetch(`${BASE}${path}`, {
      method: "PATCH",
      headers: await authHeaders(),
      body: body ? JSON.stringify(body) : undefined,
    });
    return handle(res);
  },
  async put(path: string, body?: any) {
    const res = await fetch(`${BASE}${path}`, {
      method: "PUT",
      headers: await authHeaders(),
      body: body ? JSON.stringify(body) : undefined,
    });
    return handle(res);
  },
  // DELETE carries a body for account deletion, which needs a typed confirmation
  // and a password. Omitted entirely when there is nothing to send.
  async del(path: string, body?: any) {
    const res = await fetch(`${BASE}${path}`, {
      method: "DELETE",
      headers: await authHeaders(),
      body: body ? JSON.stringify(body) : undefined,
    });
    return handle(res);
  },
};
