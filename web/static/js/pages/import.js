// Import Resume wizard (BYOA): Step 1 hands the prompts to the user's own AI, Step 2 pastes the
// YAML back and saves. Mirrors job-scraping-app/utils/onboarding_ui.py render_wizard_ui(is_standalone=True);
// all validation/writes go through /api/import so both UIs share one implementation.
import { h, clear, button, segmented, field, sbLabel, toast, copyButton, alert, icon, iconText } from '../ui.js';

const TABS = [
  { value: 'cv', label: iconText('file-text', 'Master CV Prompt') },
  { value: 'filter', label: iconText('settings', 'Filtering Config Prompt') },
];
const CONFETTI_ICONS = ['party', 'sparkles', 'sparkle', 'party', 'star', 'party', 'sparkle', 'sparkles', 'party', 'star', 'party', 'sparkle'];
const VALIDATE_DEBOUNCE_MS = 400;
const REDIRECT_AFTER_SAVE_MS = 1500;

let ctx, prompts = null, status = null;
let state = { step: 1, tab: 'cv', cv: '', filter: '', attemptedSave: false };
let els = {};
let debounceTimer = null, redirectTimer = null, validateSeq = 0, saving = false;

export async function mount(c) {
  ctx = c;
  const { shell, params } = ctx;
  shell.page.classList.add('scroll');
  state = { step: params.get('step') === '2' ? 2 : 1, tab: 'cv', cv: '', filter: '', attemptedSave: false };
  ctx.setParams({ step: state.step });

  els.body = h('.import-wizard');
  shell.page.append(els.body);
  els.body.append(h('.skeleton', { style: { height: '180px' } }));
  buildHeader();

  [prompts, status] = await Promise.all([ctx.api.get('/api/import/prompts'), ctx.api.get('/api/import/status')]);
  renderSidebar();
  renderStep();
}

export function unmount() {
  clearTimeout(debounceTimer);
  clearTimeout(redirectTimer);
  debounceTimer = redirectTimer = null;
}

// ---------------------------------------------------------------- header / sidebar
function buildHeader() {
  const left = h('div',
    h('h2', iconText('file-down', 'Resume Import Wizard')),
    h('p.small.muted', 'Regenerate your Master CV and filtering preferences using your own AI assistant. Follow the steps below to get set up.'),
  );
  const steps = h('.seg.sm.wizard-steps', { role: 'group', 'aria-label': 'Wizard progress' },
    h('button', { type: 'button', tabindex: '-1', 'aria-pressed': String(state.step === 1) }, '1 Prompts'),
    h('button', { type: 'button', tabindex: '-1', 'aria-pressed': String(state.step === 2) }, '2 Paste & Save'),
  );
  ctx.shell.header(left, steps);
}

function renderSidebar() {
  const s = status || {};
  const modified = s.master_mtime ? new Date(s.master_mtime).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : 'n/a';
  const master = s.master_exists
    ? `Current Master: <b>${esc(s.master_name || '')}</b> · last modified ${esc(modified)}`
    : `Current Master: <b>none yet</b> — this wizard will create <b>${esc(s.master_name || 'Master_CV.yaml')}</b>`;
  ctx.shell.sidebar(
    sbLabel(iconText('file-text', 'Master CV')),
    h('.sb-lines', { html: master }),
    h('.xs.faint', s.show_onboarding ? 'Onboarding prompt: shown on dashboard' : 'Onboarding prompt: dismissed'),
  );
}

// ---------------------------------------------------------------- steps
function go(step) {
  state.step = step;
  ctx.setParams({ step });
  buildHeader();
  renderSidebar();
  renderStep();
  ctx.shell.page.scrollTop = 0;
}

function renderStep() {
  clear(els.body);
  els.body.append(state.step === 1 ? renderStep1() : renderStep2());
}

function renderStep1() {
  els.tabBody = h('.tab-body');
  const tabs = segmented(TABS, state.tab, (v) => { state.tab = v; renderTab(); });
  renderTab();
  return h('section.card.wizard-step',
    h('h3', iconText('clipboard', 'Step 1: Copy Prompts to Your AI')),
    tabs,
    els.tabBody,
    h('.alert.info', icon('lightbulb'), h('.alert-body', h('b', 'Tip:'), ' Use the same AI chat session for both prompts — it will remember your resume context.')),
    h('.wizard-actions.three',
      button([icon('check-circle'), ' Generated Both ', icon('arrow-right'), ' Next'], { variant: 'primary', cls: 'block', onClick: () => go(2) }),
      button(iconText('skip-forward', 'Skip for Now'), { cls: 'block', title: 'Hide for this session', onClick: () => ctx.navigate('dashboard') }),
      button(iconText('ban', 'Dismiss Forever'), { cls: 'block', title: 'Never show this prompt again', onClick: dismissForever }),
    ),
  );
}

function renderTab() {
  const isCv = state.tab === 'cv';
  const instructions = isCv ? prompts.cv_instructions : prompts.filter_instructions;
  const prompt = isCv ? prompts.cv_prompt : prompts.filter_prompt;
  clear(els.tabBody).append(
    h('.md', { html: mdToHtml(instructions) }),
    h('.prompt-block',
      h('.row.between',
        h('span.small.muted', `${isCv ? 'Master CV' : 'Filtering config'} generation prompt · ${prompt.length.toLocaleString()} chars`),
        copyButton(prompt, 'Copy prompt', { variant: 'primary' }),
      ),
      h('pre.prompt', prompt),
    ),
  );
}

async function dismissForever() {
  await ctx.api.post('/api/import/prefs', { show_onboarding: false });
  toast('Onboarding wizard dismissed — reopen it any time from the sidebar.', 'success');
  ctx.navigate('dashboard');
}

function renderStep2() {
  els.cvTa = h('textarea.input.ta-cv', {
    placeholder: 'Paste the YAML your AI generated for your resume...', spellcheck: 'false',
    on: { input: (e) => { state.cv = e.target.value; scheduleValidate(); }, blur: () => validateLive() },
  });
  els.cvTa.value = state.cv;
  els.filterTa = h('textarea.input.ta-filter', {
    placeholder: 'Paste the YAML your AI generated for your job search config...', spellcheck: 'false',
    on: { input: (e) => { state.filter = e.target.value; scheduleValidate(); }, blur: () => validateLive() },
  });
  els.filterTa.value = state.filter;
  els.cvAlert = h('.validation');
  els.filterAlert = h('.validation');
  els.saveAlerts = h('.save-alerts');
  els.saveBtn = button(iconText('save', 'Validate & Save'), { variant: 'primary', cls: 'block', onClick: save });

  if (state.cv || state.filter) validateLive();
  return h('section.card.wizard-step',
    h('h3', iconText('upload', 'Step 2: Paste & Save')),
    field(h('span', { html: 'Paste your <b>Master CV YAML</b> here' }), els.cvTa),
    els.cvAlert,
    field(h('span', { html: 'Paste your <b>Filtering Config YAML</b> here' }), els.filterTa),
    els.filterAlert,
    els.saveAlerts,
    h('.wizard-actions.save-back',
      els.saveBtn,
      button(iconText('arrow-left', 'Back'), { cls: 'block', onClick: () => go(1) }),
    ),
  );
}

// ---------------------------------------------------------------- validation (live + on save)
function scheduleValidate() {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(validateLive, VALIDATE_DEBOUNCE_MS);
}

async function validateLive() {
  clearTimeout(debounceTimer);
  if (state.step !== 2) return null;
  const seq = ++validateSeq;
  const res = await ctx.api.post('/api/import/validate', { cv_yaml: state.cv, filter_yaml: state.filter }, { silent: true }).catch(() => null);
  if (seq !== validateSeq || !res) return res;   // a newer keystroke superseded this response
  renderValidation(res);
  return res;
}

function smallAlert(kind, text, extraCls = '') {
  const a = alert(kind, text);
  a.classList.add('small');
  if (extraCls) a.classList.add(extraCls);
  return a;
}

function renderValidation(res) {
  const paint = (el, r) => {
    clear(el);
    if (r.valid) el.append(smallAlert('success', 'Valid'));
    else if (r.empty) { if (state.attemptedSave) el.append(smallAlert('error', r.error)); }
    else el.append(smallAlert('error', r.error, 'pre'));
  };
  paint(els.cvAlert, res.cv);
  paint(els.filterAlert, res.filter);
}

async function save() {
  if (saving) return;
  saving = true;
  els.saveBtn.disabled = true;
  state.attemptedSave = true;
  clear(els.saveAlerts);
  try {
    const check = await validateLive();
    if (!check) return;
    if (!check.cv.valid || !check.filter.valid) return;

    const out = await ctx.api.post('/api/import/save', { cv_yaml: state.cv, filter_yaml: state.filter }, { silent: true });
    els.saveAlerts.append(
      alert('success', 'Master CV saved as ', h('code', out.master_name || 'Master_CV.yaml')),
      alert('success', 'Filtering config saved and merged with defaults!'),
      celebrationBanner(),
    );
    els.saveAlerts.scrollIntoView({ behavior: 'smooth', block: 'end' });
    status = await ctx.api.get('/api/import/status').catch(() => status);
    renderSidebar();
    const next = 'scraper';
    redirectTimer = setTimeout(() => ctx.navigate(next), REDIRECT_AFTER_SAVE_MS);
  } catch (e) {
    els.saveAlerts.append(alert('error', e.detail || e.message || 'Save failed'));
  } finally {
    saving = false;
    els.saveBtn.disabled = false;
  }
}

function celebrationBanner() {
  return h('.celebrate', { role: 'status' },
    CONFETTI_ICONS.map((name, i) => h('span.confetti', { style: { left: `${4 + i * 8}%`, animationDelay: `${(i % 4) * 0.15}s` } }, icon(name))),
    h('.celebrate-text', iconText('party', 'All set! Your Master CV and filtering config are live — taking you to the next step…')),
  );
}

// ---------------------------------------------------------------- tiny markdown -> HTML (escape first)
function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
function inline(s) {
  return esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`([^`]+)`/g, '<code>$1</code>');
}
/** Supports headings, **bold**, `code`, ordered + bulleted lists, paragraphs. Nothing else is needed for the prompt instructions. */
function mdToHtml(md) {
  const out = [];
  let list = null;
  const closeList = () => { if (list) { out.push(`</${list}>`); list = null; } };
  for (const raw of String(md || '').split('\n')) {
    const line = raw.trim();
    if (!line) { closeList(); continue; }
    let m;
    if ((m = line.match(/^(#{1,6})\s+(.*)$/))) { closeList(); const lvl = Math.min(6, m[1].length + 1); out.push(`<h${lvl}>${inline(m[2])}</h${lvl}>`); }
    else if ((m = line.match(/^\d+[.)]\s+(.*)$/))) { if (list !== 'ol') { closeList(); list = 'ol'; out.push('<ol>'); } out.push(`<li>${inline(m[1])}</li>`); }
    else if ((m = line.match(/^[-*•]\s+(.*)$/))) { if (list !== 'ul') { closeList(); list = 'ul'; out.push('<ul>'); } out.push(`<li>${inline(m[1])}</li>`); }
    else { closeList(); out.push(`<p>${inline(line)}</p>`); }
  }
  closeList();
  return out.join('');
}
