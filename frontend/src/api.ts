// Same-origin by default: Vite proxies /api to the backend on localhost and
// through Tailscale Serve. Set VITE_API_URL only if the UI is hosted apart
// from the backend.
export const API_BASE_URL = import.meta.env.VITE_API_URL || '/api';

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  });
  if (!response.ok) {
    const message = await response.text().catch(() => '');
    throw new Error(message || `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export const json = (body: unknown): RequestInit => ({
  method: 'POST',
  body: JSON.stringify(body),
});
