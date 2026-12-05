// Analytics: KPI row · Sankey funnel (+ "Show Total Scraped" toggle) · score histogram · top companies · weekly timeline.
// Mirrors the Streamlit analytics tab (job-scraping-app/pages/3_*_Analytics.py); charts are dependency-free inline SVG.
import { h, clear, button, toast, alert, iconText } from '../ui.js';

const SVG_NS = 'http://www.w3.org/2000/svg';

// Analytics COLORS dict -> design tokens (tokens.css owns the literal hex values).
const COLORS = {
  total: 'var(--brand)', saved: 'var(--status-saved)', applied: 'var(--status-applied)',
  interviewing: 'var(--status-interview)', offer: 'var(--status-offer)', rejected: 'var(--status-rejected)',
  unsaved: 'var(--status-hidden)', not_applied: 'var(--status-new)', no_response: 'var(--fg-faint)',
};
// Indexed by sankey_nodes order: Total, Saved, Applied, Interviewing, Offer, Unsaved, Not Applied, Rejected, No Response
const NODE_COLORS = [COLORS.total, COLORS.saved, COLORS.applied, COLORS.interviewing, COLORS.offer,
  COLORS.unsaved, COLORS.not_applied, COLORS.rejected, COLORS.no_response];
const STATUS_COLORS = { Applied: COLORS.applied, Interviewing: COLORS.interviewing, Offer: COLORS.offer, Rejected: COLORS.rejected, Saved: COLORS.saved, New: COLORS.unsaved };
const COMPANY_STATUS_ORDER = ['Applied', 'Interviewing', 'Offer', 'Rejected', 'Saved', 'New'];
const TIMELINE_STATUS_ORDER = ['Applied', 'Interviewing', 'Offer', 'Rejected'];
const TITLE = 'Job Search Analytics';
const CAPTION = 'Your complete job search funnel — inspired by r/csmajors Sankey diagrams.';
const TRACK_HINT = 'Start tracking jobs — save, apply, and update statuses on the Dashboard to populate your funnel.';
const titleEl = () => h('h2', iconText('chart-bar', TITLE));

let ctx, data = null, showFull = false, els = {};
let observers = [];

export async function mount(c) {
  ctx = c;
  showFull = false;
  ctx.shell.page.classList.add('scroll');
  ctx.shell.sidebar();
  els.body = h('.an');
  ctx.shell.page.append(els.body);
  await load();
}
export function unmount() {
  observers.forEach((o) => o.disconnect());
  observers = [];
}

async function load() {
  clear(els.body);
  els.body.append(h('.an-kpis', Array.from({ length: 6 }, () => h('.skeleton', { style: { height: '86px' } }))), h('.skeleton', { style: { height: '420px' } }));
  data = await ctx.api.get('/api/analytics');
  unmount();
  clear(els.body);
  if (!data.total_scraped) { renderEmpty(); return; }
  buildHeader();
  renderKpis();
  renderFunnel();
  renderSupplementary();
  renderTimeline();
  ctx.shell.foot(`refreshed ${new Date().toLocaleTimeString()}`);
}

// ---------------------------------------------------------------- empty state (total_scraped == 0)
function renderEmpty() {
  ctx.shell.header(h('.an-title', titleEl()), []);
  els.body.append(
    alert('info', h('b', 'No data yet.'), ' Head to the Scraper page to start collecting job listings, then come back here to see your funnel.'),
    button(iconText('rocket', 'Go to Scraper'), { cls: 'block', onClick: () => ctx.navigate('scraper') }),
  );
}

// ---------------------------------------------------------------- header
function buildHeader() {
  ctx.shell.header(
    h('.an-title', titleEl(), h('.small.muted', CAPTION)),
    [
      button(iconText('arrow-left', 'Dashboard'), { title: 'Back to Dashboard', onClick: () => ctx.navigate('dashboard') }),
      button(iconText('refresh', 'Refresh'), { variant: 'primary', title: 'Clear cache and reload data', onClick: async () => { await load(); toast('Data refreshed', 'success'); } }),
    ],
  );
}

// ---------------------------------------------------------------- 1. KPI row
function renderKpis() {
  const kpis = [
    [iconText('search', 'Total Scraped'), data.total_scraped], [iconText('star', 'Saved'), data.num_saved], [iconText('file-pen', 'Applied'), data.num_applied],
    [iconText('mic', 'Interviewing'), data.num_interviewing], [iconText('party', 'Offers'), data.num_offer], [iconText('x-circle', 'Rejected'), data.num_rejected],
  ];
  els.body.append(h('.an-kpis', kpis.map(([label, value]) => h('.card.an-kpi', h('.label', label), h('.value', value)))), h('hr'));
}

// ---------------------------------------------------------------- 2. Sankey funnel
function renderFunnel() {
  const toggle = h('label.check.an-switch', { title: 'Include the full scrape pool. Off by default to focus on your active pipeline.' },
    h('input', { type: 'checkbox', checked: showFull, on: { change: (e) => { showFull = e.target.checked; drawFunnelBody(); } } }),
    h('span', 'Show Total Scraped'), h('span.an-help', '?'));
  els.funnel = h('div');
  els.body.append(h('.an-section-head', h('h2', iconText('waves', 'Application Funnel')), toggle), els.funnel, h('hr'));
  drawFunnelBody();
}
function funnelLinks() {
  let links = data.sankey_sources.map((s, i) => ({ s, t: data.sankey_targets[i], v: data.sankey_values[i] }));
  // Toggle off: drop links from Total Scraped (0) and into dead ends Unsaved (5), Not Applied (6), No Response (8)
  if (!showFull) links = links.filter((l) => l.s !== 0 && ![5, 6, 8].includes(l.t));
  return links;
}
function drawFunnelBody() {
  clear(els.funnel);
  if (!data.sankey_values.length) { els.funnel.append(alert('info', TRACK_HINT)); return; }
  const links = funnelLinks();
  if (links.length) els.funnel.append(chart(420, (w, hgt) => drawSankey(w, hgt, data.sankey_nodes, links)));
  else els.funnel.append(alert('info', TRACK_HINT));

  const pct = (num, den) => `${(den ? num / den * 100 : 0).toFixed(1)}%`;
  const acted = data.num_applied + data.num_interviewing + data.num_offer + data.num_rejected;
  els.funnel.append(h('.an-rates',
    h('span', h('b', 'Save Rate: '), pct(data.num_saved, data.total_scraped)),
    h('span', h('b', 'Apply Rate: '), pct(acted, data.num_saved)),
    h('span', h('b', 'Interview Rate: '), pct(data.num_interviewing + data.num_offer, acted)),
    h('span', h('b', 'Offer Rate: '), pct(data.num_offer, acted)),
  ));
}

/** Column Sankey: depth by longest path (sinks justified right), d3-style relaxation, bezier ribbons. */
function drawSankey(w, hgt, labels, links) {
  const M = { t: 20, b: 20, l: 30, r: 30 }, NODE_W = 25, PAD = 20;
  const innerW = w - M.l - M.r, innerH = hgt - M.t - M.b;
  const ids = [...new Set(links.flatMap((l) => [l.s, l.t]))];
  const nodes = new Map(ids.map((id) => [id, { id, label: labels[id], color: NODE_COLORS[id] || COLORS.no_response, depth: 0, value: 0, y0: 0, y1: 0, x: 0 }]));
  for (let i = 0, changed = true; changed && i < 20; i++) {
    changed = false;
    for (const l of links) { const s = nodes.get(l.s), t = nodes.get(l.t); if (t.depth < s.depth + 1) { t.depth = s.depth + 1; changed = true; } }
  }
  const maxDepth = Math.max(...[...nodes.values()].map((n) => n.depth));
  for (const n of nodes.values()) {
    if (!links.some((l) => l.s === n.id)) n.depth = maxDepth;
    n.value = Math.max(links.filter((l) => l.s === n.id).reduce((a, l) => a + l.v, 0), links.filter((l) => l.t === n.id).reduce((a, l) => a + l.v, 0));
    n.x = M.l + (maxDepth ? n.depth * (innerW - NODE_W) / maxDepth : 0);
  }
  const columns = Array.from({ length: maxDepth + 1 }, (_, d) => [...nodes.values()].filter((n) => n.depth === d));
  const ky = Math.min(...columns.map((col) => (innerH - PAD * (col.length - 1)) / col.reduce((a, n) => a + n.value, 0)));
  const nodeH = (n) => Math.max(2, n.value * ky);
  for (const col of columns) {
    let y = M.t;
    for (const n of col) { n.y0 = y; n.y1 = y + nodeH(n); y = n.y1 + PAD; }
    const shift = (innerH - (y - PAD - M.t)) / 2;
    for (const n of col) { n.y0 += shift; n.y1 += shift; }
  }
  const cy = (n) => (n.y0 + n.y1) / 2;
  const resolve = (col) => {
    col.sort((a, b) => a.y0 - b.y0);
    let y = M.t;
    for (const n of col) { const dy = y - n.y0; if (dy > 0) { n.y0 += dy; n.y1 += dy; } y = n.y1 + PAD; }
    y = M.t + innerH;
    for (const n of [...col].reverse()) { const dy = n.y1 - y; if (dy > 0) { n.y0 -= dy; n.y1 -= dy; } y = n.y0 - PAD; }
  };
  const relax = (col, pick, alpha) => {
    for (const n of col) {
      const ls = links.filter((l) => pick(l) === n.id);
      if (!ls.length) continue;
      const other = (l) => nodes.get(pick(l) === l.s ? l.t : l.s);
      const target = ls.reduce((a, l) => a + cy(other(l)) * l.v, 0) / ls.reduce((a, l) => a + l.v, 0);
      const dy = (target - cy(n)) * alpha;
      n.y0 += dy; n.y1 += dy;
    }
    resolve(col);
  };
  for (let i = 0, alpha = 1; i < 6; i++, alpha *= 0.99) {
    for (let d = 1; d <= maxDepth; d++) relax(columns[d], (l) => l.t, alpha);
    for (let d = maxDepth - 1; d >= 0; d--) relax(columns[d], (l) => l.s, alpha);
  }
  for (const n of nodes.values()) {
    let y = n.y0;
    for (const l of links.filter((l) => l.s === n.id).sort((a, b) => cy(nodes.get(a.t)) - cy(nodes.get(b.t)))) { l.sy0 = y; y += l.v * ky; l.sy1 = y; }
    y = n.y0;
    for (const l of links.filter((l) => l.t === n.id).sort((a, b) => cy(nodes.get(a.s)) - cy(nodes.get(b.s)))) { l.ty0 = y; y += l.v * ky; l.ty1 = y; }
  }

  const svg = svgEl('svg', { width: w, height: hgt, viewBox: `0 0 ${w} ${hgt}` });
  for (const l of links) {
    const s = nodes.get(l.s), t = nodes.get(l.t);
    const x0 = s.x + NODE_W, x1 = t.x, xm = (x0 + x1) / 2;
    const d = `M${x0},${l.sy0} C${xm},${l.sy0} ${xm},${l.ty0} ${x1},${l.ty0} L${x1},${l.ty1} C${xm},${l.ty1} ${xm},${l.sy1} ${x0},${l.sy1} Z`;
    const thin = l.v * ky < 1.5;
    svg.append(svgEl('path', { class: 'an-link', d, style: `fill:${t.color};${thin ? `stroke:${t.color};stroke-width:1;stroke-opacity:0.4` : ''}`, 'fill-opacity': 0.4 },
      svgEl('title', `${s.label} -> ${t.label}: ${l.v} jobs`)));
  }
  for (const n of nodes.values()) {
    const last = n.depth === maxDepth;
    svg.append(svgEl('rect', { x: n.x, y: n.y0, width: NODE_W, height: n.y1 - n.y0, class: 'an-node', style: `fill:${n.color}` }, svgEl('title', `${n.label}: ${n.value} jobs`)));
    svg.append(svgEl('text', { class: 'an-node-label', x: last ? n.x - 6 : n.x + NODE_W + 6, y: cy(n), 'text-anchor': last ? 'end' : 'start', 'dominant-baseline': 'middle' },
      n.label, svgEl('tspan', { class: 'an-node-count', dx: 5 }, n.value)));
  }
  return svg;
}

// ---------------------------------------------------------------- 3. Score distribution + Top companies
function renderSupplementary() {
  const left = h('div'), right = h('div');
  els.body.append(h('.an-two', left, right), h('hr'));

  // 3a. Score distribution (overlaid 30-bin histogram)
  const { scores, saved_scores: saved } = data;
  const legend = legendEl([['All Jobs', COLORS.unsaved, 0.6], ...(saved.length ? [['Saved/Applied', COLORS.saved, 0.8]] : [])]);
  left.append(h('.an-section-head', h('h2', iconText('trending-up', 'Score Distribution')), scores.length ? legend : null));
  if (scores.length) {
    left.append(chart(350, (w, hgt) => drawHistogram(w, hgt, scores, saved)));
    const avg = (xs) => xs.reduce((a, x) => a + x, 0) / xs.length;
    const avgAll = avg(scores);
    left.append(saved.length
      ? h('.an-caption', 'Avg Score: ', h('b', `All ${avgAll.toFixed(0)}`), ' vs ', h('b', `Saved ${avg(saved).toFixed(0)}`), ` (+${(avg(saved) - avgAll).toFixed(0)} lift)`)
      : h('.an-caption', 'Avg Score: ', h('b', avgAll.toFixed(0))));
  } else left.append(alert('info', 'No score data available yet.'));

  // 3b. Top companies (top 15 by tracked count, stacked by status)
  const companies = Object.entries(data.company_status || {})
    .map(([company, statuses]) => ({ company, statuses, total: Object.values(statuses).reduce((a, n) => a + n, 0) }))
    .sort((a, b) => b.total - a.total).slice(0, 15);
  const present = COMPANY_STATUS_ORDER.filter((s) => companies.some((c) => c.statuses[s]));
  right.append(h('.an-section-head', h('h2', iconText('building', 'Top Companies')), companies.length ? legendEl(present.map((s) => [s, STATUS_COLORS[s], 1])) : null));
  if (companies.length) right.append(chart(350, (w, hgt) => drawCompanies(w, hgt, companies, present)));
  else right.append(alert('info', 'Save or apply to jobs on the Dashboard to see company breakdown.'));
}

function drawHistogram(w, hgt, all, saved) {
  const M = { t: 10, r: 20, b: 44, l: 52 }, BINS = 30;
  const innerW = w - M.l - M.r, innerH = hgt - M.t - M.b;
  let lo = Infinity, hi = -Infinity;
  for (const x of all) { if (x < lo) lo = x; if (x > hi) hi = x; }
  if (hi === lo) { lo -= 0.5; hi += 0.5; }
  const bw = (hi - lo) / BINS;
  const bin = (xs) => { const c = new Array(BINS).fill(0); for (const x of xs) c[Math.min(BINS - 1, Math.max(0, Math.floor((x - lo) / bw)))]++; return c; };
  const cAll = bin(all), cSaved = bin(saved);
  const yMax = Math.max(1, ...cAll, ...cSaved);
  const sx = (v) => M.l + (v - lo) / (hi - lo) * innerW, sy = (v) => M.t + innerH - v / yMax * innerH;

  const svg = svgEl('svg', { width: w, height: hgt, viewBox: `0 0 ${w} ${hgt}` });
  axes(svg, { M, innerW, innerH, xTicks: niceTicks(lo, hi, 6).map((v) => [sx(v), fmtNum(v)]), yTicks: niceTicks(0, yMax, 5).map((v) => [sy(v), fmtNum(v)]), xTitle: 'Match Score', yTitle: 'Count' });
  const bars = (counts, color, opacity, name) => counts.forEach((c, i) => {
    if (!c) return;
    const x = sx(lo + i * bw), x2 = sx(lo + (i + 1) * bw);
    svg.append(svgEl('rect', { x: x + 0.5, y: sy(c), width: Math.max(1, x2 - x - 1), height: sy(0) - sy(c), style: `fill:${color}`, 'fill-opacity': opacity },
      svgEl('title', `${name}\nScore: ${fmtNum(lo + i * bw)}–${fmtNum(lo + (i + 1) * bw)}\nCount: ${c}`)));
  });
  bars(cAll, COLORS.unsaved, 0.6, 'All Jobs');
  bars(cSaved, COLORS.saved, 0.8, 'Saved/Applied');
  return svg;
}

function drawCompanies(w, hgt, rows, order) {
  const longest = Math.max(...rows.map((r) => Math.min(r.company.length, 22)));
  const M = { t: 6, r: 20, b: 30, l: Math.min(170, longest * 6.6 + 14) };
  const innerW = w - M.l - M.r, innerH = hgt - M.t - M.b;
  const xMax = Math.max(1, ...rows.map((r) => r.total));
  const sx = (v) => M.l + v / xMax * innerW, rowH = innerH / rows.length, barH = rowH * 0.72;

  const svg = svgEl('svg', { width: w, height: hgt, viewBox: `0 0 ${w} ${hgt}` });
  axes(svg, { M, innerW, innerH, xTicks: niceTicks(0, xMax, 5).map((v) => [sx(v), fmtNum(v)]), yTicks: [], vGrid: true });
  rows.forEach((r, i) => {
    const y = M.t + i * rowH + (rowH - barH) / 2;
    const name = r.company.length > 22 ? `${r.company.slice(0, 21)}…` : r.company;
    svg.append(svgEl('text', { x: M.l - 8, y: y + barH / 2, 'text-anchor': 'end', 'dominant-baseline': 'middle' }, svgEl('title', r.company), name));
    let acc = 0;
    for (const s of order) {
      const n = r.statuses[s]; if (!n) continue;
      svg.append(svgEl('rect', { x: sx(acc), y, width: Math.max(1, sx(acc + n) - sx(acc)), height: barH, style: `fill:${STATUS_COLORS[s] || COLORS.no_response}` },
        svgEl('title', `${r.company}\n${s}: ${n}`)));
      acc += n;
    }
  });
  return svg;
}

// ---------------------------------------------------------------- 4. Application timeline (weekly stacked bars)
function renderTimeline() {
  els.body.append(h('.an-section-head', h('h2', iconText('calendar', 'Application Timeline'))));
  if (!data.timeline_data.length) { els.body.append(alert('info', 'Apply to jobs and update their status to populate your timeline.')); return; }
  const parsed = data.timeline_data.map((r) => ({ week: weekStart(parseDate(r.date_iso || r.date)), status: r.status })).filter((r) => r.week);
  if (!parsed.length) { els.body.append(alert('info', 'No timeline data available — dates couldn\'t be parsed.')); return; }
  const weeks = new Map();
  for (const r of parsed) { const k = r.week.getTime(); const b = weeks.get(k) || {}; b[r.status] = (b[r.status] || 0) + 1; weeks.set(k, b); }
  const present = TIMELINE_STATUS_ORDER.filter((s) => parsed.some((r) => r.status === s));
  els.body.lastChild.append(legendEl(present.map((s) => [s, STATUS_COLORS[s], 1])));
  els.body.append(chart(320, (w, hgt) => drawTimeline(w, hgt, weeks, present)));
}

/** Accepts ISO 8601 (what pandas `format="ISO8601"` parses) plus the scraper's own `YYYY-MM-DD hh:mm AM/PM`; returns a local Date or null. */
function parseDate(s) {
  if (s == null || s === '') return null;
  const text = String(s).trim();
  if (!text) return null;
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ]\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?: ?[AP]M)?(?:Z|[+-]\d{2}:?\d{2})?)?$/i.exec(text);
  if (!m) return null;
  const d = new Date(+m[1], +m[2] - 1, +m[3]);
  return Number.isNaN(d.getTime()) || d.getMonth() !== +m[2] - 1 ? null : d;
}
/** Monday 00:00 of the date's week (pandas `to_period("W").start_time`). */
function weekStart(d) {
  if (!d) return null;
  const x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  x.setDate(x.getDate() - (x.getDay() + 6) % 7);
  return x;
}
function drawTimeline(w, hgt, weeks, order) {
  const M = { t: 10, r: 20, b: 44, l: 52 };
  const innerW = w - M.l - M.r, innerH = hgt - M.t - M.b;
  const keys = [...weeks.keys()].sort((a, b) => a - b);
  const slots = [];
  for (let t = keys[0]; t <= keys[keys.length - 1]; t = weekStart(new Date(t + 7 * 864e5 + 36e5)).getTime()) slots.push(t);
  const yMax = Math.max(1, ...keys.map((k) => Object.values(weeks.get(k)).reduce((a, n) => a + n, 0)));
  const slotW = innerW / slots.length, barW = slotW * 0.8;
  const sy = (v) => M.t + innerH - v / yMax * innerH;
  const fmt = (t) => new Date(t).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  const every = Math.ceil(slots.length / Math.max(1, Math.floor(innerW / 90)));

  const svg = svgEl('svg', { width: w, height: hgt, viewBox: `0 0 ${w} ${hgt}` });
  axes(svg, { M, innerW, innerH, xTicks: slots.filter((_, i) => i % every === 0).map((t, i) => [M.l + slots.indexOf(t) * slotW + slotW / 2, fmt(t)]),
    yTicks: niceTicks(0, yMax, 5).filter(Number.isInteger).map((v) => [sy(v), fmtNum(v)]), xTitle: 'Week', yTitle: 'Applications' });
  slots.forEach((t, i) => {
    const bucket = weeks.get(t); if (!bucket) return;
    const x = M.l + i * slotW + (slotW - barW) / 2;
    let acc = 0;
    for (const s of order) {
      const n = bucket[s]; if (!n) continue;
      svg.append(svgEl('rect', { x, y: sy(acc + n), width: Math.max(1, barW), height: sy(acc) - sy(acc + n), style: `fill:${STATUS_COLORS[s]}` },
        svgEl('title', `Week of ${fmt(t)}\n${s}: ${n}`)));
      acc += n;
    }
  });
  return svg;
}

// ---------------------------------------------------------------- shared chart helpers (local to this page)
function svgEl(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVG_NS, tag);
  // Like h(): a string/number/node in the attrs slot is content (e.g. svgEl('title', 'tooltip text')).
  if (typeof attrs !== 'object' || attrs instanceof Node) { children.unshift(attrs); attrs = {}; }
  for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) el.setAttribute(k, v);
  for (const c of children.flat()) if (c != null && c !== false) el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return el;
}
/** Fixed-height, width-responsive chart container; redraws on resize. */
function chart(height, draw) {
  const wrap = h('.an-chart', { style: { height: `${height}px` } });
  let last = 0;
  const ro = new ResizeObserver(() => {
    const w = Math.floor(wrap.getBoundingClientRect().width);
    if (!w || w === last) return;
    last = w;
    clear(wrap);
    const el = draw(w, height);
    if (el) wrap.append(el);
  });
  ro.observe(wrap);
  observers.push(ro);
  return wrap;
}
/** Gridlines, tick labels and axis titles. ticks: [[pos, label], ...] */
function axes(svg, { M, innerW, innerH, xTicks = [], yTicks = [], xTitle, yTitle, vGrid = false }) {
  const x0 = M.l, x1 = M.l + innerW, y0 = M.t, y1 = M.t + innerH;
  for (const [y, label] of yTicks) {
    svg.append(svgEl('line', { class: 'grid', x1: x0, x2: x1, y1: y, y2: y }));
    svg.append(svgEl('text', { x: x0 - 8, y, 'text-anchor': 'end', 'dominant-baseline': 'middle' }, label));
  }
  for (const [x, label] of xTicks) {
    if (vGrid) svg.append(svgEl('line', { class: 'grid', x1: x, x2: x, y1: y0, y2: y1 }));
    svg.append(svgEl('text', { x, y: y1 + 16, 'text-anchor': 'middle' }, label));
  }
  svg.append(svgEl('line', { class: 'axis', x1: x0, x2: x1, y1, y2: y1 }));
  if (xTitle) svg.append(svgEl('text', { class: 'axis-title', x: x0 + innerW / 2, y: y1 + 36, 'text-anchor': 'middle' }, xTitle));
  if (yTitle) svg.append(svgEl('text', { class: 'axis-title', x: 14, y: y0 + innerH / 2, 'text-anchor': 'middle', transform: `rotate(-90 14 ${y0 + innerH / 2})` }, yTitle));
}
function legendEl(items) {
  return h('.an-legend', items.map(([label, color, opacity]) => h('span', h('i', { style: { background: color, opacity } }), label)));
}
function niceTicks(min, max, n = 5) {
  if (!(max > min)) return [min];
  const raw = (max - min) / n, mag = 10 ** Math.floor(Math.log10(raw)), norm = raw / mag;
  const step = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 5 ? 5 : 10) * mag;
  const ticks = [];
  for (let v = Math.ceil(min / step) * step; v <= max + step * 1e-6; v += step) ticks.push(+v.toFixed(10));
  return ticks;
}
const fmtNum = (v) => Number.isInteger(v) ? String(v) : (+v.toFixed(2)).toString();
