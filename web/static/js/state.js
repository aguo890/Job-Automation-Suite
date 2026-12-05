// URL-persisted route state (#/page?k=v) + localStorage prefs.
// Mirrors the Streamlit dashboard precedence: URL, then persisted, then default.

export function parseHash() {
  const raw = location.hash.replace(/^#\/?/, '');
  const [path, query = ''] = raw.split('?');
  return { page: path || 'dashboard', params: new URLSearchParams(query) };
}

export function setParams(patch, { replace = true } = {}) {
  const { page, params } = parseHash();
  for (const [k, v] of Object.entries(patch)) (v == null || v === '') ? params.delete(k) : params.set(k, v);
  const q = params.toString();
  const hash = `#/${page}${q ? '?' + q : ''}`;
  replace ? history.replaceState(null, '', hash) : (location.hash = hash);
}

export function navigate(page, params = {}) {
  const p = new URLSearchParams(params);
  const q = p.toString();
  location.hash = `#/${page}${q ? '?' + q : ''}`;
}

const PREFS_KEY = 'jobsuite.prefs';
export const prefs = {
  all() { try { return JSON.parse(localStorage.getItem(PREFS_KEY) || '{}'); } catch { return {}; } },
  get(k, d) { const v = prefs.all()[k]; return v === undefined ? d : v; },
  set(k, v) { const a = prefs.all(); a[k] = v; localStorage.setItem(PREFS_KEY, JSON.stringify(a)); },
};
