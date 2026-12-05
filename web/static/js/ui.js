// Tiny DOM + widget helpers. No framework; everything is plain elements.
import { icon, iconText } from './icons.js';
export { icon, iconText, titleNodes } from './icons.js';

/** h('div.cls#id', {attrs, on:{click}}, ...children) returns an HTMLElement */
export function h(tag, attrs = {}, ...children) {
  const parts = tag.split(/(?=[.#])/).filter(Boolean);
  const name = parts.length && !/^[.#]/.test(parts[0]) ? parts.shift() : 'div';
  const el = document.createElement(name);
  for (const part of parts) part[0] === '.' ? el.classList.add(part.slice(1)) : (el.id = part.slice(1));
  if (attrs instanceof Node || typeof attrs === 'string' || typeof attrs === 'number' || Array.isArray(attrs)) { children.unshift(attrs); attrs = {}; }
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === 'on') for (const [ev, fn] of Object.entries(v)) el.addEventListener(ev, fn);
    else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
    else if (k === 'dataset') Object.assign(el.dataset, v);
    else if (k === 'html') el.innerHTML = v;
    else if (k in el && k !== 'list' && typeof v !== 'string') el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  append(el, children);
  return el;
}
export function append(el, children) {
  for (const c of children.flat(Infinity)) {
    if (c == null || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}
export const clear = (el) => { while (el.firstChild) el.removeChild(el.firstChild); return el; };
export const qs = (sel, root = document) => root.querySelector(sel);

/** Button. variant: '' | 'primary' | 'danger' | 'ghost'; extra classes via cls */
export function button(label, { variant = '', cls = '', title, disabled = false, onClick } = {}) {
  return h(`button.btn${variant ? '.' + variant : ''}${cls ? '.' + cls.split(' ').join('.') : ''}`,
    { type: 'button', title, disabled, on: onClick ? { click: onClick } : undefined }, label);
}

/** Segmented control. options: [{value,label}]; onChange(value) */
export function segmented(options, value, onChange, { small = false } = {}) {
  const root = h(`.seg${small ? '.sm' : ''}`, { role: 'group' });
  const buttons = options.map((o) => h('button', {
    type: 'button',
    on: { click: () => { if (o.value === value) return; setValue(o.value); onChange(value); } },
  }, o.label));
  function setValue(next) {
    value = next;
    buttons.forEach((btn, i) => btn.setAttribute('aria-pressed', String(options[i].value === value)));
  }
  root.append(...buttons);
  root.set = setValue;
  setValue(value);
  return root;
}

export function field(label, control) { return h('.field', h('label', label), control); }
export function input(attrs = {}) { return h('input.input', { type: 'text', ...attrs }); }
export function select(options, value, attrs = {}) {
  const s = h('select.input', attrs);
  for (const o of options) {
    const opt = typeof o === 'string' ? { value: o, label: o } : o;
    s.append(h('option', { value: opt.value, selected: opt.value === value }, opt.label));
  }
  return s;
}
export function checkbox(label, checked, onChange) {
  const i = h('input', { type: 'checkbox', checked, on: { change: (e) => onChange(e.target.checked) } });
  return h('label.check', i, h('span', label));
}

/**
 * Notion-style filter pill: a small button ("Season ▾ 2") that opens a popover of checkboxes.
 * options: string[] | {value,label,count?}[]; selected: Set (mutated in place); onChange(selected).
 * searchable adds a type-to-filter box. columns>1 uses a wide N-col menu. onModeChange renders
 * Show/Hide on the search row; mode is 'include' | 'exclude'. keepMissing leaves selected
 * values not in the new list. root.setOptions(list) / root.setMode(v) / root.refresh() / root.close().
 */
export function multiSelect({
  label, icon: iconName, options = [], selected, onChange, searchable = false, emptyText = 'No options',
  columns = 1, mode = 'include', onModeChange, keepMissing = false,
}) {
  const colCount = Number(columns) > 1 ? Number(columns) : 1;
  const wide = colCount > 1;
  const chrome = ddMultiChrome({ label, iconName, colCount, searchable });
  const box = { options, mode, filter: '', selected };
  const modeSeg = onModeChange ? ddModeControl(mode, (v) => { box.mode = v; refresh(); onModeChange(v); }) : null;
  const menu = ddMultiMenu(wide, { ...chrome, modeSeg, label });
  const root = h('.dd');
  root.append(chrome.btn, menu);
  const ui = { caption: chrome.caption, badge: chrome.badge, root, menu, footCount: chrome.footCount, clearBtn: chrome.clearBtn, list: chrome.list, label };

  function onToggle(value, checked) {
    checked ? selected.add(value) : selected.delete(value);
    refresh();
    onChange(selected);
  }
  function renderList() { paintDdOptions(chrome.list, visibleDdOpts(box), { emptyText, selected, onToggle }); }
  function refresh() { paintDdPill(ui, box); }
  const ctl = bindMenu({
    root, btn: chrome.btn, menu,
    onOpen: () => onDdOpen(chrome, renderList),
  });
  chrome.clearBtn.addEventListener('click', () => { selected.clear(); refresh(); onChange(selected); (chrome.search || chrome.list.querySelector('input'))?.focus({ preventScroll: true }); });
  chrome.search?.addEventListener('input', () => { box.filter = chrome.search.value.trim().toLowerCase(); renderList(); });
  root.setOptions = (opts) => setDdOptions(box, opts, { keepMissing, refresh, menu, renderList });
  root.setMode = (v) => { box.mode = v; modeSeg?.set(v); refresh(); };
  root.refresh = refresh;
  root.close = ctl.close;
  refresh();
  return root;
}

function ddMultiChrome({ label, iconName, colCount, searchable }) {
  const caption = h('span.dd-label', label);
  const badge = h('span.dd-count');
  const btn = h('button.dd-btn', { type: 'button', 'aria-haspopup': 'dialog', 'aria-expanded': 'false' },
    iconName ? icon(iconName) : null, caption, badge, icon('chevron-down', { cls: 'dd-chev' }));
  const list = h(`.dd-list${colCount > 1 ? `.cols-${colCount}` : ''}`);
  const search = searchable ? h('input.dd-search', { type: 'search', placeholder: `Filter ${label.toLowerCase()}…`, 'aria-label': `Search ${label.toLowerCase()} options` }) : null;
  const footCount = h('span.xs.muted');
  const clearBtn = h('button.dd-clear', { type: 'button' }, 'Clear');
  return { caption, badge, btn, list, search, footCount, clearBtn };
}

function ddMultiMenu(wide, parts) {
  const head = (parts.search || parts.modeSeg)
    ? h('.dd-head', parts.search, parts.modeSeg ? h('.dd-mode', parts.modeSeg) : null)
    : null;
  return h(`.dd-menu${wide ? '.wide' : ''}`, { role: 'dialog', 'aria-label': `${parts.label} filter`, hidden: true },
    head, parts.list, h('.dd-foot', parts.footCount, parts.clearBtn));
}

function ddModeControl(mode, onPick) {
  const control = segmented(
    [{ value: 'include', label: 'Show' }, { value: 'exclude', label: 'Hide' }],
    mode, onPick, { small: true },
  );
  control.setAttribute('aria-label', 'Show or hide selected companies');
  return control;
}

function ddCaption(label, mode, count) {
  return mode === 'exclude' && count ? 'Hidden' : label;
}

function paintDdPill(ui, box) {
  const n = box.selected.size;
  ui.caption.textContent = ddCaption(ui.label, box.mode, n);
  ui.badge.textContent = n ? String(n) : '';
  ui.root.classList.toggle('active', n > 0);
  ui.root.classList.toggle('exclude', box.mode === 'exclude');
  ui.menu.classList.toggle('exclude', box.mode === 'exclude');
  ui.footCount.textContent = n
    ? `${n} ${box.mode === 'exclude' ? 'hidden' : 'selected'}`
    : `${box.options.length} options`;
  ui.clearBtn.hidden = !n;
  syncDdChecks(ui.list, box.selected);
}

function matchesDdFilter(o, filter) {
  return !filter || o.label.toLowerCase().includes(filter);
}

function visibleDdOpts(box) {
  return box.options.map(ddOption).filter((o) => matchesDdFilter(o, box.filter));
}

function dropMissingSelected(selected, options) {
  const keep = new Set(options.map(ddOption).map((o) => o.value));
  for (const v of [...selected]) if (!keep.has(v)) selected.delete(v);
}

function setDdOptions(box, opts, extra) {
  box.options = opts;
  if (!extra.keepMissing) dropMissingSelected(box.selected, opts);
  extra.refresh();
  if (!extra.menu.hidden) extra.renderList();
}

function ddCheckItem(o, checked, onToggle) {
  const cb = h('input', { type: 'checkbox', checked, on: { change: (e) => onToggle(o.value, e.target.checked) } });
  const count = Number.isFinite(o.count) ? h('span.dd-n', String(o.count)) : null;
  return h('label.dd-item', { 'data-value': o.value }, cb, h('span.grow', o.label), count);
}

function syncDdChecks(list, selected) {
  for (const item of list.querySelectorAll('.dd-item')) {
    const cb = item.querySelector('input');
    if (cb) cb.checked = selected.has(item.dataset.value);
  }
}

function paintDdOptions(list, opts, ctx) {
  clear(list);
  if (!opts.length) { list.append(h('.dd-empty', ctx.emptyText)); return; }
  for (const o of opts) list.append(ddCheckItem(o, ctx.selected.has(o.value), ctx.onToggle));
}

function onDdOpen(chrome, renderList) {
  renderList();
  (chrome.search || chrome.list.querySelector('input'))?.focus({ preventScroll: true });
}

function viewportBox() {
  const vv = window.visualViewport;
  const docEl = document.documentElement;
  const layoutW = docEl.clientWidth || window.innerWidth || 0;
  const layoutH = docEl.clientHeight || window.innerHeight || 0;
  const vvW = vv && Number.isFinite(vv.width) ? vv.width : layoutW;
  const vvH = vv && Number.isFinite(vv.height) ? vv.height : layoutH;
  return {
    x: vv && Number.isFinite(vv.offsetLeft) ? vv.offsetLeft : 0,
    y: vv && Number.isFinite(vv.offsetTop) ? vv.offsetTop : 0,
    w: Math.min(layoutW || vvW, vvW || layoutW) || layoutW || vvW,
    h: Math.min(layoutH || vvH, vvH || layoutH) || layoutH || vvH,
  };
}

const DD_GUTTER = 8;
const DD_ANCHOR_GAP = 4;
let ddSequence = 0;

function menuClampBounds(anchor) {
  const vv = viewportBox();
  const pane = anchor.closest('.main')?.getBoundingClientRect();
  return {
    left: Math.ceil(Math.max(vv.x, pane?.left ?? vv.x) + DD_GUTTER),
    right: Math.floor(Math.min(vv.x + vv.w, pane?.right ?? vv.x + vv.w) - DD_GUTTER),
    top: Math.ceil(Math.max(vv.y, pane?.top ?? vv.y) + DD_GUTTER),
    bottom: Math.floor(Math.min(vv.y + vv.h, pane?.bottom ?? vv.y + vv.h) - DD_GUTTER),
  };
}

function clampDdMenu(menu, anchor) {
  if (menu.hidden || !anchor.isConnected) return;
  const bounds = menuClampBounds(anchor);
  menu.style.maxWidth = `${Math.max(0, bounds.right - bounds.left)}px`;
  menu.style.maxHeight = `${Math.max(0, bounds.bottom - bounds.top)}px`;
  const rect = anchor.getBoundingClientRect();
  const size = menu.getBoundingClientRect();
  if (!size.width) return;
  const left = Math.max(bounds.left, Math.min(rect.left, bounds.right - size.width));
  const top = Math.max(bounds.top, Math.min(rect.bottom + DD_ANCHOR_GAP, bounds.bottom - size.height));
  menu.style.left = `${left}px`;
  menu.style.top = `${top}px`;
}

function watchDdMenu(menu, anchor) {
  let frame;
  const controller = new AbortController();
  const schedule = () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(() => clampDdMenu(menu, anchor)); };
  const observer = new ResizeObserver(schedule);
  for (const el of [menu, anchor, anchor.closest('.filter-bar'), anchor.closest('.main')]) {
    if (el) observer.observe(el);
  }
  for (const target of [window, window.visualViewport].filter(Boolean)) {
    target.addEventListener('resize', schedule, { signal: controller.signal });
    target.addEventListener('scroll', schedule, { capture: true, signal: controller.signal });
  }
  schedule();
  return () => { cancelAnimationFrame(frame); observer.disconnect(); controller.abort(); };
}

function ddOption(o) {
  return typeof o === 'string' ? { value: o, label: o } : o;
}

function isAnyOptionValue(v) {
  return v === '' || v == null || v === 0 || v === '0';
}

function singleSelectCaption(options, value, fallback) {
  const match = options.map(ddOption).find((o) => String(o.value) === String(value));
  if (!match) return isAnyOptionValue(value) ? fallback : `${value}+`;
  if (isAnyOptionValue(match.value) || match.label === 'Any') return fallback;
  return match.label;
}

function bindMenu({ root, btn, menu, onOpen }) {
  let stopWatching;
  menu.id = `dd-menu-${++ddSequence}`;
  btn.setAttribute('aria-controls', menu.id);
  function close() {
    stopWatching?.(); stopWatching = null;
    menu.hidden = true;
    root.append(menu);
    btn.setAttribute('aria-expanded', 'false');
  }
  function open() {
    document.body.append(menu);
    menu.hidden = false;
    btn.setAttribute('aria-expanded', 'true');
    onOpen(); clampDdMenu(menu, btn);
    stopWatching = watchOpenDdMenu({ root, btn, menu }, close);
  }
  btn.addEventListener('click', () => (menu.hidden ? open() : close()));
  return { open, close };
}

function watchOpenDdMenu({ root, btn, menu }, close) {
  const controller = new AbortController();
  const onOutside = (e) => { if (!root.contains(e.target) && !menu.contains(e.target)) close(); };
  const onKey = (e) => { if (e.key === 'Escape') { e.preventDefault(); close(); btn.focus({ preventScroll: true }); } };
  document.addEventListener('pointerdown', onOutside, { capture: true, signal: controller.signal });
  document.addEventListener('focusin', onOutside, { signal: controller.signal });
  document.addEventListener('keydown', onKey, { signal: controller.signal });
  const stopPositioning = watchDdMenu(menu, btn);
  return () => { controller.abort(); stopPositioning(); };
}

function paintSingleItems(list, options, value, pick) {
  clear(list);
  for (const raw of options) {
    const o = ddOption(raw);
    const selected = String(o.value) === String(value);
    list.append(h(`button.dd-item${selected ? '.active' : ''}`, {
      type: 'button', role: 'option', 'aria-selected': String(selected),
      on: { click: () => pick(o.value) },
    }, o.label));
  }
}

/**
 * Notion-style single-value filter pill. options: string[] | {value,label}[].
 * Button shows the chosen label, or `label` when the value is the Any/empty option.
 * Unknown values still apply and caption as `N+`. root.set(value) / root.refresh().
 */
export function singleSelect({ label, icon: iconName, options = [], value, onChange }) {
  const root = h('.dd');
  const caption = h('span.dd-label', label);
  const btn = h('button.dd-btn', { type: 'button', 'aria-haspopup': 'listbox', 'aria-expanded': 'false' },
    iconName ? icon(iconName) : null, caption, icon('chevron-down', { cls: 'dd-chev' }));
  const list = h('.dd-list');
  const menu = h('.dd-menu', { role: 'listbox', hidden: true }, list);
  root.append(btn, menu);
  const refresh = () => {
    caption.textContent = singleSelectCaption(options, value, label);
    root.classList.toggle('active', !isAnyOptionValue(value));
  };
  const paint = () => paintSingleItems(list, options, value, pick);
  const ctl = bindMenu({ root, btn, menu, onOpen: paint });
  function pick(v) { value = v; refresh(); ctl.close(); onChange(value); }
  root.set = (v) => { value = v; refresh(); if (!menu.hidden) paint(); };
  root.refresh = refresh;
  root.close = ctl.close;
  refresh();
  return root;
}

export const sbLabel = (text) => h('.sb-label', text);
export const sbLines = (lines) => h('.sb-lines', { html: lines.join('<br>') });
export function metricGrid(items) {
  return h('.metric-grid', items.map(([label, value, title]) =>
    h('.metric', { title }, h('.label', label), h('.value', value))));
}

/** Toast (bottom-right). kind: '' | 'success' | 'error' */
let toastRoot;
const KIND_ICON = { success: 'check-circle', error: 'x-circle', warn: 'alert-triangle', info: 'info', '': 'info' };
export function toast(msg, kind = '', ms = 2600) {
  toastRoot ||= document.body.appendChild(h('.toasts'));
  const t = h(`.toast${kind ? '.' + kind : ''}`, icon(KIND_ICON[kind] || 'info'), h('span', msg));
  toastRoot.append(t);
  setTimeout(() => t.remove(), ms);
}

/** Alert box with a kind icon. kind: info | warn | error | success. Children may be nodes. */
export function alert(kind, ...children) {
  return h(`.alert.${kind}`, icon(KIND_ICON[kind] || 'info'), h('.alert-body', ...children));
}

/** Modal dialog. Returns the <dialog>; body(el) fills content. */
export function dialog(title, body, { wide = false } = {}) {
  const dlg = h(`dialog.modal${wide ? '.wide' : ''}`);
  const bodyEl = h('.body');
  dlg.append(
    h('.head', h('h3', title), button(icon('x', { title: 'Close' }), { variant: 'ghost', cls: 'icon', onClick: () => dlg.close() })),
    bodyEl,
  );
  document.body.append(dlg);
  dlg.addEventListener('close', () => dlg.remove());
  dlg.addEventListener('click', (e) => { if (e.target === dlg) dlg.close(); });
  body(bodyEl, dlg);
  dlg.showModal();
  return dlg;
}

/** Copy-to-clipboard button with transient "Copied!" state. */
export function copyButton(text, label = 'Copy', opts = {}) {
  const render = (name, txt) => { clear(b).append(icon(name), ' ', txt); };
  const b = button(iconText('copy', label), { ...opts, onClick: async () => {
    try { await navigator.clipboard.writeText(typeof text === 'function' ? text() : text); render('check', 'Copied!'); b.classList.add('done'); }
    catch { render('alert-triangle', 'Copy failed'); }
    setTimeout(() => { render('copy', label); b.classList.remove('done'); }, 1600);
  } });
  return b;
}

export const STATUS_ICON = { New: 'circle', Saved: 'star', Applied: 'check-circle', Interviewing: 'mic', Offer: 'party', Rejected: 'x-circle', Hidden: 'ghost' };
/** [icon, ' ', status] colored via .st-<Status> on the icon. */
export const statusLabel = (s) => [icon(STATUS_ICON[s] || 'circle', { cls: `st-${s}` }), ' ', s];
export const fmtDate = (s) => { if (!s) return ''; const d = new Date(s); return isNaN(d) ? String(s) : d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' }); };
