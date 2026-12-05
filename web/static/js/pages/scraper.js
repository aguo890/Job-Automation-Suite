// Scraper: header (title + Run button) · sidebar (lock/last-run status) · live NDJSON log · history · preview.
// Flow mirrors the legacy Streamlit Scraper page (job-scraping-app/pages/2_*_Scraper.py); the run itself happens
// server-side (POST /api/scraper/run).
import { h, clear, button, sbLabel, toast, alert, icon, iconText, titleNodes } from '../ui.js';

const BUSY_TITLE = 'A scraping run is currently in progress (Global Lock active).';
const MOBILITY = { FRIENDLY: ['ok', 'Friendly'], RESTRICTED: ['bad', 'Restricted'] };
const MOBILITY_NEUTRAL = ['warn', 'Neutral'];
/** status-head icon per run state: '' (running) | 'complete' | 'error'. */
const STATE_ICON = { '': ['loader', 'spin'], complete: ['check-circle', 'ok'], error: ['x-circle', 'bad'] };
const SB_INDENT = '\u00a0'.repeat(4);
const PREVIEW_LIMIT = 15;

let ctx, els = {};
let data = { status: {}, history: [], jobs: [], meta: {} };
let stream = null; // AbortController of the in-flight NDJSON reader
let gen = 0;       // mount generation; async work from a previous mount must not touch the shell

export async function mount(c) {
  ctx = c;
  const g = ++gen;
  ctx.shell.page.classList.add('scroll');
  buildHeader();
  buildPage();
  await load(g);
  // A run started earlier (or from another tab) is still streamable: re-attach instead of starting over.
  if (g === gen && data.status.active_run_id) attach(data.status.active_run_id);
}

export function unmount() {
  gen++;
  if (stream) stream.abort();
  stream = null;
}

async function load(g = gen) {
  const [status, history, jobs, meta] = await Promise.all([
    ctx.api.get('/api/scraper/status'), ctx.api.get('/api/scraper/history'), ctx.api.get('/api/jobs'), ctx.api.get('/api/meta'),
  ]);
  if (g !== gen) return;
  data = { status, history: history.runs, jobs: jobs.jobs, meta };
  renderRunButton();
  renderSidebar();
  renderHistory();
  renderPreview();
}

async function refreshStatus() {
  const g = gen;
  const status = await ctx.api.get('/api/scraper/status');
  if (g !== gen) return;
  data.status = status;
  renderRunButton();
  renderSidebar();
}

// ---------------------------------------------------------------- header
function buildHeader() {
  els.runBtn = h('span');
  const left = h('div', h('h2', iconText('wrench', 'Scraper Controls')), h('.small.muted', 'Trigger a manual scraping run across all configured companies.'));
  ctx.shell.header(left, els.runBtn);
}
function renderRunButton() {
  clear(els.runBtn);
  const busy = data.status.running || !!stream;
  els.runBtn.append(busy
    ? button(iconText('rocket', 'Scraper Busy...'), { variant: 'primary', disabled: true, title: BUSY_TITLE })
    : button(iconText('rocket', 'Run Scraper Now'), { variant: 'primary', onClick: runScraper }));
}

// ---------------------------------------------------------------- sidebar
const isSuccess = (status) => String(status || '').startsWith('Success');
const outcomeIcon = (status) => (isSuccess(status) ? icon('check-circle', { cls: 'ok' }) : icon('x-circle', { cls: 'bad' }));

function renderSidebar() {
  const { status, history } = data;
  const last = history[0];
  const since = status.lock_since ? new Date(status.lock_since) : null;
  const sinceTxt = since && !isNaN(since) ? since.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' }) : 'now';
  const lines = [
    h('div', icon('circle-dot', { cls: status.running ? 'warn' : 'ok' }), ' ', h('b', 'Lock:'), status.running ? ` running since ${sinceTxt}` : ' idle'),
    last
      ? h('div', icon('clock'), ' ', h('b', 'Last run:'), ` ${last.timestamp}`, h('br'), SB_INDENT, outcomeIcon(last.status), ` ${last.status}`)
      : h('div', icon('clock'), ' ', h('b', 'Last run:'), ' none yet'),
    h('div', icon('scroll'), ' ', h('b', 'History:'), ` ${history.length} run${history.length === 1 ? '' : 's'}`),
  ];
  ctx.shell.sidebar(sbLabel(iconText('settings', 'Scraper')), h('.sb-lines', lines));
}

// ---------------------------------------------------------------- page body
function buildPage() {
  els.statusCard = h('.card.scrape-status.hidden');
  els.historyBody = h('div');
  els.previewBody = h('div');
  ctx.shell.page.append(
    els.statusCard,
    h('section.scrape-section', h('h3', iconText('scroll', 'Scraping History')), h('.card', els.historyBody)),
    h('section.scrape-section',
      h('h3', iconText('shield', 'Latest High-Signal Discoveries')),
      h('.small.muted', 'Immediate mobility preview of the most recently ingested roles.'),
      els.previewBody),
    alert('info', 'Once finished, head back to the ', dashboardLink(), ' to view your updated job feed.'),
  );
}
const dashboardLink = () => h('a', { href: '#/dashboard' }, 'Dashboard');

// ---------------------------------------------------------------- run flow
function showStatusCard(label) {
  clear(els.statusCard).classList.remove('hidden');
  els.stateIcon = icon('loader', { cls: 'spin' });
  els.statusLabel = h('span.status-label', label);
  els.statusHead = h('.status-head', { dataset: { state: '' } }, els.stateIcon, els.statusLabel);
  els.statusNotes = h('.status-notes.small.muted');
  els.log = h('pre.log', 'Starting...');
  els.result = h('div');
  els.statusCard.append(els.statusHead, els.statusNotes, els.log, els.result);
}
/** state: '' (running, spinning loader) | 'complete' | 'error'. The icon is only swapped on a state change. */
function setStatus(label, state = '') {
  els.statusLabel.textContent = label;
  if (els.statusHead.dataset.state === state) return;
  els.statusHead.dataset.state = state;
  const [name, cls] = STATE_ICON[state] || STATE_ICON[''];
  els.stateIcon.replaceWith(els.stateIcon = icon(name, { cls }));
}
function appendLog(line) {
  if (els.log.dataset.started !== '1') { els.log.textContent = ''; els.log.dataset.started = '1'; }
  els.log.append(document.createTextNode(line + '\n'));
  els.log.scrollTop = els.log.scrollHeight;
}

async function runScraper() {
  // `?companies=A,B` scopes the run (maps to main.py --companies); the plain button sends none = all companies.
  const companies = (ctx.params.get('companies') || '').trim() || undefined;
  showStatusCard('Initializing Engine...');
  if (companies) els.statusNotes.append(h('span.pill', iconText('filter', `Filter: ${companies}`)));
  stream = new AbortController();
  renderRunButton();
  let runId;
  try {
    ({ run_id: runId } = await ctx.api.post('/api/scraper/run', companies ? { companies } : {}));
  } catch (e) {
    stream = null;
    setStatus('Scraping Failed!', 'error');
    els.result.append(alert('error', e.detail || e.message));
    await refreshStatus();
    return;
  }
  await attach(runId, stream);
}

/** Follow a run's NDJSON stream until its `done` event; then log the outcome and refresh the page data. */
async function attach(runId, controller = null) {
  if (!controller) { controller = new AbortController(); stream = controller; showStatusCard('Initializing Engine...'); renderRunButton(); }
  let result = null;
  try {
    const res = await fetch(`/api/scraper/run/${encodeURIComponent(runId)}/stream`, { signal: controller.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    setStatus('Ensuring active connections and locks...');
    result = await readNdjson(res.body, (evt) => {
      if (evt.type === 'log') { setStatus('Scraping in progress...'); appendLog(evt.line); }
    });
  } catch (e) {
    if (controller.signal.aborted) return; // page unmounted; the run continues server-side
    setStatus('Scraping Failed!', 'error');
    els.result.append(alert('error', e.message));
    toast(`Scraper stream failed — ${e.message}`, 'error', 5000);
  } finally {
    if (stream === controller) stream = null;
  }
  if (controller.signal.aborted) return;
  if (!result) { await refreshStatus(); return; }
  finishRun(result);
  await load();
}

/** Parse a newline-delimited JSON body; onEvent gets every event; resolves with the `done` result (or null). */
async function readNdjson(body, onEvent) {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buf = '', done = null;
  for (;;) {
    const { value, done: eof } = await reader.read();
    if (eof) break;
    buf += decoder.decode(value, { stream: true });
    let nl;
    while ((nl = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, nl).trim(); buf = buf.slice(nl + 1);
      if (!line) continue;
      const evt = JSON.parse(line);
      if (evt.type === 'done') done = evt.result || {};
      else onEvent(evt);
    }
  }
  return done;
}

function finishRun(result) {
  const ok = String(result.status || '').includes('Success');
  clear(els.result);
  if (ok) {
    setStatus('Scraping Complete!', 'complete');
    els.result.append(
      alert('success', 'Scraping Complete!'),
      h('.result-metrics',
        h('.metric', h('.label', 'Ingested (Raw)'), h('.value', result.ingested ?? 0)),
        h('.metric', h('.label', 'Matches Your Filters'), h('.value', result.processed ?? 0))),
    );
    toast('Scraping Complete!', 'success');
  } else {
    setStatus('Scraping Failed!', 'error');
    els.result.append(alert('error', result.status));
  }
}

// ---------------------------------------------------------------- history
function renderHistory() {
  clear(els.historyBody);
  const runs = data.history;
  if (!runs.length) { els.historyBody.append(alert('info', 'No historical runs found. Trigger a scrape to see results here.')); return; }
  const thead = h('thead', h('tr', h('th.run-date', 'Run Date'), h('th.num', 'Jobs Found'), h('th.num', 'Duration (s)'), h('th.run-status', 'Status')));
  const tbody = h('tbody', runs.map((r) => h('tr',
    h('td.run-date', r.timestamp),
    h('td.num', r.jobs_found),
    h('td.num', Number(r.duration_seconds || 0).toFixed(2)),
    h(`td.run-status${isSuccess(r.status) ? '.ok' : '.bad'}`, { title: r.status }, r.status),
  )));
  els.historyBody.append(h('.table-wrap.history', h('table.jobs.history', thead, tbody)));
}

// ---------------------------------------------------------------- discovery preview (top 15 by date_posted desc)
/** Non-dict / unknown restriction data falls back to the neutral marker. */
function mobilityIcon(res) {
  const status = res && typeof res === 'object' ? res.mobility_status : undefined;
  const [cls, label] = MOBILITY[status] || MOBILITY_NEUTRAL;
  return icon('circle-dot', { cls, title: label });
}
function flattenSkills(tiers) {
  if (typeof tiers === 'string') { try { tiers = JSON.parse(tiers); } catch { return []; } }
  return tiers && typeof tiers === 'object' ? Object.values(tiers).flat().filter(Boolean) : [];
}
function renderPreview() {
  clear(els.previewBody);
  if (!data.jobs.length) { els.previewBody.append(alert('info', 'Ingest some jobs to see the discovery preview.')); return; }
  const showMob = !!data.meta.mobility_enabled;
  const rows = [...data.jobs]
    .sort((a, b) => String(b.date_posted || '').localeCompare(String(a.date_posted || '')))
    .slice(0, PREVIEW_LIMIT);
  const thead = h('thead', h('tr',
    showMob ? h('th.mobi', { title: 'Mobility: Friendly | Neutral | Restricted' }, icon('shield')) : null,
    h('th.link', 'Link'), h('th.score-n', 'Score'), h('th.title', 'Title'), h('th.company', 'Company'), h('th.location', 'Location'), h('th.skills', 'Matched Skills')));
  const tbody = h('tbody', rows.map((j) => {
    const skills = flattenSkills(j.matched_tiers);
    return h('tr',
      showMob ? h('td.mobi', mobilityIcon(j.restriction_data)) : null,
      h('td.link', h('a', { href: j.url, target: '_blank', rel: 'noopener noreferrer' }, 'Link')),
      h('td.score-n', Math.round(j.score || 0)),
      h('td.title', { title: j.title }, titleNodes(j.title)),
      h('td.company', { title: j.company }, j.company),
      h('td.location', { title: j.location }, j.location),
      h('td.skills', { title: skills.join(', ') }, skills.slice(0, 5).map((s) => h('span.pill', String(s).toLowerCase())), skills.length > 5 ? h('span.xs.faint', `+${skills.length - 5}`) : null),
    );
  }));
  els.previewBody.append(
    h('.table-wrap.preview', h('table.jobs.preview', thead, tbody)),
    h('.small.muted', icon('lightbulb'), ' Full details and filtering controls are available on the main ', dashboardLink(), '.'),
  );
}
