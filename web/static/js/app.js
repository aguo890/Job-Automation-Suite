// Boot + hash router. Each page module exports mount(ctx) and optional unmount().
import { api } from './api.js';
import * as ui from './ui.js';
import { parseHash, setParams, navigate, prefs } from './state.js';
import { createShell, NAV } from './shell.js';

const shell = createShell(document.getElementById('app'));
const pages = {
  dashboard: () => import('./pages/dashboard.js'),
  analytics: () => import('./pages/analytics.js'),
  config:    () => import('./pages/config.js'),
  scraper:   () => import('./pages/scraper.js'),
  cv:        () => import('./pages/cv.js'),
  import:    () => import('./pages/import.js'),
};

let current = null;
async function route() {
  const { page, params } = parseHash();
  const entry = NAV.some((n) => n.id === page) ? page : 'dashboard';
  if (entry !== page) { navigate('dashboard'); return; }
  if (current?.unmount) { try { current.unmount(); } catch (e) { console.error(e); } }
  shell.reset();
  shell.setActive(entry);
  document.title = `${NAV.find((n) => n.id === entry).label} · Job Hunter`;
  const mod = await pages[entry]();
  current = mod;
  const ctx = { api, ui, shell, params, setParams, navigate, prefs };
  try { await mod.mount(ctx); }
  catch (e) { console.error(e); shell.page.append(ui.h('.alert.error', `Page failed to load: ${e.message}`)); }
}

window.addEventListener('hashchange', route);
if (!location.hash) history.replaceState(null, '', '#/dashboard');
route();
