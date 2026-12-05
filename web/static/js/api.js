// Fetch wrapper for /api/*. JSON in/out, throws ApiError with the server's detail on failure.
import { toast } from './ui.js';

export class ApiError extends Error {
  constructor(status, detail) { super(detail || `HTTP ${status}`); this.status = status; this.detail = detail; }
}

async function request(method, url, body, { silent = false } = {}) {
  const res = await fetch(url, {
    method,
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const isJson = (res.headers.get('content-type') || '').includes('application/json');
  const data = isJson ? await res.json() : await res.text();
  if (!res.ok) {
    const detail = isJson ? (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data)) : data;
    if (!silent) toast(`${method} ${url} — ${detail}`, 'error', 5000);
    throw new ApiError(res.status, detail);
  }
  return data;
}

export const api = {
  get: (url, opts) => request('GET', url, undefined, opts),
  post: (url, body, opts) => request('POST', url, body ?? {}, opts),
  put: (url, body, opts) => request('PUT', url, body, opts),
  patch: (url, body, opts) => request('PATCH', url, body, opts),
  del: (url, opts) => request('DELETE', url, undefined, opts),
};
