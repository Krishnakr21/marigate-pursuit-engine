export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export interface Session {
  token: string;
  name: string;
  email: string;
  role: string;
}

const SESSION_KEY = "marigate_session";

/** Fired after a call that may have changed data, so the sidebar can refresh its count. */
export const DATA_CHANGED = "marigate:data-changed";

export function getSession(): Session | null {
  if (typeof window === "undefined") return null;
  try {
    const session = JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
    return session?.token ? session : null;
  } catch {
    return null;
  }
}

/** Roles the API lets approve or reject a draft. */
export function canReview(session: Session | null): boolean {
  return !!session && ["ADMIN", "SALES_MANAGER", "REVIEWER"].includes(session.role);
}

export async function signIn(email: string, password: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!response.ok) throw new Error(await errorMessage(response));
  const data = await response.json();
  const session: Session = { token: data.access_token, name: data.full_name, email: data.email, role: data.role };
  localStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

/** Forget the session and show the login page, coming back here after signing in again. */
export function signOut(returnTo?: string): void {
  localStorage.removeItem(SESSION_KEY);
  window.location.assign(returnTo ? `/login?next=${encodeURIComponent(returnTo)}` : "/login");
}

async function errorMessage(response: Response): Promise<string> {
  const body = await response.json().catch(() => null);
  if (typeof body?.detail === "string") return body.detail;
  if (Array.isArray(body?.detail)) {
    // FastAPI lists every field it refused, each with the path to it
    const fields = body.detail.map((item: any) => String(item.loc?.at(-1) ?? "").replace(/_/g, " "));
    return `Check what you entered for: ${fields.join(", ")}.`;
  }
  return `The request failed (${response.status}).`;
}

/** Every call to the API goes through here: it adds the token and turns failures into errors. */
async function request(endpoint: string, options: RequestInit = {}): Promise<Response> {
  const session = getSession();
  const headers = new Headers(options.headers);
  if (session) headers.set("Authorization", `Bearer ${session.token}`);
  if (typeof options.body === "string") headers.set("Content-Type", "application/json");

  const response = await fetch(`${API_BASE_URL}${endpoint}`, { ...options, headers });
  if (response.status === 401) {
    signOut(window.location.pathname);
    throw new Error("Your session has ended. Sign in again.");
  }
  if (!response.ok) throw new Error(await errorMessage(response));
  return response;
}

export async function fetchApi(endpoint: string, options: RequestInit = {}) {
  const response = await request(endpoint, options);
  if ((options.method || "GET") !== "GET") window.dispatchEvent(new Event(DATA_CHANGED));
  return response.json();
}

export async function uploadFile(endpoint: string, file: File) {
  const body = new FormData();
  body.append("file", file);
  return fetchApi(endpoint, { method: "POST", body });
}

/** Downloads through fetch because a plain link cannot carry the sign-in token. */
export async function downloadFile(endpoint: string, filename: string): Promise<void> {
  const url = URL.createObjectURL(await (await request(endpoint)).blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

/** Calls onEvent for each server-sent event until the server closes the stream. */
export async function streamApi<T>(
  endpoint: string,
  options: RequestInit,
  onEvent: (event: T) => void
): Promise<void> {
  const response = await request(endpoint, options);
  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) {
      window.dispatchEvent(new Event(DATA_CHANGED));
      return;
    }
    buffer += decoder.decode(value, { stream: true });
    const messages = buffer.split("\n\n");
    buffer = messages.pop() || "";
    for (const message of messages) {
      if (message.startsWith("data: ")) onEvent(JSON.parse(message.slice(6)));
    }
  }
}
