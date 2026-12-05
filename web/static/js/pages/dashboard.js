// Dashboard: header (view + actions) · compact sidebar (stats/health) · jobs table · toolbars.
// View/filter rules mirror job-scraping-app/dashboard.py.
import { h, clear, button, segmented, input, checkbox, select, multiSelect, singleSelect, sbLabel, metricGrid, toast, alert, dialog, statusLabel, icon, iconText, titleNodes } from '../ui.js';

const VIEWS = [
  { value: 'Feed', label: iconText('inbox', 'Feed') }, { value: 'Shortlist', label: iconText('star', 'Shortlist') },
  { value: 'Tracking', label: iconText('list-checks', 'Tracking') }, { value: 'All', label: iconText('archive', 'All') },
];
const STATUS_OPTIONS = ['Applied', 'Interviewing', 'Offer', 'Rejected', 'New', 'Hidden'];
const MOBILITY = { NEUTRAL: null, RESTRICTED: ['shield', 'Restricted'], LOCAL: ['map-pin', 'Local'], REMOTE: ['globe', 'Remote'] };

const SORT_KEYS = new Set(['score', 'salary_min', 'title', 'company', 'location', 'date_posted', 'status']);
const UNKNOWN_POSTED = 'unknown';
const CLOSED_LISTING = 'No longer listed by employer';
const POSTED_ISO_RE = /^\d{4}-\d{2}-\d{2}T/;
const POSTED_LEGACY_RE = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{1,2}):(\d{2})(?::(\d{2}))?(?: ?([AP]M))?)?$/i;

function postedRaw(job) {
  if (job?.date_posted_iso) return job.date_posted_iso;
  return job?.date_posted || null;
}

function parsePostedValue(value) {
  if (value == null || value === '') return null;
  const text = String(value).trim();
  if (!text) return null;
  if (POSTED_ISO_RE.test(text)) {
    const instant = new Date(text);
    return Number.isNaN(instant.getTime()) ? null : instant;
  }
  return parseLegacyPosted(text);
}

function parseLegacyPosted(text) {
  const m = POSTED_LEGACY_RE.exec(text);
  if (!m) return null;
  const year = +m[1], month = +m[2] - 1, day = +m[3];
  let hour = m[4] != null ? +m[4] : 0;
  const minute = m[5] != null ? +m[5] : 0;
  const second = m[6] != null ? +m[6] : 0;
  const ampm = (m[7] || '').toUpperCase();
  if (ampm === 'PM' && hour < 12) hour += 12;
  if (ampm === 'AM' && hour === 12) hour = 0;
  const local = new Date(year, month, day, hour, minute, second);
  if (Number.isNaN(local.getTime()) || local.getMonth() !== month || local.getFullYear() !== year) return null;
  return local;
}

function postedDate(job) {
  return parsePostedValue(postedRaw(job));
}

function fmtPosted(job) {
  const d = postedDate(job);
  if (!d) return UNKNOWN_POSTED;
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}

function postedSpan(jobs) {
  const times = jobs.map(postedDate).filter(Boolean).map((d) => d.getTime());
  if (!times.length) return '';
  const min = new Date(Math.min(...times));
  const max = new Date(Math.max(...times));
  const start = min.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  const end = max.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  return `${start} – ${end}`;
}

function comparePosted(a, b, dir) {
  const am = postedDate(a)?.getTime();
  const bm = postedDate(b)?.getTime();
  if (am == null && bm == null) return 0;
  if (am == null) return 1;
  if (bm == null) return -1;
  return (am - bm) * dir;
}

function isSourceClosed(job) {
  return job?.source_active === false;
}

const SCORE_FLOOR = [
  { value: 0, label: 'Any' },
  { value: 200, label: '200+' },
  { value: 400, label: '400+' },
  { value: 500, label: '500+' },
  { value: 600, label: '600+' },
  { value: 700, label: '700+' },
  { value: 800, label: '800+' },
  { value: 1000, label: '1000+' },
  { value: 1500, label: '1500+' },
  { value: 2000, label: '2000+' },
];

let ctx, data = { jobs: [], meta: {} };
let state = { view: 'Feed', q: '', seasons: new Set(), companies: new Set(), companyMode: 'exclude', minScore: 0, hideRejected: true, hideHidden: true, sort: { key: 'score', dir: -1 }, selected: new Set() };
let els = {};
// Bumped on every mount/unmount so a load() that resolves after navigating away renders nothing.
let generation = 0;

export function unmount() {
  generation++;
  for (const control of [els.seasons, els.companies, els.minScore]) control?.close();
  try { ctx?.shell?.inspector?.close(); } catch {}
}

export async function mount(c) {
  ctx = c;
  const gen = ++generation;
  els.gen = gen;
  els.inspecting = null;
  hydrateState(c);
  buildHeader();
  buildPage();
  await load();
  if (gen === generation) maybeShowOnboarding();
}

function hydrateState(c) {
  const { params, prefs } = c;
  const saved = prefs.get('dash.filters', {}) || {};
  state.view = params.get('view') || prefs.get('view', 'Feed');
  if (!VIEWS.some((v) => v.value === state.view)) state.view = 'Feed';
  state.q = params.has('q') ? (params.get('q') || '') : (saved.q || '');
  state.seasons = new Set(Array.isArray(saved.seasons) ? saved.seasons : []);
  state.companies = new Set(Array.isArray(saved.companies) ? saved.companies : []);
  state.companyMode = hydrateCompanyMode(saved);
  if (!state.q && typeof saved.location === 'string' && saved.location) state.q = saved.location;
  state.minScore = Number(saved.minScore) || 0;
  state.hideRejected = saved.hideRejected !== false;
  state.hideHidden = saved.hideHidden !== false;
  state.sort = hydrateSort(saved.sort);
  c.setParams({ view: state.view });
}

function hydrateCompanyMode(saved) {
  if (saved.companyMode === 'include' || saved.companyMode === 'exclude') return saved.companyMode;
  return Array.isArray(saved.companies) && saved.companies.length ? 'include' : 'exclude';
}

function hydrateSort(sort) {
  const key = SORT_KEYS.has(sort?.key) ? sort.key : 'score';
  const dir = sort?.dir === 1 || sort?.dir === -1 ? sort.dir : -1;
  return { key, dir };
}

function persistFilters() {
  ctx.prefs.set('dash.filters', {
    q: state.q,
    seasons: [...state.seasons],
    companies: [...state.companies],
    companyMode: state.companyMode,
    minScore: state.minScore,
    hideRejected: state.hideRejected,
    hideHidden: state.hideHidden,
    sort: { key: state.sort.key, dir: state.sort.dir },
  });
}

// First-run prompt (mirrors the Streamlit welcome dialog): driven by user_prefs.show_onboarding.
async function maybeShowOnboarding() {
  let status;
  try { status = await ctx.api.get('/api/import/status', { silent: true }); } catch { return; }
  if (!status?.show_onboarding || sessionStorage.getItem('onboarding.skipped')) return;
  dialog(iconText('rocket', 'Welcome to Job Automation Suite!'), (body, dlg) => {
    body.append(
      h('p', 'Set up your personalized job search in minutes: generate your Master CV and filtering rules with an AI model, then paste them in. The Import wizard walks you through it.'),
      h('.row', { style: { marginTop: '1rem', gap: '0.5rem' } },
        button(iconText('file-down', 'Start Import Wizard'), { variant: 'primary', onClick: () => { dlg.close(); ctx.navigate('import'); } }),
        button(iconText('skip-forward', 'Skip for Now'), { onClick: () => { sessionStorage.setItem('onboarding.skipped', '1'); dlg.close(); } }),
        button(iconText('ban', 'Dismiss Forever'), { variant: 'ghost', onClick: async () => { await ctx.api.post('/api/import/prefs', { show_onboarding: false }); dlg.close(); toast('Onboarding dismissed', 'success'); } }),
      ),
    );
  });
}

async function load() {
  const gen = els.gen;
  els.tableWrap.append(h('.skeleton', { style: { height: '200px', margin: '1rem' } }));
  const [jobs, meta] = await Promise.all([ctx.api.get('/api/jobs'), ctx.api.get('/api/meta')]);
  if (gen !== generation) return; // user navigated away while loading
  data = { jobs: jobs.jobs, meta: { ...meta, is_mock: jobs.is_mock, source: jobs.source, generated_at: jobs.generated_at } };
  state.selected = new Set([...state.selected].filter((id) => data.jobs.some((j) => j.id === id)));
  renderSidebar();
  renderBanners();
  renderTable();
  renderToolbars();
}

// ---------------------------------------------------------------- header
function buildHeader() {
  const seg = segmented(VIEWS, state.view, setView);
  const left = seg;
  const right = [
    button(iconText('refresh', 'Refresh'), { variant: 'primary', title: 'Reload data from disk', onClick: async () => { await load(); toast('Data refreshed', 'success'); } }),
    button(iconText('wrench', 'Master CV'), { title: 'Edit Master Template', onClick: () => openEditor('master_cv') }),
    button(iconText('flask', 'Playground'), { title: 'Scratch Pad', onClick: () => openEditor('playground') }),
  ];
  ctx.shell.header(left, right);
}

function setView(v) {
  state.view = v;
  state.selected.clear();
  ctx.setParams({ view: v });
  ctx.prefs.set('view', v);
  renderAllToggles();
  syncCompanyOptions();
  renderTable();
  renderToolbars();
}

function setAllViewFlag(key, value) {
  state[key] = value;
  syncCompanyOptions();
  renderTable();
}

// All-view-only toggles live in the filter bar so the header stays one line.
function renderAllToggles() {
  clear(els.allToggles);
  if (state.view !== 'All') return;
  els.allToggles.append(
    checkbox(iconText('ban', 'Hide Rejected'), state.hideRejected, (v) => setAllViewFlag('hideRejected', v)),
    checkbox(iconText('ghost', 'Hide Hidden'), state.hideHidden, (v) => setAllViewFlag('hideHidden', v)),
  );
}
function openEditor(jobId) { ctx.navigate('cv', { job_id: jobId }); }

// ---------------------------------------------------------------- sidebar
function renderSidebar() {
  const { jobs, meta } = data;
  const count = (s) => jobs.filter((j) => j.status === s).length;
  const saved = jobs.filter((j) => j.saved).length;
  const todo = jobs.filter((j) => j.saved && j.status !== 'Applied').length;
  const avg = jobs.length ? (jobs.reduce((a, j) => a + (j.score || 0), 0) / jobs.length).toFixed(1) : '–';
  const span = postedSpan(jobs);

  const health = [];
  if (meta.drop_restricted) health.push(['trash', h('span', h('b', 'Hard drop'), ' active')]);
  health.push([meta.source === 'GitHub (Live)' ? 'globe' : 'folder-open', h('span', h('b', 'Source: '), meta.source || 'Local Disk')]);
  const b = meta.backup || {};
  health.push(['hard-drive', h('span', h('b', 'DR Backup: '),
    b.status === 'success' ? [icon('check-circle', { cls: 'st-Applied' }), ' ', b.timestamp]
    : b.status === 'No Backup Found' ? [icon('alert-triangle', { cls: 'warn' }), ' no sync detected']
    : [icon('x-circle', { cls: 'st-Rejected' }), ' ', b.status])]);

  ctx.shell.sidebar(
    sbLabel([icon('chart-bar'), ' Quick Insights', meta.is_mock ? [' · ', icon('alert-triangle'), ' mock data'] : null]),
    metricGrid([
      ['Total Jobs', jobs.length], ['Companies', new Set(jobs.map((j) => j.company)).size], [iconText('star', 'Saved'), saved],
      [iconText('check-circle', 'Applied'), count('Applied')], [iconText('mic', 'Interviewing'), count('Interviewing')], [iconText('party', 'Offers'), count('Offer')],
      [iconText('clipboard', 'To apply'), todo, 'Saved but not yet applied'], [iconText('x-circle', 'Rejected'), count('Rejected')], ['Avg Score', avg],
    ]),
    span ? h('.xs.muted', icon('calendar'), ' ', span) : null,
    sbLabel(iconText('settings', 'System Health')),
    h('.sb-lines', health.map(([name, node]) => h('div', icon(name), ' ', node))),
  );
  ctx.shell.foot(meta.generated_at ? `data generated ${new Date(meta.generated_at).toLocaleString()}` : '');
}

// ---------------------------------------------------------------- page body
function buildPage() {
  const { page } = ctx.shell;
  page.classList.add('dash');
  els.banners = h('div');
  els.search = input({ placeholder: 'Search titles, companies, locations…', value: state.q, 'aria-label': 'Search jobs', on: { input: (e) => { state.q = e.target.value; ctx.setParams({ q: state.q }); renderTable(); } } });
  els.seasons = multiSelect({ label: 'Season', icon: 'calendar', selected: state.seasons, onChange: renderTable, emptyText: 'No season data in titles yet' });
  els.companies = multiSelect({
    label: 'Company', icon: 'building', selected: state.companies,
    onChange: renderTable, searchable: true, columns: 3,
    mode: state.companyMode, keepMissing: true,
    onModeChange: (mode) => { state.companyMode = mode; renderTable(); },
    emptyText: 'No companies in this view',
  });
  els.minScore = singleSelect({ label: 'Score', icon: 'trending-up', options: SCORE_FLOOR, value: state.minScore, onChange: (v) => { state.minScore = Number(v) || 0; renderTable(); } });
  els.allToggles = h('.row', { style: { gap: '0.6rem' } });
  els.clearBtn = button(iconText('x', 'Clear'), { variant: 'ghost', cls: 'sm', title: 'Clear all filters', onClick: clearFilters });
  els.caption = h('span.count');
  els.tableWrap = h('.table-wrap.fill');
  els.toolbar1 = h('.card'); els.toolbar2 = h('.card');

  page.append(
    els.banners,
    h('.filter-bar', h('.search', icon('search'), els.search), els.seasons, els.companies, els.minScore, els.allToggles, els.clearBtn, els.caption),
    els.tableWrap,
    els.toolbar1, els.toolbar2,
  );
  renderAllToggles();
}
function hasFilters() { return !!(state.q || state.seasons.size || state.companies.size || state.minScore); }
function clearFilters() {
  state.q = ''; state.seasons.clear(); state.companies.clear(); state.minScore = 0;
  els.search.value = '';
  els.minScore.set(0);
  els.seasons.refresh(); els.companies.refresh(); ctx.setParams({ q: null });
  persistFilters();
  renderTable();
}
function renderBanners() {
  clear(els.banners);
  if (data.meta.is_mock) els.banners.append(alert('warn', '[INTERNAL_TEST_STUB] — using generated mock data for UI testing.'));
  else if (data.meta.scraper_running) els.banners.append(alert('info', 'Scraper in progress: the background engine is searching for new listings. Refresh in a few minutes.'));

  const seasonOrder = { Spring: 1, Summer: 2, Fall: 3, Winter: 4 };
  const seasons = [...new Set(data.jobs.map((j) => j.Season_Display).filter((s) => s && s !== 'Other'))]
    .sort((a, b) => { const [sa, ya] = a.split(' '), [sb, yb] = b.split(' '); return (ya || '').localeCompare(yb || '') || (seasonOrder[sa] || 9) - (seasonOrder[sb] || 9); });
  els.seasons.setOptions(seasons);
  syncCompanyOptions();
}

// ---------------------------------------------------------------- filtering (mirrors dashboard.py)
function jobMatchesQuery(job, q) {
  const needle = (q || '').trim().toLowerCase();
  if (!needle) return true;
  const fields = [job.title, job.company, job.location, job.Season_Display, job.status, abbrevLocation(job.location), job.salary_display];
  return fields.some((s) => String(s || '').toLowerCase().includes(needle));
}

// View-only: omit search/season/score/company so hidden companies stay checkable.
function jobsInView() {
  let rows = data.jobs;
  switch (state.view) {
    // Ghost-job gating (2026-12-05): postings the employer no longer lists never surface in
    // Feed/Shortlist even at the top of score sort; they stay visible in All with the closed badge.
    case 'Feed': return rows.filter((j) => j.status === 'New' && !j.saved && !isSourceClosed(j));
    case 'Shortlist': return rows.filter((j) => j.saved && ['New', 'Saved'].includes(j.status) && !isSourceClosed(j));
    case 'Tracking': return rows.filter((j) => ['Applied', 'Interviewing', 'Offer'].includes(j.status));
    default:
      if (state.hideRejected) rows = rows.filter((j) => j.status !== 'Rejected');
      if (state.hideHidden) rows = rows.filter((j) => j.status !== 'Hidden');
      return rows;
  }
}

function matchesCompanyFilter(job) {
  if (!state.companies.size) return true;
  const hit = state.companies.has(job.company);
  return state.companyMode === 'exclude' ? !hit : hit;
}

function companyCounts(jobs) {
  const counts = new Map();
  for (const job of jobs) {
    const name = job.company;
    if (!name) continue;
    counts.set(name, (counts.get(name) || 0) + 1);
  }
  return counts;
}

function rankCompanyOptions(counts) {
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([value, count]) => ({ value, label: value, count }));
}

function companyFilterOptions() {
  const counts = companyCounts(jobsInView());
  for (const name of state.companies) {
    if (name && !counts.has(name)) counts.set(name, 0);
  }
  return rankCompanyOptions(counts);
}

function syncCompanyOptions() {
  els.companies?.setOptions(companyFilterOptions());
}

function sortJobs(rows) {
  const { key, dir } = state.sort;
  return [...rows].sort((a, b) => {
    if (key === 'date_posted') return comparePosted(a, b, dir);
    const missing = key === 'salary_min' ? 0 : '';
    const av = a[key] ?? missing, bv = b[key] ?? missing;
    return (typeof av === 'number' ? av - bv : String(av).localeCompare(String(bv))) * dir;
  });
}

function visibleJobs() {
  let rows = jobsInView().filter((j) => jobMatchesQuery(j, state.q));
  if (state.seasons.size) rows = rows.filter((j) => state.seasons.has(j.Season_Display));
  rows = rows.filter(matchesCompanyFilter);
  if (state.minScore) rows = rows.filter((j) => (j.score || 0) >= state.minScore);
  return sortJobs(rows);
}

// ---------------------------------------------------------------- table
const COLS = [
  { key: 'sel', label: '', cls: 'sel' }, { key: 'url', label: icon('external-link'), cls: 'link' },
  { key: 'salary_min', label: 'Pay', cls: 'pay', sortable: true },
  { key: 'title', label: 'Title', cls: 'title', sortable: true },
  { key: 'company', label: 'Company', cls: 'company', sortable: true }, { key: 'location', label: 'Loc', title: 'Location', cls: 'location', sortable: true },
  { key: 'date_posted', label: 'Posted', cls: 'date', sortable: true },
];
function renderTable() {
  persistFilters();
  const rows = visibleJobs();
  const maxScore = Math.max(1, ...data.jobs.map((j) => j.score || 0));
  els.caption.innerHTML = `<b>${rows.length}</b> of ${data.jobs.length}`;
  els.clearBtn.hidden = !hasFilters();
  clear(els.tableWrap);
  if (!rows.length) { els.tableWrap.append(h('.empty', state.view === 'Feed' ? iconText('party', 'Inbox zero — no new jobs to review.') : 'No jobs match the current filters.')); renderToolbars(); return; }

  const showStatus = state.view === 'Tracking' || state.view === 'All';
  const showMob = data.meta.mobility_enabled;
  const cols = [...COLS];
  if (showStatus) cols.push({ key: 'status', label: 'Status', cls: 'status', sortable: true });
  if (showMob) cols.push({ key: 'mobility', label: 'Mobility', cls: 'mob' });
  cols.push({ key: 'score', label: 'Score', title: 'Score (pie) · skill matches (center)', cls: 'score', sortable: true });

  const allSel = rows.length && rows.every((j) => state.selected.has(j.id));
  const thead = h('thead', h('tr', cols.map((c) => c.key === 'sel'
    ? h('th.sel', h('input', { type: 'checkbox', checked: allSel, title: 'Select all visible', on: { change: (e) => { rows.forEach((j) => e.target.checked ? state.selected.add(j.id) : state.selected.delete(j.id)); renderTable(); renderToolbars(); } } }))
    : h(`th.${c.cls}${c.sortable ? '.sortable' : ''}`, { title: c.title, on: c.sortable ? { click: () => { state.sort = state.sort.key === c.key ? { key: c.key, dir: -state.sort.dir } : { key: c.key, dir: (c.key === 'score' || c.key === 'salary_min') ? -1 : 1 }; renderTable(); } } : undefined },
        c.key === 'url' ? icon('external-link') : c.label, state.sort.key === c.key ? h('span.arrow', icon(state.sort.dir < 0 ? 'chevron-down' : 'chevron-up')) : null))));

  const tbody = h('tbody');
  for (const j of rows) {
    const selected = state.selected.has(j.id);
    const tr = h('tr', { 'aria-selected': String(selected), on: { click: (e) => { if (e.target.closest('a,input,button')) return; toggle(j.id); } } },
      h('td.sel', h('input', { type: 'checkbox', checked: selected, on: { change: () => toggle(j.id) } })),
      postingLinkCell(j),
      payCell(j),
      titleCell(j),
      h('td.company', { title: j.company }, j.company),
      h('td.location', { title: j.location }, abbrevLocation(j.location)),
      h('td.date', { title: postedRaw(j) || UNKNOWN_POSTED }, fmtPosted(j)),
      showStatus ? h(`td.status.st-${j.status}`, statusLabel(j.status)) : null,
      showMob ? h('td.mob', MOBILITY[j.restriction_data?.mobility_status] ? iconText(...MOBILITY[j.restriction_data.mobility_status]) : '') : null,
      fitCell(j, maxScore),
    );
    tbody.append(tr);
  }
  els.tableWrap.append(h('table.jobs', thead, tbody));
}

function titleTooltip(job) {
  const base = job.title || '';
  return isSourceClosed(job) ? `${base} — ${CLOSED_LISTING}` : base;
}

function titleCell(job) {
  const closed = isSourceClosed(job);
  return h('td.title', { title: titleTooltip(job) },
    titleNodes(job.title),
    closed ? [' ', h('span.xs.muted', icon('ban', { cls: 'warn', title: CLOSED_LISTING }), ' ', CLOSED_LISTING)] : null,
  );
}

function postingLinkCell(job) {
  const closed = isSourceClosed(job);
  const href = job.url;
  if (closed && !href) {
    return h('td.link', { title: CLOSED_LISTING }, icon('ban', { cls: 'warn', title: CLOSED_LISTING }));
  }
  const label = closed ? 'Closed listing (reference)' : 'Open posting';
  return h('td.link', h('a', {
    href, target: '_blank', rel: 'noopener noreferrer',
    title: closed ? CLOSED_LISTING : 'Open posting',
    'aria-label': label,
  }, icon(closed ? 'ban' : 'external-link', closed ? { cls: 'warn' } : undefined)));
}

function compactPay(job) {
  const display = String(job.salary_display || '').trim();
  if (!display || display.toUpperCase() === 'N/A') return 'N/A';
  if (display.length <= 9) return display;
  return payMidpoint(job) || display;
}

function payMidpoint(job) {
  const min = Number(job.salary_min);
  const max = Number(job.salary_max);
  const hasMin = Number.isFinite(min);
  const hasMax = Number.isFinite(max);
  if (!hasMin && !hasMax) return '';
  const n = hasMin && hasMax ? (min + max) / 2 : (hasMin ? min : max);
  if (!(n > 0)) return '';
  const k = n >= 1000 ? Math.round(n / 1000) : Math.round(n);
  return `${k}k`;
}

function payCell(job) {
  const text = compactPay(job);
  return h(text === 'N/A' ? 'td.pay.na' : 'td.pay', { title: job.salary_display || 'N/A' }, text);
}

function fitCell(job, maxScore) {
  const n = job.score || 0;
  const pct = Math.max(0, Math.min(100, Math.round((100 * n) / maxScore)));
  const skills = matchedSkills(job);
  const count = skills.length;
  const pie = h('.score-pie', { 'aria-hidden': 'true' });
  pie.style.setProperty('--p', `${pct}%`);
  const btn = h('button.fit-btn', {
    type: 'button',
    title: `Score ${n} · ${count} skills${skills.length ? ': ' + skills.join(', ') : ''}`,
    'aria-label': `Score ${n}, ${count} matched skills`,
    'aria-pressed': String(els.inspecting === job.id),
    on: { click: (e) => openBreakdown(job, e) },
  }, pie, h('span.fit-count', String(count)));
  return h('td.score', btn);
}
function toggle(id) { state.selected.has(id) ? state.selected.delete(id) : state.selected.add(id); renderTable(); renderToolbars(); }

const USPS = new Set('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC'.split(' '));
const CA_PROVINCES = new Set('ON BC QC AB MB SK NS NB PE NL NT YT NU'.split(' '));
const US_STATES = {
  alabama: 'AL', alaska: 'AK', arizona: 'AZ', arkansas: 'AR', california: 'CA',
  colorado: 'CO', connecticut: 'CT', delaware: 'DE', florida: 'FL', georgia: 'GA',
  hawaii: 'HI', idaho: 'ID', illinois: 'IL', indiana: 'IN', iowa: 'IA',
  kansas: 'KS', kentucky: 'KY', louisiana: 'LA', maine: 'ME', maryland: 'MD',
  massachusetts: 'MA', michigan: 'MI', minnesota: 'MN', mississippi: 'MS',
  missouri: 'MO', montana: 'MT', nebraska: 'NE', nevada: 'NV', 'new hampshire': 'NH',
  'new jersey': 'NJ', 'new mexico': 'NM', 'new york': 'NY', 'north carolina': 'NC',
  'north dakota': 'ND', ohio: 'OH', oklahoma: 'OK', oregon: 'OR', pennsylvania: 'PA',
  'rhode island': 'RI', 'south carolina': 'SC', 'south dakota': 'SD', tennessee: 'TN',
  texas: 'TX', utah: 'UT', vermont: 'VT', virginia: 'VA', washington: 'WA',
  'west virginia': 'WV', wisconsin: 'WI', wyoming: 'WY', 'district of columbia': 'DC',
};
const COUNTRIES = {
  'united states': 'US', usa: 'US', 'united kingdom': 'UK', 'great britain': 'UK',
  england: 'UK', canada: 'CA', germany: 'DE', france: 'FR', india: 'IN',
  australia: 'AU', netherlands: 'NL', singapore: 'SG', ireland: 'IE', israel: 'IL',
  belgium: 'BE', denmark: 'DK', cyprus: 'CY', 'new zealand': 'NZ',
  'saudi arabia': 'SA', 'north america': 'NA',
};
const CITIES = [
  ['huntington beach', 'CA'], ['district of columbia', 'DC'], ['san francisco', 'CA'],
  ['new york city', 'NY'], ['los angeles', 'CA'], ['mountain view', 'CA'],
  ['el segundo', 'CA'], ['costa mesa', 'CA'], ['long beach', 'CA'],
  ['santa clara', 'CA'], ['menlo park', 'CA'], ['foster city', 'CA'],
  ['palo alto', 'CA'], ['washington dc', 'DC'], ['redwood city', 'CA'],
  ['sf office', 'CA'], ['san mateo', 'CA'], ['sao paulo', 'BR'], ['são paulo', 'BR'],
  ['sao paolo', 'BR'], ['bay area', 'CA'], ['san jose', 'CA'], ['tel aviv', 'IL'],
  ['new york', 'NY'], ['sunnyvale', 'CA'], ['cupertino', 'CA'],
  ['emeryville', 'CA'], ['hawthorne', 'CA'], ['alameda', 'CA'],
  ['fremont', 'CA'], ['oakland', 'CA'], ['berkeley', 'CA'],
  ['irvine', 'CA'], ['seattle', 'WA'], ['redmond', 'WA'],
  ['bellevue', 'WA'], ['kirkland', 'WA'], ['everett', 'WA'],
  ['chicago', 'IL'], ['austin', 'TX'], ['denver', 'CO'],
  ['boulder', 'CO'], ['broomfield', 'CO'], ['atlanta', 'GA'],
  ['miami', 'FL'], ['jacksonville', 'FL'], ['boston', 'MA'],
  ['malmö', 'SE'], ['malmo', 'SE'], ['lisbon', 'PT'],
  ['helsinki', 'FI'], ['stockholm', 'SE'], ['belgrade', 'RS'],
  ['milan', 'IT'], ['minsk', 'BY'], ['pune', 'IN'],
  ['oslo', 'NO'], ['israel', 'IL'], ['dallas', 'TX'], ['detroit', 'MI'],
  ['raleigh', 'NC'], ['melbourne', 'AU'], ['zurich', 'CH'], ['zürich', 'CH'],
  ['san leandro', 'CA'], ['ottawa', 'ON'], ['riyadh', 'SA'], ['nyc', 'NY'],
  ['tlv', 'IL'], ['uae', 'AE'], ['la', 'CA'], ['sf', 'CA'],
].sort((a, b) => b[0].length - a[0].length);

function abbrevLocation(raw) {
  if (!raw) return '';
  const text = String(raw);
  if (/remote/i.test(text)) return 'RM';
  if (/hybrid/i.test(text)) return 'HY';
  if (/in-?office|on-?site/i.test(text)) return 'IO';
  const us = text.match(/\bUS-([A-Z]{2})\b/i);
  if (us && USPS.has(us[1].toUpperCase())) return us[1].toUpperCase();
  const tokens = locationTokens(text);
  const words = tokens.flatMap((t) => t.split(/\s+/)).filter(Boolean);
  return lookupCity(text) || lookupRegion(words) || lookupCountry(tokens) || lookupTwoLetter(words);
}

function locationTokens(text) {
  return text.split(/[,;/|()]+|\s+-\s+|-|_/).map((t) => t.trim()).filter(Boolean);
}

function lookupCity(text) {
  const lower = text.toLowerCase();
  for (const [needle, code] of CITIES) {
    if (needle.length <= 3) {
      if (new RegExp(`(^|[^a-z])${needle}([^a-z]|$)`).test(lower)) return code;
    } else if (lower.includes(needle)) return code;
  }
  return '';
}

function lookupRegion(tokens) {
  for (const raw of tokens.slice().reverse()) {
    const up = raw.toUpperCase();
    if (USPS.has(up)) return up;
    if (US_STATES[raw.toLowerCase()]) return US_STATES[raw.toLowerCase()];
    if (CA_PROVINCES.has(up)) return up;
  }
  return '';
}

function lookupCountry(tokens) {
  for (const raw of tokens.slice().reverse()) {
    const lower = raw.toLowerCase();
    if (lower === 'us') return 'US';
    const code = COUNTRIES[lower];
    if (code) return code;
  }
  return '';
}

function lookupTwoLetter(tokens) {
  for (const raw of tokens.slice().reverse()) {
    if (!/^[A-Za-z]{2}$/.test(raw)) continue;
    const up = raw.toUpperCase();
    if (USPS.has(up) || CA_PROVINCES.has(up)) return up;
  }
  return '';
}

function matchedSkills(job) {
  const t = job.matched_tiers || {};
  return [...(t.tier1 || []), ...(t.tier2 || []), ...(t.tier3 || [])];
}

function openBreakdown(job, e) {
  e.stopPropagation();
  if (els.inspecting === job.id && ctx.shell.inspector.isOpen()) {
    ctx.shell.inspector.close();
    return;
  }
  const gen = els.gen;
  const id = job.id;
  els.inspecting = id;
  ctx.shell.inspector.open(
    iconText('trending-up', `Score ${job.score ?? ''}`),
    breakdownBody(job),
    () => { if (gen !== generation || els.inspecting !== id) return; els.inspecting = null; renderTable(); },
  );
  renderTable();
}

function breakdownBody(job) {
  const restriction = job.restriction_data?.restricted
    ? alert('error', `Restriction: ${job.restriction_data.reason}`)
    : null;
  return [
    h('div', titleNodes(job.title)),
    isSourceClosed(job) ? h('p.small.muted', icon('ban', { cls: 'warn' }), ' ', CLOSED_LISTING) : null,
    h('p.small.muted', job.company || ''),
    h('p.small.muted', job.location || ''),
    h('p.small', 'Pay ', h('b', job.salary_display || 'N/A')),
    ...(job.matched_projects?.length
      ? [
          h('p.tier-label', 'Matching projects'),
          ...job.matched_projects.map((p) => h('div',
            h('b', p.name),
            (p.hits || []).map((s) => h('span.pill', String(s).toLowerCase())),
          )),
        ]
      : [h('p.muted', 'No Master CV project strongly overlaps this JD')]),
    ...tierBlocks(job.matched_tiers || {}),
    restriction,
  ];
}

function tierBlocks(tiers) {
  const keys = ['tier1', 'tier2', 'tier3'].filter((k) => tiers[k]?.length);
  if (!keys.length) return [h('p.muted', 'No matched skills')];
  return keys.map((k) => h('div',
    h('p.tier-label', k.replace('tier', 'Tier ')),
    tiers[k].map((s) => h('span.pill', s.toLowerCase())),
  ));
}

// ---------------------------------------------------------------- toolbars (mirror dashboard.py actions)
function renderToolbars() {
  const ids = [...state.selected];
  const n = ids.length;
  const one = n === 1 ? data.jobs.find((j) => j.id === ids[0]) : null;
  clear(els.toolbar1); clear(els.toolbar2);

  const statusSel = select(STATUS_OPTIONS, 'Applied', { disabled: !n });
  const anySaved = ids.some((id) => data.jobs.find((j) => j.id === id)?.saved);
  els.toolbar1.append(h('.toolbar',
    h(`span.count${n ? '' : '.dim'}`, `${n} Selected`),
    button(anySaved ? iconText('star', 'Unsave', { cls: 'starred' }) : iconText('star', 'Save'), { disabled: !n, cls: 'block', onClick: () => mutate({ ids, action: 'toggle_save' }, anySaved ? 'Removed from shortlist' : 'Saved to shortlist') }),
    button(iconText('ban', 'Hide'), { disabled: !n, cls: 'block', onClick: () => mutate({ ids, action: 'hide' }, 'Hidden') }),
    statusSel,
    button('Update Status', { variant: 'primary', disabled: !n, cls: 'block', onClick: () => mutate({ ids, action: 'set_status', status: statusSel.value }, `Status set to ${statusSel.value}`) }),
  ));

  if (one) {
    const hasCv = !!one.resume;
    els.toolbar2.append(h('.toolbar.two',
      h('.row', h('span', icon('file-pen'), ' ', titleNodes(one.title)), h('span.muted.small', `· ${one.company}`), hasCv ? h('span.pill', icon('file-text'), ' ', one.resume) : null),
      button(hasCv ? iconText('file-text', 'View / Edit Resume') : iconText('file-pen', 'Create Resume'), { variant: 'primary', cls: 'block', onClick: () => openEditor(one.id) }),
    ));
  } else {
    els.toolbar2.append(h('.toolbar.two',
      h('span.muted', icon('file-pen'), ' ', n > 1 ? 'Select only 1 job to view or create a resume' : 'Select a job to view or create a resume'),
      button(iconText('file-pen', 'Create Resume'), { variant: 'primary', disabled: true, cls: 'block' }),
    ));
  }
}
async function mutate(body, msg) {
  await ctx.api.patch('/api/tracking', body);
  toast(msg, 'success');
  state.selected.clear();
  await load();
}
