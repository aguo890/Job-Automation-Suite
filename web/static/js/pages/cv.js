// CV Editor: header (context + nav) · row 2 (view toggle + document actions) · CodeMirror YAML editor ·
// PDF preview · sidebar settings (sync / layout / theme / AI). Rules mirror the Streamlit CV Editor page
// (job-scraping-app/pages/4_*_CV_Editor.py). Third-party: CodeMirror 6 via esm.sh, loaded on mount (no build step).
import { h, clear, button, segmented, select, sbLabel, toast, dialog, copyButton, icon, iconText, alert } from '../ui.js';

const THEMES = ['classic', 'sb2nov', 'moderncv', 'engineeringresumes', 'engineeringclassic'];
const LAYOUTS = [{ value: 'Stacked', label: 'Stacked' }, { value: 'Tabbed', label: 'Tabbed' }];
const VIEWS = [{ value: 'editor', label: iconText('file-pen', 'Code Editor') }, { value: 'preview', label: iconText('eye', 'Rendered Preview') }];
// tailor status phases (server sends `icon` per event); the completion event does not replace the headline
const AI_PHASE_ICONS = new Set(['search', 'brain', 'file-pen', 'shield', 'palette']);
const CM_URLS = ['https://esm.sh/codemirror@6.0.1', 'https://esm.sh/@codemirror/lang-yaml@6', 'https://esm.sh/@codemirror/theme-one-dark@6'];

// Buffers survive Editor/Preview toggles and page switches (module scope); sessionStorage survives a reload.
const buffers = new Map();
const lastCompiled = new Map();
const bufKey = (id) => `cv.buffer.${id}`;
const getBuffer = (id) => buffers.get(id) ?? sessionStorage.getItem(bufKey(id));
function setBuffer(id, text) { buffers.set(id, text); try { sessionStorage.setItem(bufKey(id), text); } catch { /* quota: memory copy still holds it */ } }

let cmLib, promptText, mountSeq = 0;
let ctx, jobId, mode, info, layout, view, editor, els, abort, storeTimer;
let rendering = false, renderError = null, aiResult = null, dryRun = false;

export async function mount(c) {
  const token = ++mountSeq;  // a navigation during the awaits below must not render into the next page
  ctx = c;
  els = {};
  rendering = false; renderError = null; aiResult = null;
  jobId = ctx.params.get('job_id') || '';
  dryRun = ctx.params.get('dry_run') === '1' || ctx.params.get('dry_run') === 'true';
  if (!jobId) return renderLanding();

  const reset = jobId === 'playground' ? '?reset=true' : '';
  let data;
  try { data = await ctx.api.get(`/api/cv/${encodeURIComponent(jobId)}${reset}`, { silent: true }); }
  catch (e) {
    if (token !== mountSeq) return;
    if (e.status === 404) return renderNotFound();
    throw e;
  }
  if (token !== mountSeq) return;
  info = data;
  mode = info.mode;
  if (info.master_missing) return renderMasterMissing();

  layout = ctx.prefs.get('workspace_layout', 'Tabbed');
  if (layout === 'Side-by-Side' || !LAYOUTS.some((l) => l.value === layout)) layout = 'Tabbed';
  view = 'editor';

  // Master is disk-authoritative. A session buffer here masked agent/file
  // edits and Save & Render wrote the stale title back over Master_CV.yaml.
  const stored = getBuffer(jobId);
  const text = mode === 'master' ? (info.yaml || stored || '') : (stored ?? info.yaml);
  setBuffer(jobId, text);
  if (!lastCompiled.has(jobId)) lastCompiled.set(jobId, text);

  buildHeader();
  buildSidebar();
  buildPage();
  await loadCodeMirror();
  if (token !== mountSeq) return;
  renderWorkspace();
}

export function unmount() {
  abort?.abort();
  clearTimeout(storeTimer);
  editor?.destroy();
  editor = null;
}

// ---------------------------------------------------------------- entry states
const backBtn = (opts = {}) => button(iconText('arrow-left', 'Back to Dashboard'), { ...opts, onClick: () => ctx.navigate('dashboard') });
const pageTitle = () => h('h3', iconText('file-pen', 'CV Editor'));

function renderLanding() {
  ctx.shell.header(pageTitle(), []);
  ctx.shell.page.classList.add('scroll');
  ctx.shell.page.append(
    alert('info', 'No job selected. Choose a job from the Dashboard to tailor your CV.'),
    h('.cv-land',
      h('.card', h('p', 'Edit the ', h('b', 'Master CV Source'), ' directly. Changes affect all future CV generations.'),
        button(iconText('wrench', 'Edit Master CV Source'), { cls: 'block', onClick: () => ctx.navigate('cv', { job_id: 'master_cv' }) })),
      h('.card', h('p', 'Open a ', h('b', 'Playground'), ' to draft a CV from your template without affecting anything.'),
        button(iconText('flask', 'Playground'), { cls: 'block', onClick: () => ctx.navigate('cv', { job_id: 'playground' }) })),
    ),
    h('div', backBtn()),
  );
}

function renderNotFound() {
  ctx.shell.header(pageTitle(), []);
  ctx.shell.page.append(
    alert('warn', 'Job ', h('code', jobId), ' not found in data. Return to Dashboard.'),
    h('div', backBtn()),
  );
}

function renderMasterMissing() {
  ctx.shell.header(pageTitle(), []);
  ctx.shell.page.append(
    alert('error', h('h3', 'Master CV Not Found')),
    h('p', 'It looks like you haven\'t set up your Master CV yet, or it\'s not in the ', h('code', 'rendercv/'),
      ' folder. A valid Master CV (a YAML file with a ', h('code', 'cv:'), ' root key) is required to use the editor and generate tailored resumes.'),
    h('.cv-land',
      button(iconText('rocket', 'Set up My Resume (Import)'), { variant: 'primary', cls: 'block', onClick: () => ctx.navigate('import') }),
      backBtn({ cls: 'block' }),
    ),
  );
}

// ---------------------------------------------------------------- header row 1
function buildHeader() {
  const { company, title } = info.job;
  const pill = h('span.pill.mono', jobId);
  let heading, caption;
  if (mode === 'master') { heading = iconText('wrench', 'Master CV'); caption = h('.xs.muted', icon('alert-triangle', { cls: 'warn' }), ' Editing the Master CV source — changes affect ', h('b', 'all'), ' future generations.'); }
  else if (mode === 'playground') { heading = iconText('flask', 'Playground'); caption = h('.xs.muted', 'Temporary workspace — your Master CV is safe.'); }
  else { heading = iconText('file-pen', company); caption = h('.xs.muted', h('b', 'Role: '), title); }
  const left = h('.cv-ctx', h('.row', h('h3', heading), pill), caption);
  const right = [
    button(iconText('arrow-left', 'Dashboard'), { title: 'Back to Dashboard', onClick: () => ctx.navigate('dashboard') }),
    button(iconText('wrench', 'Master CV'), { title: 'Edit Master Template', disabled: mode === 'master', onClick: () => ctx.navigate('cv', { job_id: 'master_cv' }) }),
    button(iconText('flask', 'Playground'), { title: 'Scratch Pad', disabled: mode === 'playground', onClick: () => ctx.navigate('cv', { job_id: 'playground' }) }),
  ];
  ctx.shell.header(left, right);
}

// ---------------------------------------------------------------- sidebar (settings only)
function buildSidebar() {
  const special = mode !== 'job';
  els.themeSel = select(THEMES, currentTheme(), { title: 'Instantly swap the visual template of your resume.', on: { change: (e) => applyTheme(e.target.value) } });
  const pin = button(icon('pin'), { cls: 'icon', title: 'Set as default theme: updates the Master CV source file to use this theme for all future jobs.', onClick: pinTheme });

  let ai;
  if (special) ai = h('.xs.muted', 'Auto-tailor needs a job context.');
  else if (info.ai_available || dryRun) ai = button(iconText('bot', dryRun ? 'Auto-Tailor (dry run)' : 'Auto-Tailor with AI'), { variant: 'primary', cls: 'block', title: 'Auto-update CV using DeepSeek R1.', onClick: autoTailor });
  else ai = h('.alert.warn.small', icon('alert-triangle'), h('.alert-body', 'AI module not available.'));

  ctx.shell.sidebar(
    sbLabel(iconText('file-text', 'Document')),
    button(iconText('refresh', 'Sync with Master CV'), { cls: 'block', title: 'Discard current edits and pull the latest data from your Master CV. (You can then re-tailor with AI)', onClick: syncMaster }),
    sbLabel(iconText('settings', 'Layout')),
    segmented(LAYOUTS, layout, (v) => { layout = v; ctx.prefs.set('workspace_layout', v); renderWorkspace(); }, { small: true }),
    sbLabel(iconText('palette', 'Resume Theme')),
    h('.row', h('.grow', els.themeSel), pin),
    sbLabel(iconText('brain', 'AI Assistance')),
    h('.xs.muted', 'Render: ', h('b', 'Save & Render'), ' or ', h('code', 'Cmd/Ctrl+Enter')),
    h('.row.cv-sb-2', button(iconText('book-open', 'Guide'), { cls: 'block', title: 'Read the AI prompt guide (copy/paste prompt for external LLMs)', onClick: showGuide }), copyButton(() => promptText || '', 'Copy', { cls: 'block' })),
    ai,
  );
  ctx.shell.foot(info.master_file ? `master: rendercv/${info.master_file}` : '');
  ctx.api.get('/api/cv/prompt-guide', { silent: true }).then((r) => { promptText = r.text; }).catch(() => {});
}

// theme regexes mirror get_theme_from_yaml / apply_theme_to_yaml
function currentTheme() {
  const m = /^\s*theme\s*:\s*["']?([\w-]+)/m.exec(getBuffer(jobId) || '');
  return m && THEMES.includes(m[1]) ? m[1] : 'classic';
}
function applyTheme(theme) {
  if (theme === currentTheme()) return;
  const next = (getBuffer(jobId) || '').replace(/^(\s*theme\s*:\s*).+/m, `$1${theme}`);
  replaceEditorText(next);
  saveRender();
}
async function pinTheme() {
  const theme = els.themeSel.value;
  const q = dryRun ? '?dry_run=true' : '';
  const r = await ctx.api.post(`/api/cv/master/theme${q}`, { theme });
  if (r.dry_run) toast(`[dry run] would set ${r.target} theme ${r.current_theme} -> ${r.theme}`);
  else toast(h('span', 'Master theme set to ', h('b', theme), '!'), 'success');
}

async function syncMaster() {
  const r = await ctx.api.post(`/api/cv/${encodeURIComponent(jobId)}/sync-master`);
  replaceEditorText(r.yaml);
  toast('Reverted to Master CV!', 'success');
}

function showGuide() {
  const text = promptText || '';
  dialog(iconText('book-open', 'AI Prompt Guide'), (body) => {
    body.append(
      h('.row.between', h('p.grow', 'Paste this prompt into your favorite AI model with ', h('b', 'web search'),
        ' (ChatGPT, Claude, Gemini, Grok, etc.) alongside the ', h('b', 'Job Description'), ' and your ', h('b', 'Master CV'),
        ' YAML. The model must research beyond the JD first.'), copyButton(text, 'Copy prompt', { variant: 'primary' })),
      h('pre.cv-prompt', text),
    );
  }, { wide: true });
}

// ---------------------------------------------------------------- page body
function buildPage() {
  const { page } = ctx.shell;
  const res = info.job.restriction_data || {};
  els.row2 = h('.cv-row2');
  els.error = h('div');
  els.ai = h('div');
  els.work = h('.cv-work.fill', h('.skeleton.grow'));
  if (res.restricted) page.append(alert('error', h('b', 'ITAR/Clearance Warning:'), ` ${res.reason}. Ensure eligibility before tailoring.`));
  page.append(els.row2, els.error, els.ai, els.work);
  renderRow2();
}

function renderRow2() {
  clear(els.row2);
  const left = layout === 'Tabbed'
    ? segmented(VIEWS, view, (v) => setView(v))
    : h('span');
  els.row2.append(left, renderActions());
}

function renderActions() {
  const special = mode !== 'job';
  const hasPdf = !!info.has_pdf && !!info.pdf_url;
  const pdfUrl = hasPdf ? info.pdf_url : null;
  const noPdfTitle = 'Render a PDF first (Save & Render)';
  const dl = hasPdf && !rendering
    ? h('a.btn', { href: downloadHref(pdfUrl), download: downloadName(), title: 'Download the rendered PDF' }, iconText('download', 'Download'))
    : button(rendering ? iconText('loader', 'Rendering...', { cls: 'spin' }) : iconText('download', 'Download'), { disabled: true, title: rendering ? 'Rendering…' : noPdfTitle });
  const fs = button(iconText('maximize', 'Full Screen'), { disabled: !hasPdf || rendering, title: hasPdf ? 'Open the PDF in a lightbox' : noPdfTitle, onClick: () => {
    const dlg = dialog(iconText('file-text', downloadName()), (body) => body.append(h('iframe', { src: pdfUrl, title: 'PDF preview', type: 'application/pdf' })), { wide: true });
    dlg.classList.add('cv-fs');
  } });
  const applied = button(iconText('rocket', 'Mark as Applied'), { variant: 'primary', disabled: special, title: special ? 'Not available in this mode.' : 'Mark as Applied and return to Dashboard', onClick: markApplied });
  const save = button(iconText('save', 'Save Draft'), { disabled: special, title: special ? 'Drafts are not available in this mode.' : 'Persist changes to disk draft file', onClick: saveDraft });
  els.actions = h('.cv-actions', save, dl, fs, applied);
  return els.actions;
}
function refreshActions() { if (els.actions) els.actions.replaceWith(renderActions()); }

function downloadHref(pdfUrl) {
  return pdfUrl.includes('?') ? `${pdfUrl}&download=1` : `${pdfUrl}?download=1`;
}
function filePart(s) {
  return String(s || '').replace(/[<>:"/\\|?*]/g, '').replace(/\s+/g, ' ').trim().slice(0, 72);
}
function downloadName() {
  if (info.pdf_filename) return info.pdf_filename;
  const name = filePart(userName()) || 'Resume';
  if (mode === 'master') return `${name} Master CV.pdf`;
  if (mode === 'playground') return `${name} Playground.pdf`;
  return [name, filePart(info.job.company), filePart(info.job.title)].filter(Boolean).join(' - ') + '.pdf';
}
function userName() {
  // cv.name without a YAML parser: first indented `name:` after the `cv:` root key
  const text = getBuffer(jobId) || '';
  const start = text.search(/^cv:\s*$/m);
  const m = /^\s+name\s*:\s*["']?(.+?)["']?\s*$/m.exec(start >= 0 ? text.slice(start) : text);
  return m ? m[1] : 'User';
}

async function saveDraft() {
  await ctx.api.post(`/api/cv/${encodeURIComponent(jobId)}/draft`, { yaml: getBuffer(jobId) });
  info.draft_exists = true;
  toast('Draft saved to disk!', 'success');
}

async function markApplied() {
  const q = dryRun ? '?dry_run=true' : '';
  const r = await ctx.api.post(`/api/cv/${encodeURIComponent(jobId)}/applied${q}`);
  if (r.dry_run) { toast(`[dry run] would write ${JSON.stringify(r.would_write)}`, '', 6000); return; }
  toast('Application Submitted! Returning to Dashboard...', 'success');
  setTimeout(() => ctx.navigate('dashboard'), 1500);
}

// ---------------------------------------------------------------- workspace (editor / preview)
function renderWorkspace() {
  const { page } = ctx.shell;
  page.classList.toggle('scroll', layout === 'Stacked');
  page.classList.toggle('cv-stacked', layout === 'Stacked');
  renderRow2();
  showError();
  clear(els.work);
  els.work.classList.toggle('fill', layout === 'Tabbed');
  editor?.destroy(); editor = null;

  if (layout === 'Stacked') {
    els.work.append(buildEditor(), h('details.expander.cv-stack-preview', { open: true }, h('summary', iconText('file-text', 'PDF Preview & Download')), h('.body', buildPreview())));
  } else if (view === 'editor') {
    els.work.append(buildEditor());
  } else {
    els.work.append(buildPreview());
  }
}

function setView(v) {
  view = v;
  renderWorkspace();
  if (v === 'preview' && isDirty()) {
    // Auto-compile on tab switch (Fix for Issue #8): the preview shows the compile overlay, then the new PDF
    lastCompiled.set(jobId, getBuffer(jobId));
    saveRender({ switchToPreview: false });
  }
}
const cleanText = (t) => (typeof t === 'string' ? t.trim().replace(/\r\n/g, '\n') : '');
const isDirty = () => cleanText(getBuffer(jobId)) !== cleanText(lastCompiled.get(jobId));

function buildEditor() {
  const host = h('.cv-editor');
  const fab = button(iconText('play', 'Save & Render'), { variant: 'primary', cls: 'cv-fab', title: 'Save & Render (Cmd/Ctrl+Enter)', disabled: rendering, onClick: () => saveRender() });
  host.append(fab);
  // capture phase: beat CodeMirror's own Mod-Enter (insertBlankLine) binding
  host.addEventListener('keydown', (e) => { if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); saveRender(); } }, true);
  if (cmLib) {
    const { EditorView, basicSetup, yaml, oneDark } = cmLib;
    editor = new EditorView({
      doc: getBuffer(jobId) || '',
      extensions: [basicSetup, yaml(), oneDark, EditorView.lineWrapping, EditorView.updateListener.of((u) => { if (u.docChanged) onEdit(u.state.doc.toString()); })],
      parent: host,
    });
    host.prepend(editor.dom);
  } else {
    // CDN unavailable: plain textarea keeps the page usable
    const ta = h('textarea.input.cv-fallback', { spellcheck: false, on: { input: (e) => onEdit(e.target.value) } }, getBuffer(jobId) || '');
    host.prepend(ta);
    editor = { destroy() {}, dom: ta, fallback: true };
  }
  if (rendering) host.append(busyOverlay());
  return host;
}
function onEdit(text) {
  buffers.set(jobId, text);
  clearTimeout(storeTimer);
  storeTimer = setTimeout(() => { setBuffer(jobId, text); if (els.themeSel) els.themeSel.value = currentTheme(); }, 300);
}
function replaceEditorText(text) {
  setBuffer(jobId, text);
  if (!editor) return;
  if (editor.fallback) editor.dom.value = text;
  else editor.dispatch({ changes: { from: 0, to: editor.state.doc.length, insert: text } });
  if (els.themeSel) els.themeSel.value = currentTheme();
}

function buildPreview() {
  const wrap = h('.cv-preview.card');
  if (info.has_pdf && info.pdf_url) wrap.append(h('iframe', { src: info.pdf_url, title: 'Rendered PDF', type: 'application/pdf' }));
  else wrap.append(alert('info', 'Click ', h('b', 'Save & Render'), ' to generate the document.'));
  if (rendering) wrap.append(busyOverlay());
  return wrap;
}
const busyOverlay = () => h('.cv-busy', h('.cv-spin'), h('span', 'Compiling with RenderCV…'));

function showError() {
  clear(els.error);
  if (!renderError) return;
  const box = alert('error', renderError);
  box.classList.add('cv-render-error');
  els.error.append(box);
}

async function saveRender({ switchToPreview = true } = {}) {
  if (rendering) return;
  rendering = true;
  const yaml = getBuffer(jobId) || '';
  refreshActions();
  els.work.querySelectorAll('.cv-editor, .cv-preview').forEach((el) => el.append(busyOverlay()));
  els.work.querySelectorAll('.cv-fab').forEach((b) => { b.disabled = true; });
  try {
    const r = await ctx.api.post(`/api/cv/${encodeURIComponent(jobId)}/render`, { yaml }, { silent: true });
    info.has_pdf = true; info.pdf_url = r.pdf_url; if (r.pdf_filename) info.pdf_filename = r.pdf_filename;
    lastCompiled.set(jobId, yaml);
    renderError = null;
    rendering = false;
    toast('Render Complete!', 'success');
    if (layout === 'Tabbed' && switchToPreview) { view = 'preview'; renderWorkspace(); return; }
    removeBusy(); refreshPreview();
  } catch (e) {
    renderError = e.detail || e.message;
    rendering = false;
    removeBusy();
  }
  refreshActions();
  showError();
}
function removeBusy() {
  els.work.querySelectorAll('.cv-busy').forEach((b) => b.remove());
  els.work.querySelectorAll('.cv-fab').forEach((b) => { b.disabled = false; });
}
function refreshPreview() { els.work.querySelectorAll('.cv-preview').forEach((p) => p.replaceWith(buildPreview())); }

// ---------------------------------------------------------------- AI auto-tailor (NDJSON stream)
async function autoTailor() {
  abort?.abort();
  abort = new AbortController();
  const list = h('ul');
  const label = h('b', iconText('brain', 'Ghostwriter is working...'));
  const card = h('.card.cv-ai-status', h('.row', h('.cv-spin'), label), list);
  clear(els.ai); els.ai.append(card);
  const q = dryRun ? '?dry_run=true' : '';
  try {
    const res = await fetch(`/api/cv/${encodeURIComponent(jobId)}/tailor${q}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ yaml: getBuffer(jobId) || '' }), signal: abort.signal,
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try { detail = (await res.json()).detail || detail; } catch { /* non-JSON error body */ }
      throw new Error(detail);
    }
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let nl;
      while ((nl = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, nl).trim(); buf = buf.slice(nl + 1);
        if (line) handleAiEvent(JSON.parse(line), { list, label, card });
      }
    }
  } catch (e) {
    if (e.name === 'AbortError') return;
    tailorFailed({ label, card }, e.message);
  }
}
const setLabel = (label, name, text, cls) => clear(label).append(icon(name, { cls }), ' ', text);
function tailorFailed({ label, card }, detail) {
  setLabel(label, 'x-circle', 'Tailoring Failed!', 'bad');
  card.querySelector('.cv-spin')?.remove();
  card.append(alert('error', `Failed to tailor CV: ${detail}`));
}
function handleAiEvent(ev, { list, label, card }) {
  if (ev.type === 'status') {
    list.append(h('li', ev.icon ? iconText(ev.icon, ev.msg, { cls: ev.icon === 'check-circle' ? 'ok' : '' }) : ev.msg));
    if (AI_PHASE_ICONS.has(ev.icon)) setLabel(label, 'brain', ev.msg);
  } else if (ev.type === 'done') {
    replaceEditorText(ev.yaml);
    aiResult = ev;
    toast('AI updates applied!', 'success');
    card.remove();
    renderStrategy();
  } else if (ev.type === 'error') {
    tailorFailed({ label, card }, ev.detail);
  }
}
const paragraphs = (text) => String(text || '').split(/\n{2,}/).map((p) => h('p', p));
function renderStrategy() {
  clear(els.ai);
  if (!aiResult?.strategy) return;
  els.ai.append(h('details.expander.cv-strategy', h('summary', iconText('chart-bar', 'AI Strategy & Gaps')), h('.body',
    ...paragraphs(aiResult.strategy),
    aiResult.gap_analysis ? [h('hr'), h('h4', iconText('alert-triangle', 'Gap Analysis', { cls: 'warn' })), alert('warn', ...paragraphs(aiResult.gap_analysis))] : null,
    aiResult.reasoning ? [h('hr'), h('h4', iconText('message', 'Reasoning')), h('.small.muted.cv-reasoning', aiResult.reasoning)] : null,
  )));
}

// ---------------------------------------------------------------- CodeMirror (CDN, once)
async function loadCodeMirror() {
  if (cmLib) return;
  try {
    const [cm, ly, od] = await Promise.all(CM_URLS.map((u) => import(u)));
    cmLib = { EditorView: cm.EditorView, basicSetup: cm.basicSetup, yaml: ly.yaml, oneDark: od.oneDark };
  } catch (e) {
    console.warn('CodeMirror CDN unavailable, using plain textarea', e);
  }
}
