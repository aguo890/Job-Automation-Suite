// App shell: collapsible sidebar + header + inspector. Pages call shell.header()/shell.sidebar().
import { h, clear, icon, append } from './ui.js';
import { prefs } from './state.js';

export const NAV = [
  { id: 'dashboard', label: 'Dashboard',     ico: 'layout-dashboard' },
  { id: 'config',    label: 'Configuration', ico: 'settings' },
  { id: 'scraper',   label: 'Scraper',       ico: 'rocket' },
  { id: 'analytics', label: 'Analytics',     ico: 'chart-bar' },
  { id: 'cv',        label: 'CV Editor',     ico: 'file-pen' },
  { id: 'import',    label: 'Import Resume', ico: 'file-down' },
];

const FLIP_MS = 220;
const FLIP_EASE = 'cubic-bezier(0.2, 0, 0, 1)';

function motionOk() {
  return !matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function fillSlot(el, content) {
  clear(el);
  if (content == null || content === false) return;
  append(el, [content]);
}

function makeInspector(onClose) {
  const title = h('.inspector-title');
  const body = h('.inspector-body');
  const aside = h('aside.inspector', { role: 'complementary', 'aria-label': 'Score breakdown' },
    h('header.inspector-head', title, h('button.inspector-close', {
      type: 'button', 'aria-label': 'Close', on: { click: onClose },
    }, icon('x'))),
    body,
  );
  aside.inert = true;
  return { aside, title, body };
}

export function createShell(root) {
  const nav = h('nav.nav');
  const slot = h('.sidebar-slot');
  const foot = h('.sidebar-foot.xs.faint');
  const headerL = h('.left'), headerR = h('.right');
  const header = h('.page-header', headerL, headerR);
  const page = h('#page');
  const main = h('section.main', header, page);
  const panel = makeInspector(() => closeInspector());
  const toggle = h('button.nav-toggle', { type: 'button', on: { click: toggleNav } }, icon('panel-left'));

  const collapsed = Boolean(prefs.get('nav.collapsed', false));
  if (collapsed) root.classList.add('nav-collapsed');
  syncToggle(collapsed);

  root.append(
    h('aside.sidebar', h('.brand', h('.dot'), h('span.brand-name', 'Job Hunter'), toggle), nav, h('hr'), slot, foot),
    main,
    panel.aside,
  );

  let onInspectorClose = null;
  let inspectorAnim = null;
  let closeGen = 0;

  function flipMain(mutate) {
    if (!motionOk()) { mutate(); return; }
    const first = main.getBoundingClientRect();
    mutate();
    const last = main.getBoundingClientRect();
    const dx = first.left - last.left;
    if (Math.abs(dx) < 1) return;
    main.animate(
      [{ transform: `translateX(${dx}px)` }, { transform: 'none' }],
      { duration: FLIP_MS, easing: FLIP_EASE },
    );
  }

  function syncToggle(next) {
    const label = next ? 'Expand sidebar' : 'Collapse sidebar';
    toggle.title = label;
    toggle.setAttribute('aria-label', label);
    toggle.setAttribute('aria-expanded', String(!next));
  }

  function toggleNav() {
    const next = !root.classList.contains('nav-collapsed');
    flipMain(() => root.classList.toggle('nav-collapsed', next));
    prefs.set('nav.collapsed', next);
    syncToggle(next);
  }

  function renderNav(active) {
    clear(nav);
    for (const item of NAV) {
      const a = h('a', { href: `#/${item.id}`, title: item.label }, icon(item.ico), h('span.nav-label', item.label));
      if (item.id === active) a.classList.add('active');
      nav.append(a);
    }
  }

  function playInspector(from, to) {
    inspectorAnim?.cancel();
    inspectorAnim = panel.aside.animate(
      [{ transform: from }, { transform: to }],
      { duration: FLIP_MS, easing: FLIP_EASE, fill: 'forwards' },
    );
    return inspectorAnim;
  }

  function listenEsc(on) {
    document[on ? 'addEventListener' : 'removeEventListener']('keydown', onInspectorEsc);
  }

  function onInspectorEsc(e) {
    if (e.key === 'Escape') closeInspector();
  }

  function runCloseCb() {
    const cb = onInspectorClose;
    onInspectorClose = null;
    cb?.();
  }

  function finishClose() {
    root.classList.remove('inspector-open');
    inspectorAnim?.cancel();
    inspectorAnim = null;
    panel.aside.style.transform = '';
    panel.aside.inert = true;
  }

  function openInspector(title, body, onClose) {
    closeGen += 1;
    inspectorAnim?.cancel();
    inspectorAnim = null;
    panel.aside.style.transform = '';
    const wasOpen = root.classList.contains('inspector-open');
    fillSlot(panel.title, title);
    fillSlot(panel.body, body);
    onInspectorClose = onClose;
    panel.aside.inert = false;
    if (wasOpen) return;
    listenEsc(true);
    if (motionOk()) panel.aside.style.transform = 'translateX(100%)';
    root.classList.add('inspector-open');
    if (motionOk()) playInspector('translateX(100%)', 'none');
  }

  function closeInspector(quiet) {
    if (!root.classList.contains('inspector-open')) return;
    listenEsc(false);
    fillSlot(panel.title);
    fillSlot(panel.body);
    runCloseCb();
    const gen = ++closeGen;
    const done = () => { if (gen === closeGen) finishClose(); };
    if (quiet || !motionOk()) { done(); return; }
    playInspector('none', 'translateX(100%)').finished.then(done).catch(done);
  }

  return {
    page,
    setActive: renderNav,
    /** Replace the page's sidebar block (status/settings only). */
    sidebar(...els) { clear(slot).append(...els.flat()); },
    foot(text) { foot.textContent = text; },
    /** Replace header left/right content. */
    header(left = [], right = []) { clear(headerL).append(...[left].flat()); clear(headerR).append(...[right].flat()); },
    reset() {
      closeInspector(true);
      clear(slot); clear(headerL); clear(headerR); clear(page);
      page.className = '';
    },
    inspector: {
      open: openInspector,
      close: () => closeInspector(),
      isOpen: () => root.classList.contains('inspector-open'),
    },
  };
}
