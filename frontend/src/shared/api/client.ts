import type { DemoUser } from '../types/contracts';

const API_BASE = '/api/v1';

export async function apiRequest<T>(
  path: string,
  user: DemoUser,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers || {});
  headers.set('Content-Type', 'application/json');
  headers.set('X-Demo-User-Id', user.id);
  headers.set('X-Demo-Role', user.role);
  headers.set('X-Demo-Name', user.full_name);

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const errData = await response.json();
      message = errData?.detail?.error?.message || errData?.error?.message || message;
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(message);
  }

  return response.json() as Promise<T>;
}
