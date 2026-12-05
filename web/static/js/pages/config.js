// Configuration: six tabs (segmented control, persisted in ?tab=) over filtering.yaml,
// companies.yaml and ai_config.yaml. Controls/labels mirror the Streamlit Configuration page;
// every write goes through /api/config/* (same helpers as the Streamlit page).
import { h, clear, button, segmented, field, input, select, sbLabel, metricGrid, toast, alert, dialog, icon, iconText } from '../ui.js';

// `icon` names come from icons.js; labels are built per render so the svg nodes are never shared.
const TABS = [
  { value: 'scraping',     icon: 'network',  label: 'Scraping Rules',  save: 'Save Scraping Rules' },
  { value: 'ai',           icon: 'brain',    label: 'AI & Prompts',    save: 'Save AI Settings' },
  { value: 'system',       icon: 'monitor',  label: 'System Options',  save: 'Save System Settings' },
  { value: 'companies',    icon: 'building', label: 'Companies',       save: 'Save Company Management' },
  { value: 'restrictions', icon: 'shield',   label: 'Restrictions',    save: 'Save Restrictions' },
  { value: 'data',         icon: 'siren',    label: 'Data Management', save: null },
];
const DEFAULT_PROMPT = 'You are an expert resume writer...';
const KEY_STORE = 'jobsuite.session_api_key'; // sessionStorage only — never sent to the server
const COMPANY_FILTERS = [['All', null], ['Verified', 'verified'], ['Pending', 'pending'], ['Error (Review Needed)', 'error']];

class UserError extends Error {}

let ctx, active = 'scraping';
let cfg = {}, companies = { companies: [], target_companies: [], exclude_companies: [], ats_options: [] }, ai = {}, env = {};
let els = {}, panels = {}, savers = {}, saving = false;

export async function mount(c) {
  ctx = c;
  els = {}; panels = {}; savers = {};
  ctx.shell.page.classList.add('scroll');
  active = TABS.some((t) => t.value === ctx.params.get('tab')) ? ctx.params.get('tab') : 'scraping';
  ctx.setParams({ tab: active });

  renderHeader();
  els.tabs = segmented(TABS.map((t) => ({ value: t.value, label: iconText(t.icon, t.label) })), active, (v) => { active = v; ctx.setParams({ tab: v }); showTab(); });
  els.host = h('.cfg-panels', h('.skeleton', { style: { height: '260px' } }));
  ctx.shell.page.append(h('.cfg-tabbar', els.tabs), els.host);

  [cfg, companies, ai, env] = await Promise.all([
    ctx.api.get('/api/config/filtering'), ctx.api.get('/api/config/companies'),
    ctx.api.get('/api/config/ai'), ctx.api.get('/api/config/env'),
  ]);
  clear(els.host);
  renderSidebar();
  showTab();
}

export function unmount() { els = {}; panels = {}; savers = {}; }

// ---------------------------------------------------------------- header / tabs / sidebar
function renderHeader() {
  const tab = TABS.find((t) => t.value === active);
  const left = h('div', h('h2', iconText('settings', 'Configuration')), h('.small.muted', 'Manage your job automation rules, AI prompts, and system preferences.'));
  const right = tab.save ? [button(iconText('save', tab.save), { variant: 'primary', onClick: () => runSave(active) })] : [];
  ctx.shell.header(left, right);
}

function showTab() {
  for (const p of Object.values(panels)) p.hidden = true;
  if (!panels[active]) { panels[active] = BUILDERS[active](); els.host.append(panels[active]); }
  panels[active].hidden = false;
  renderHeader();
}

/** Rebuild one tab from the freshly loaded data (used after a save that changes row identity). */
function rebuild(tab) {
  panels[tab]?.remove(); delete panels[tab]; delete savers[tab];
  if (active === tab) showTab();
}

async function runSave(tab) {
  if (saving || !savers[tab]) return;
  saving = true;
  const btn = ctx.shell.page.parentElement.querySelector('.page-header .right .btn');
  if (btn) btn.disabled = true;
  try { await savers[tab](); }
  catch (e) {
    if (e instanceof UserError) toast(e.message, 'error');
    else if (!e?.status) console.error(e); // ApiError is already toasted by api.js
  } finally { saving = false; if (btn) btn.disabled = false; }
}

const bold = (v) => h('b', String(v));
function renderSidebar() {
  const t = cfg.titles || {}, tiered = cfg.tiered_skills || {}, loc = cfg.locations || {}, re = cfg.restrictions || {};
  const n = (a) => (Array.isArray(a) ? a.length : 0);
  const cos = companies.companies || [];
  const st = (s) => cos.filter((c) => c.status === s).length;
  const keySrc = ai.has_env_key ? iconText('key', 'env') : sessionStorage.getItem(KEY_STORE) ? iconText('key', 'session') : iconText('alert-triangle', 'none', { cls: 'warn' });
  ctx.shell.sidebar(
    sbLabel(iconText('network', 'Rule counts')),
    metricGrid([
      [iconText('sparkles', 'Priority'), n(t.high_priority)], [iconText('ban', 'Skip'), n(t.exclude)], [iconText('octagon-alert', 'Blocklist'), n(cfg.title_blocklist)],
      ['Tier 1', n(tiered.tier1 ?? cfg.preferred_skills)], ['Tier 2', n(tiered.tier2)], ['Tier 3', n(tiered.tier3)],
      [iconText('alert-triangle', 'Penalty'), n(cfg.penalty_skills)], [iconText('map-pin', 'Include'), n(loc.include)], [iconText('map-pin', 'Exclude'), n(loc.exclude)],
    ]),
    sbLabel(iconText('building', 'Companies')),
    h('.sb-lines',
      h('div', bold(cos.length), ' total · ', icon('target'), ` ${n(companies.target_companies)} targeted · `, icon('ban'), ` ${n(companies.exclude_companies)} excluded`),
      h('div', icon('check-circle', { cls: 'ok' }), ' ', bold(st('verified')), ' verified · ', icon('hourglass', { cls: 'warn' }), ' ', bold(st('pending')), ' pending · ', icon('x-circle', { cls: 'bad' }), ' ', bold(st('error')), ' error')),
    sbLabel(iconText('settings', 'Status')),
    h('.sb-lines',
      h('div', icon('shield'), ' Restrictions: ', bold(re.enabled ? 'enabled' : 'disabled'), ' · ', icon('circle-dot', { cls: 'bad' }), ` ${n(re.keywords)} · `, icon('circle-dot', { cls: 'ok' }), ` ${n(re.mobility_friendly)}`),
      h('div', icon('brain'), ' Model: ', bold(ai.model || '—'), ' · key: ', keySrc),
      h('div', icon('monitor'), ' Filtering ', bold(cfg.filtering?.is_enabled === false ? 'off' : 'on'), ` · ${cfg.filtering?.max_days_old ?? 14}d · ≤${cfg.filtering?.max_years_experience ?? 2}y`)),
  );
  ctx.shell.foot('edits job-scraping-app/config/*.yaml');
}

// ---------------------------------------------------------------- small widgets (local to this page)
const caption = (text) => h('.small.muted', text);
const block = (title, cap, control) => h('.cfg-block', h('h4', title), cap ? caption(cap) : null, control);
const cleanList = (arr) => (Array.isArray(arr) ? arr : []).map((v) => String(v ?? '').trim()).filter(Boolean);

/** Editable tag list: chips with a remove button, Enter adds one, paste of comma/newline-separated text adds many. */
function tagList(values, { placeholder = 'Type and press Enter…' } = {}) {
  let items = cleanList(values);
  const chips = h('.chips');
  const count = h('span.xs.faint');
  const inp = h('input.input', { type: 'text', placeholder, autocomplete: 'off' });
  const root = h('.taglist', chips, h('.foot', inp, count));
  const render = () => {
    clear(chips);
    items.forEach((v, i) => chips.append(h('span.tag', h('span.t', { title: v }, v),
      h('button.x', { type: 'button', title: `Remove "${v}"`, 'aria-label': `Remove ${v}`, on: { click: () => { items.splice(i, 1); render(); } } }, icon('x')))));
    count.textContent = `${items.length} item${items.length === 1 ? '' : 's'}`;
  };
  const add = (raw, split) => {
    const parts = split ? String(raw).split(/[\n,]+/) : [String(raw)];
    const vals = cleanList(parts);
    if (vals.length) { items.push(...vals); render(); }
    inp.value = '';
  };
  inp.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); add(inp.value, false); }
    else if (e.key === 'Backspace' && !inp.value && items.length) { items.pop(); render(); }
  });
  inp.addEventListener('paste', (e) => {
    const text = e.clipboardData?.getData('text') || '';
    if (/[\n,]/.test(text)) { e.preventDefault(); add(text, true); }
  });
  inp.addEventListener('blur', () => { if (inp.value.trim()) add(inp.value, false); });
  render();
  root.get = () => [...items];
  root.set = (v) => { items = cleanList(v); render(); };
  return root;
}

function toggle(label, checked, help) {
  const i = h('input', { type: 'checkbox', checked: !!checked });
  const el = h('label.switch', i, h('span.track'), h('span.txt', label, help ? h('span.help', ` — ${help}`) : null));
  el.get = () => i.checked;
  return el;
}

function rangeField(label, min, max, step, value) {
  const val = h('span.cfg-range-val', String(value));
  const r = h('input.range', { type: 'range', min, max, step, value, on: { input: () => { val.textContent = r.value; } } });
  const el = field(h('span', label, val), r);
  el.get = () => Number(r.value);
  return el;
}

function readInt(el, min, max, label) {
  const v = Number(el.value);
  if (!Number.isFinite(v) || v < min || v > max) throw new UserError(`${label} must be between ${min} and ${max}.`);
  return Math.round(v);
}

/** Fresh load -> mutate -> PUT, like the Streamlit forms (but never saving a stale copy). */
async function saveFiltering(mutate, msg) {
  const fresh = await ctx.api.get('/api/config/filtering');
  mutate(fresh);
  cfg = await ctx.api.put('/api/config/filtering', fresh);
  toast(msg, 'success');
  renderSidebar();
}

// ---------------------------------------------------------------- tab 1: scraping rules
function buildScraping() {
  const t = cfg.titles || {}, tiered = cfg.tiered_skills || {}, loc = cfg.locations || {};
  const f = {
    hp: tagList(t.high_priority, { placeholder: 'Add keyword…' }), ex: tagList(t.exclude, { placeholder: 'Add keyword…' }),
    t1: tagList(tiered.tier1 ?? cfg.preferred_skills ?? [], { placeholder: 'Add skill…' }),
    t2: tagList(tiered.tier2, { placeholder: 'Add skill…' }), t3: tagList(tiered.tier3, { placeholder: 'Add skill…' }),
    pen: tagList(cfg.penalty_skills, { placeholder: 'Add skill…' }), bl: tagList(cfg.title_blocklist, { placeholder: 'Add restricted term…' }),
    li: tagList(loc.include, { placeholder: 'Add region…' }), le: tagList(loc.exclude, { placeholder: 'Add region…' }),
  };
  savers.scraping = () => saveFiltering((c) => {
    c.titles = { ...(c.titles || {}), high_priority: f.hp.get(), exclude: f.ex.get() };
    c.title_blocklist = f.bl.get();
    c.locations = { ...(c.locations || {}), include: f.li.get(), exclude: f.le.get() };
    c.tiered_skills = { tier1: f.t1.get(), tier2: f.t2.get(), tier3: f.t3.get() };
    delete c.preferred_skills;
    c.penalty_skills = f.pen.get();
  }, 'Scraping rules updated successfully!');

  return h('.cfg-panel',
    h('h3', iconText('target', 'Job Title & Keyword Filters')),
    h('.cfg-grid.c2',
      block(iconText('sparkles', 'High Priority'), 'Jobs matching these keywords will be prioritized and starred.', f.hp),
      block(iconText('ban', 'Skip Titles'), 'Jobs with these keywords in the title will be automatically excluded.', f.ex)),
    h('details.expander', { open: true }, h('summary', iconText('wrench', 'Advanced Skill & Content Filtering')), h('.body',
      h('h3', iconText('gem', 'Tiered Skill Scoring')),
      caption('Matched skills award jobs with specific points: Tier 1 (+10), Tier 2 (+20), Tier 3 (+50).'),
      h('.cfg-grid.c3', block(iconText('layers', 'Tier 1 (Base)'), null, f.t1), block(iconText('rocket', 'Tier 2 (Strong)'), null, f.t2), block(iconText('zap', 'Tier 3 (Niche)'), null, f.t3)),
      h('hr.cfg-divider'),
      h('.cfg-grid.c2', block(iconText('alert-triangle', 'Penalty Skills', { cls: 'warn' }), null, f.pen), block(iconText('octagon-alert', 'Content Blocklist', { cls: 'bad' }), 'Exclude jobs containing these terms.', f.bl)))),
    h('h3', iconText('map-pin', 'Location Preferences')),
    h('.cfg-grid.c2', block(iconText('check-circle', 'Include', { cls: 'ok' }), null, f.li), block(iconText('ban', 'Exclude', { cls: 'bad' }), null, f.le)),
  );
}

// ---------------------------------------------------------------- tab 2: AI & prompts
function buildAi() {
  const models = ai.models || ['deepseek-reasoner', 'deepseek-chat', 'gpt-4o', 'gpt-4o-mini'];
  const model = models.includes(ai.model) ? ai.model : 'gpt-4o'; // Streamlit falls back to index 2 (gpt-4o)
  const key = input({ type: 'password', autocomplete: 'off', value: sessionStorage.getItem(KEY_STORE) || '',
    placeholder: ai.has_env_key ? '•••••••• (a key is already set in the server environment)' : 'sk-…' });
  const modelSel = select(models, model);
  const prompt = h('textarea.input', { rows: 8 }, ai.base_prompt ?? DEFAULT_PROMPT);
  const temp = rangeField('Temperature', 0, 1, 0.1, Number(ai.temperature ?? 0.7));
  const maxTok = input({ type: 'number', min: 100, max: 4000, step: 1, value: String(ai.max_tokens ?? 2000) });

  savers.ai = async () => {
    const body = { model: modelSel.value, base_prompt: prompt.value, temperature: temp.get(), max_tokens: readInt(maxTok, 100, 4000, 'Max Tokens') };
    if (key.value) sessionStorage.setItem(KEY_STORE, key.value); // in-memory for this tab/session only
    ai = await ctx.api.put('/api/config/ai', body);
    toast('AI Session Key and Prompts updated successfully!', 'success');
    renderSidebar();
  };

  const launchImport = () => ctx.navigate('import');
  const modelWarn = ai.model && !models.includes(ai.model)
    ? alert('warn', `Configured model "${ai.model}" is not in the list — "gpt-4o" is selected and will be saved instead.`)
    : null;
  if (modelWarn) modelWarn.classList.add('small');

  return h('.cfg-panel',
    h('h3', iconText('lock', 'Authentication')),
    alert('info', 'API keys are stored in memory for this session and are never saved to disk.'),
    field('API Key (DeepSeek or OpenAI)', key),
    ai.has_env_key ? caption(iconText('key', 'A key is already provided by the server environment (DEEPSEEK_API_KEY / OPENAI_API_KEY) and is shown masked. Enter a key here only to override it for this browser session.')) : null,
    h('h3', iconText('brain', 'Model & Prompts')),
    h('.cfg-grid.c2', field('Model', modelSel), modelWarn),
    field('Base Tailoring Prompt', prompt),
    h('details.expander', h('summary', 'Advanced AI Parameters'), h('.body', h('.cfg-grid.c2', temp, field('Max Tokens', maxTok)))),
    h('hr.cfg-divider'),
    h('h3', iconText('file-down', 'Re-Import Resume')),
    caption('Re-run the onboarding wizard to regenerate your Master CV and filtering config from a new resume using your own AI assistant.'),
    button(iconText('refresh', 'Launch Import Wizard'), { cls: 'block', onClick: launchImport }),
  );
}

// ---------------------------------------------------------------- tab 3: system options
function buildSystem() {
  const fl = cfg.filtering || {}, sys = cfg.system || {};
  const maxAge = input({ type: 'number', min: 1, max: 90, step: 1, value: String(fl.max_days_old ?? 14) });
  const maxExp = input({ type: 'number', min: 0, max: 20, step: 1, value: String(fl.max_years_experience ?? 2) });
  const conc = rangeField('Concurrency Limit', 1, 20, 1, Number(sys.concurrency_limit ?? 5));
  const tmo = rangeField('Request Timeout (Seconds)', 5, 60, 1, Number(sys.request_timeout ?? 15));
  const enabled = toggle('Enable Filtering Logic', fl.is_enabled ?? true);
  const override = !!env.user_agent_env_override;
  const ua = input({ value: override ? (env.user_agent_env || '') : (sys.user_agent || ''), disabled: override, title: 'The identity string sent to job boards to mimic a real browser.' });

  savers.system = () => {
    const vals = { max_days_old: readInt(maxAge, 1, 90, 'Max Job Age (Days)'), max_years_experience: readInt(maxExp, 0, 20, 'Max Experience (Years)') };
    return saveFiltering((c) => {
      c.filtering = { ...(c.filtering || {}), ...vals, is_enabled: enabled.get() };
      c.system = { ...(c.system || {}), concurrency_limit: conc.get(), request_timeout: tmo.get() };
      // With USER_AGENT set in the environment the field is locked; keep the file's value instead of
      // copying the env string into filtering.yaml.
      if (!override) c.system.user_agent = ua.value;
    }, 'System options updated successfully!');
  };

  const overrideNote = alert('info', h('b', 'Environment Override Active:'), ' The User Agent is locked because it\'s being set via your ', h('code', '.env'), ' file.');
  overrideNote.classList.add('small');

  return h('.cfg-panel',
    h('h3', iconText('settings', 'System Performance')),
    h('.cfg-grid.c2',
      h('.cfg-block', field('Max Job Age (Days)', maxAge), field('Max Experience (Years)', maxExp)),
      h('.cfg-block', conc, tmo)),
    enabled,
    h('details.expander', h('summary', iconText('globe', 'Network & Browser')), h('.body',
      field('User Agent', ua),
      override ? overrideNote : caption('Change this only if you encounter frequent bot detection.'))),
  );
}

// ---------------------------------------------------------------- tab 4: companies
function buildCompanies() {
  const loadedNames = companies.companies.map((c) => c.name);
  const rows = companies.companies.map((c) => ({ ...c }));
  const atsOptions = companies.ats_options?.length ? companies.ats_options : ['greenhouse', 'lever', 'ashby'];
  let filter = null;

  const tbody = h('tbody');
  const count = h('.small.muted');
  const statusPill = (s) => h(`span.pill.cfg-st-${s}`, s);
  const cell = (rec, key, attrs = {}) => h('td', h('input.input.sm', { type: 'text', value: rec[key] ?? '', ...attrs, on: { input: (e) => { rec[key] = e.target.value; } } }));
  const mkRow = (rec) => {
    const ats = select(atsOptions, atsOptions.includes(rec.ats) ? rec.ats : atsOptions[0], { on: { change: (e) => { rec.ats = e.target.value; } } });
    ats.classList.add('sm');
    rec.ats = ats.value;
    const tr = h('tr',
      cell(rec, 'name', { placeholder: 'Company name' }), h('td', ats), cell(rec, 'board_token', { placeholder: 'board token' }),
      cell(rec, 'job_board_url', { placeholder: 'https://…' }), cell(rec, 'careers_page', { placeholder: 'https://…' }),
      h('td.c-status', statusPill(rec.status || 'pending')),
      h('td.c-del', button(icon('x'), { variant: 'ghost', cls: 'icon sm', title: 'Delete company', onClick: () => { rec.deleted = true; tr.remove(); updateCount(); } })),
    );
    rec.tr = tr;
    return tr;
  };
  const live = () => rows.filter((r) => !r.deleted);
  const updateCount = () => { const all = live(); count.textContent = `Showing ${all.filter((r) => !r.tr.hidden).length} of ${all.length} companies`; };
  const applyFilter = () => { for (const r of live()) r.tr.hidden = !!filter && !r.isNew && r.status !== filter; updateCount(); };
  for (const r of rows) tbody.append(mkRow(r));
  applyFilter();

  const radios = h('.cfg-radio', COMPANY_FILTERS.map(([label, val]) => h('label.check',
    h('input', { type: 'radio', name: 'cfg-co-filter', value: label, checked: val === filter, on: { change: () => { filter = val; applyFilter(); } } }), h('span', label))));
  const addRow = () => {
    const rec = { _idx: null, name: '', ats: atsOptions[0], board_token: '', job_board_url: '', careers_page: '', status: 'pending', isNew: true };
    rows.push(rec); tbody.append(mkRow(rec)); updateCount();
    rec.tr.scrollIntoView({ block: 'nearest' }); rec.tr.querySelector('input').focus();
  };
  const thead = h('thead', h('tr', h('th.c-name', 'Name'), h('th.c-ats', 'ATS'), h('th.c-token', 'Token'), h('th.c-url', 'UI Link'), h('th.c-url', 'Careers Page'), h('th.c-status', 'Status'), h('th.c-del', '')));
  const tar = tagList(companies.target_companies, { placeholder: 'Add company…' });
  const exc = tagList(companies.exclude_companies, { placeholder: 'Add company…' });

  savers.companies = async () => {
    // _idx points into the file as it was when this tab loaded; refuse to merge onto a changed file.
    const fresh = await ctx.api.get('/api/config/companies');
    if (JSON.stringify(fresh.companies.map((c) => c.name)) !== JSON.stringify(loadedNames)) {
      companies = fresh; rebuild('companies'); renderSidebar();
      throw new UserError('companies.yaml changed on disk since this tab loaded — the list was reloaded, please re-apply your edits.');
    }
    const payload = {
      companies: live().map((r) => ({ _idx: r._idx ?? null, name: r.name || '', ats: r.ats, board_token: r.board_token || null, job_board_url: r.job_board_url || null, careers_page: r.careers_page || null })),
      target_companies: tar.get(), exclude_companies: exc.get(),
    };
    companies = await ctx.api.put('/api/config/companies', payload);
    toast('Company configuration updated!', 'success');
    rebuild('companies'); // row indexes changed, so rebuild from the saved file
    renderSidebar();
  };

  return h('.cfg-panel',
    h('h3', iconText('building', 'Company Management')),
    caption('Manage titles and ATS targets for bulk scraping.'),
    h('.row.between', field('Filter by Verification Status:', radios), count),
    h('.table-wrap.cfg-cotable', h('table.jobs.companies', thead, tbody)),
    h('.row', button('+ Add company', { onClick: addRow }), h('span.xs.faint', 'Rows without a name are dropped on save. Saving writes every company, not just the filtered view.')),
    h('hr.cfg-divider'),
    h('.cfg-grid.c2', block(iconText('target', 'Target Filter'), 'Only scrape these companies (empty = all).', tar), block(iconText('ban', 'Exclude Filter', { cls: 'bad' }), 'Never scrape these companies.', exc)),
  );
}

// ---------------------------------------------------------------- tab 5: restrictions
function buildRestrictions() {
  const re = cfg.restrictions || {};
  const enabled = toggle('Enable Visa/Clearance Filtering', re.enabled ?? true);
  const sponsor = toggle('Exclude jobs with NO Visa Sponsorship', re.needs_sponsorship ?? false, "excludes phrases like 'no sponsorship' or 'h1-b not available'");
  const clearance = toggle('Exclude jobs requiring Security Clearance', re.no_clearance ?? false, "excludes 'TS/SCI', 'Polygraph', 'US Citizen', …");
  const red = tagList(re.keywords, { placeholder: 'Add restricted keyword…' });
  const green = tagList(re.mobility_friendly, { placeholder: 'Add friendly keyword…' });
  const current = () => ({ enabled: enabled.get(), needs_sponsorship: sponsor.get(), no_clearance: clearance.get(), keywords: red.get(), mobility_friendly: green.get() });

  savers.restrictions = () => saveFiltering((c) => {
    const prev = c.restrictions || {};
    c.restrictions = current();
    // Streamlit replaced the whole dict and silently dropped `drop_restricted`; keep it.
    if (prev.drop_restricted !== undefined) c.restrictions.drop_restricted = prev.drop_restricted;
  }, 'Restrictions updated successfully!');

  // Sandbox — like the Streamlit page it tests the values currently shown in the form (saved or not).
  const desc = h('textarea.input', { rows: 6, placeholder: 'Paste a job description…' });
  const result = h('.cfg-result');
  const run = async () => {
    clear(result);
    if (!desc.value.trim()) { result.append(alert('warn', 'Please paste a description to test.')); return; }
    const res = await ctx.api.post('/api/config/restrictions/test', { text: desc.value, restrictions: current() });
    result.append(verdict(res));
  };

  return h('.cfg-panel',
    h('h3', iconText('shield', 'Security & Visa Restrictions')),
    caption('Identify jobs requiring specific citizenships or clearances.'),
    enabled,
    h('h3', iconText('shield', 'Quick Filters')),
    h('.cfg-grid.c2', sponsor, clearance),
    h('details.expander', { open: true }, h('summary', iconText('wrench', 'Advanced: Custom Keywords')), h('.body',
      h('.cfg-grid.c2', block(iconText('circle-dot', 'Red Flags (Restricted)', { cls: 'bad' }), 'Custom terms that trigger a restriction.', red), block(iconText('circle-dot', 'Green Flags (Friendly)', { cls: 'ok' }), "Custom terms that trigger a 'Friendly' status.", green)))),
    h('hr.cfg-divider'),
    h('details.expander', h('summary', iconText('flask', 'Test Restriction Logic (Sandbox)')), h('.body',
      caption('Paste a job description below to see if the restriction settings shown above (saved or not) would flag it.'),
      field('Job Description to Test', desc),
      button(iconText('search', 'Run Analysis'), { cls: 'block', onClick: run }),
      result)),
  );
}

/** Sandbox verdict as an alert; the leading icon is the mobility marker, not the alert kind. */
function verdict(res) {
  const box = (kind, name, cls, label, detail) => h(`.alert.${kind}`, icon(name, { cls }), h('.alert-body', h('b', label), ' ', detail));
  if (res.mobility_status === 'RESTRICTED') return box('error', 'ban', 'bad', 'Restricted:', res.reason);
  if (res.mobility_status === 'FRIENDLY') return box('success', 'circle-dot', 'ok', 'Friendly:', res.reason);
  return box('info', 'circle-dot', 'warn', 'Neutral:', 'No status markers found.');
}

// ---------------------------------------------------------------- tab 6: data management
function buildData() {
  const result = h('.cfg-result');
  const doReset = async () => {
    const res = await ctx.api.post('/api/config/reset-data');
    clear(result);
    if (res.cleared) {
      const msg = `Scraping history cleared successfully! ${res.preserved} tracked/saved jobs were preserved.`;
      toast(msg, 'success');
      result.append(alert('success', msg, h('.small.muted', res.files.map((f) => `${f.path}: ${f.before} -> ${f.after} jobs`).join(' · '))));
    } else {
      toast('No scraping history found to clear.');
      result.append(alert('info', 'No scraping history found to clear.'));
    }
  };
  const confirmReset = () => dialog(iconText('trash', 'Reset All Data?'), (body, dlg) => {
    const preview = h('.small.muted', icon('loader', { cls: 'spin' }), ' Calculating what would be removed…');
    const yes = button(iconText('trash', 'Yes, erase scraping history'), { variant: 'danger', onClick: async () => { dlg.close(); await doReset(); } });
    body.append(
      h('p', 'This clears all scraped jobs from ', h('code', 'jobs_agg.json'), '. Jobs that are ', icon('star', { cls: 'starred' }), ' saved or have a status other than ', h('b', 'New'), ' are kept; ', h('code', 'tracking.json'), ' and generated resumes are not touched.'),
      preview,
      h('.row.end', { style: { marginTop: '1rem' } }, button('Cancel', { onClick: () => dlg.close() }), yes),
    );
    ctx.api.post('/api/config/reset-data?dry_run=true', {}, { silent: true }).then((dry) => {
      preview.textContent = dry.cleared
        ? dry.files.map((f) => `${f.path}: ${f.before - f.after} of ${f.before} jobs will be removed, ${f.after} kept`).join(' · ') + ` (${dry.preserved} tracked ids)`
        : 'No scraping history found to clear.';
    }).catch(() => { preview.textContent = 'Could not compute a preview.'; });
  });

  return h('.cfg-panel',
    h('h3', iconText('siren', 'Danger Zone')),
    alert('warn', 'These operations act on your raw data files. Proceed with caution.'),
    h('.card.cfg-danger',
      h('div', h('h3', 'Erase Stale Scraping History'),
        h('.small.muted', { html: 'Clears all scraped jobs from <code>jobs_agg.json</code> so you can start a fresh search with new configuration parameters. Your <code>tracking.json</code> (applied/saved statuses) and generated resumes will REMAIN safe.' })),
      button(iconText('trash', 'Reset All Data'), { variant: 'danger', cls: 'block', onClick: confirmReset })),
    result,
  );
}

const BUILDERS = { scraping: buildScraping, ai: buildAi, system: buildSystem, companies: buildCompanies, restrictions: buildRestrictions, data: buildData };
