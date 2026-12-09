'use strict';
/* NV 文字起こし — フロントエンド(ビルド不要の素のJS) */

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const ERR_MARK = '\u0000ERROR:';

const state = {
  config: null,
  list: [],
  query: '',
  cur: null,          // 開いている録音(segments含む)
  tquery: '',
  marks: [], markIdx: -1,
  activeIdx: -1,
  aiBusy: false,
};

// ---------------- 共通 ----------------
async function api(url, opts = {}) {
  const o = { ...opts, headers: { ...(opts.headers || {}) } };
  if (o.body && !(o.body instanceof FormData) && typeof o.body !== 'string') {
    o.body = JSON.stringify(o.body);
    o.headers['Content-Type'] = 'application/json';
  }
  const r = await fetch(url, o);
  if (r.status === 401 && !url.endsWith('/api/login')) { showLogin(); throw new Error('ログインしてください'); }
  if (!r.ok) {
    let msg = `エラー (${r.status})`;
    try { const d = await r.json(); if (d.detail) msg = typeof d.detail === 'string' ? d.detail : JSON.stringify(d.detail); } catch {}
    throw new Error(msg);
  }
  const ct = r.headers.get('content-type') || '';
  return ct.includes('application/json') ? r.json() : r;
}

function toast(msg, ms = 2600) {
  const t = $('#toast');
  t.textContent = msg; t.classList.remove('hidden');
  clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.add('hidden'), ms);
}

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function fmtTime(sec, forceH = false) {
  sec = Math.max(0, Math.floor(sec || 0));
  const h = Math.floor(sec / 3600), m = Math.floor(sec % 3600 / 60), s = sec % 60;
  const mm = String(m).padStart(2, '0'), ss = String(s).padStart(2, '0');
  return (h || forceH) ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}
function fmtDate(ts) {
  const d = new Date(ts * 1000), now = new Date();
  const hm = `${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`;
  if (d.toDateString() === now.toDateString()) return `今日 ${hm}`;
  const y = d.getFullYear() === now.getFullYear() ? '' : `${d.getFullYear()}/`;
  return `${y}${d.getMonth() + 1}/${d.getDate()} ${hm}`;
}
const STATUS = { recording: '録音中', queued: '待機中', processing: '処理中', done: '', error: 'エラー' };

function fillSpeakerSelect(sel, value = 0) {
  sel.innerHTML = '<option value="0">自動</option>' +
    Array.from({ length: 10 }, (_, i) => `<option value="${i + 1}">${i + 1}人</option>`).join('');
  sel.value = String(value);
}

// ---------------- 起動・ログイン ----------------
async function boot() {
  const me = await api('/api/me');
  if (me.auth_required && !me.authed) return showLogin();
  start();
}
function showLogin() {
  $('#app').classList.add('hidden');
  $('#login').classList.remove('hidden');
  $('#login-pass').focus();
}
$('#login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    await api('/api/login', { method: 'POST', body: { password: $('#login-pass').value } });
    $('#login').classList.add('hidden');
    start();
  } catch (err) { $('#login-err').textContent = err.message; }
});

let started = false;
async function start() {
  $('#app').classList.remove('hidden');
  if (started) return;
  started = true;
  state.config = await api('/api/config');
  const c = state.config;
  $('#engine-badge').textContent = c.engine === 'local' ? `社内処理 · ${c.model}` : c.engine === 'openai' ? `外部API · ${c.model}` : 'テストモード';
  const pn = $('#privacy-note');
  if (c.engine_sends_audio_outside) { pn.textContent = '⚠ 現在の設定では、音声が外部の音声認識APIに送信されます。'; pn.classList.add('warn'); }
  else pn.textContent = '🔒 音声は社内のこのサーバーだけで文字起こしされます。' + (c.ai_enabled ? '(AI要約を使うときは本文テキストのみAnthropic社に送信)' : '');
  $('#sum-template').innerHTML = c.templates.map((t) => `<option value="${t.id}">${t.label}</option>`).join('') + '<option value="custom">自由に指示する…</option>';
  $$('.ai-off').forEach((el) => el.classList.toggle('hidden', c.ai_enabled));
  if (!c.ai_enabled) { $('#btn-summarize').disabled = true; $('#chat-form').classList.add('hidden'); $('#chat-suggest').classList.add('hidden'); }
  ['#r-speakers', '#u-speakers', '#re-speakers'].forEach((s) => fillSpeakerSelect($(s)));
  await loadList();
  route();
  setInterval(poll, 2500);
}

// ---------------- 一覧 ----------------
async function loadList() {
  state.list = await api('/api/recordings?q=' + encodeURIComponent(state.query));
  renderList();
}
function renderList() {
  const ul = $('#rec-list');
  if (!state.list.length) {
    ul.innerHTML = `<li class="empty">${state.query ? '見つかりませんでした' : 'まだ録音はありません'}</li>`;
    return;
  }
  ul.innerHTML = state.list.map((r) => {
    const st = STATUS[r.status];
    const prog = r.status === 'processing' ? ` ${Math.round((r.progress || 0) * 100)}%` : '';
    const hit = state.query && r.hit ? `<div class="hit">…${highlight(r.hit, state.query)}</div>` : '';
    return `<li data-id="${r.id}" class="${state.cur && state.cur.id === r.id ? 'active' : ''}">
      <div class="t">${esc(r.title)}</div>
      <div class="m"><span>${fmtDate(r.created_at)}</span>${r.duration ? `<span>${fmtTime(r.duration)}</span>` : ''}
      ${st ? `<span class="badge ${r.status}">${st}${prog}</span>` : ''}</div>${hit}</li>`;
  }).join('');
}
function highlight(text, q) {
  const i = text.toLowerCase().indexOf(q.toLowerCase());
  if (i < 0) return esc(text.slice(0, 60));
  const s = Math.max(0, i - 15);
  return esc(text.slice(s, i)) + '<mark>' + esc(text.slice(i, i + q.length)) + '</mark>' + esc(text.slice(i + q.length, i + q.length + 40));
}
$('#rec-list').addEventListener('click', (e) => {
  const li = e.target.closest('li[data-id]');
  if (li) location.hash = '#/r/' + li.dataset.id;
});
let searchT;
$('#search').addEventListener('input', (e) => {
  clearTimeout(searchT);
  searchT = setTimeout(() => { state.query = e.target.value.trim(); loadList(); }, 250);
});

async function poll() {
  const busy = state.list.some((r) => ['queued', 'processing', 'recording'].includes(r.status));
  if (busy) await loadList().catch(() => {});
  const cur = state.cur;
  if (cur && ['queued', 'processing'].includes(cur.status)) {
    const fresh = await api('/api/recordings/' + cur.id).catch(() => null);
    if (!fresh || !state.cur || state.cur.id !== fresh.id) return;
    const finished = fresh.status !== cur.status && ['done', 'error'].includes(fresh.status);
    if (finished || fresh.segments.length !== cur.segments.length) {
      setCurrent(fresh);
      if (fresh.status === 'done') toast('文字起こしが完了しました');
    } else {
      Object.assign(cur, { status: fresh.status, progress: fresh.progress, stage: fresh.stage, queue_position: fresh.queue_position });
      renderStatus();
    }
  }
}

// ---------------- ルーティング ----------------
function route() {
  const m = location.hash.match(/^#\/r\/(\w+)/);
  if (m) openRecording(m[1]);
  else showHome();
}
window.addEventListener('hashchange', route);

function showHome() {
  state.cur = null;
  $('#audio').pause();
  $('#view-detail').classList.add('hidden');
  $('#view-home').classList.remove('hidden');
  $('#app').classList.remove('in-detail');
  renderList();
}

async function openRecording(id) {
  try {
    const rec = await api('/api/recordings/' + id);
    setCurrent(rec);
  } catch (e) { toast(e.message); location.hash = ''; }
}

function setCurrent(rec) {
  const sameRec = state.cur && state.cur.id === rec.id;
  state.cur = rec;
  state.activeIdx = -1;
  $('#view-home').classList.add('hidden');
  $('#view-detail').classList.remove('hidden');
  $('#app').classList.add('in-detail');
  if (document.activeElement !== $('#d-title')) $('#d-title').value = rec.title;
  renderMeta();
  renderStatus();
  renderSpeakersBar();
  renderTranscript();
  const audio = $('#audio');
  if (rec.audio_url && audio.dataset.url !== rec.audio_url + rec.id) {
    audio.dataset.url = rec.audio_url + rec.id;
    audio.src = rec.audio_url;
    audio.playbackRate = Number($('#p-rate').value);
  } else if (!rec.audio_url) { audio.removeAttribute('src'); audio.dataset.url = ''; updatePlayer(); }
  if (!sameRec) {
    $('#summary').innerHTML = rec.summary ? md(rec.summary) : '';
    $('#sum-foot').classList.toggle('hidden', !rec.summary);
    $('#sum-editor').classList.add('hidden');
    $('#summary').classList.remove('hidden');
    if (rec.summary_template) $('#sum-template').value = rec.summary_template;
    $('#memo').value = rec.memo || '';
    $('#memo-state').textContent = '';
    loadChat();
  }
  renderList();
}

function renderMeta() {
  const r = state.cur;
  const parts = [fmtDate(r.created_at)];
  if (r.duration) parts.push(fmtTime(r.duration));
  const n = Object.keys(r.speakers || {}).length;
  if (n) parts.push(`話者 ${n}人`);
  parts.push({ upload: 'ファイル取り込み', record: '録音', live: 'リアルタイム録音' }[r.source] || '');
  if (r.original_name && r.source === 'upload') parts.push(r.original_name);
  $('#d-meta').innerHTML = parts.filter(Boolean).map((p) => `<span>${esc(p)}</span>`).join('');
}

function renderStatus() {
  const r = state.cur, bar = $('#d-status');
  bar.classList.remove('error');
  if (r.status === 'done') { bar.classList.add('hidden'); return; }
  bar.classList.remove('hidden');
  if (r.status === 'error') {
    bar.classList.add('error');
    bar.innerHTML = `⚠ <span>${esc(r.error || '処理に失敗しました')}</span> <button class="btn tiny" onclick="openRetranscribe()">再実行</button>`;
  } else if (r.status === 'queued') {
    const draft = r.segments.length ? '(下書きを表示中)' : '';
    bar.innerHTML = `⏳ <span>順番待ちです${r.queue_position > 1 ? `(${r.queue_position}番目)` : ''}${draft}</span>`;
  } else if (r.status === 'processing') {
    const pct = Math.round((r.progress || 0) * 100);
    const draft = r.source === 'live' && r.segments.length ? ' — 高精度で仕上げ中(下書きを表示中)' : '';
    bar.innerHTML = `<span>⚙ ${esc(r.stage || '処理中')}${draft}</span><div class="prog"><i style="width:${pct}%"></i></div><span>${pct}%</span>`;
  } else if (r.status === 'recording') {
    bar.innerHTML = '● 録音中です';
  }
}

// ---------------- 話者 ----------------
function speakerKeys() { return Object.keys(state.cur.speakers || {}).sort((a, b) => a.localeCompare(b, 'en', { numeric: true })); }
function speakerClass(key) { const i = speakerKeys().indexOf(key); return 'c' + ((i < 0 ? 7 : i) % 8); }
function speakerName(key) { return (state.cur.speakers || {})[key] || key || '—'; }

function renderSpeakersBar() {
  const keys = speakerKeys();
  $('#speakers-bar').innerHTML = keys.length > 0
    ? keys.map((k) => `<button class="chip ${speakerClass(k)}" data-rename="${k}" title="クリックで名前を変更">${esc(speakerName(k))}</button>`).join('')
    : '';
}
$('#speakers-bar').addEventListener('click', (e) => {
  const b = e.target.closest('[data-rename]');
  if (b) renameSpeaker(b.dataset.rename);
});

async function renameSpeaker(key) {
  const name = prompt('話者の名前', speakerName(key));
  if (name == null) return;
  const speakers = { ...state.cur.speakers, [key]: name.trim() || key };
  await saveSpeakers(speakers);
}
async function saveSpeakers(speakers) {
  await api('/api/recordings/' + state.cur.id, { method: 'PATCH', body: { speakers } });
  state.cur.speakers = speakers;
  renderSpeakersBar(); renderTranscript(); renderMeta();
}

function openSpeakerMenu(btn, seg) {
  const menu = $('#spk-menu');
  const keys = speakerKeys();
  menu.innerHTML = '<div class="mlabel">この発言の話者</div>' +
    keys.map((k) => `<button data-set="${k}">${k === seg.speaker ? '✓ ' : '　'}${esc(speakerName(k))}</button>`).join('') +
    '<button data-new="1">＋ 新しい話者</button><hr>' +
    `<button data-rename="${seg.speaker}">「${esc(speakerName(seg.speaker))}」の名前を変更</button>`;
  const r = btn.getBoundingClientRect();
  menu.style.left = Math.min(r.left, innerWidth - 230) + 'px';
  menu.style.top = Math.min(r.bottom + 4, innerHeight - 300) + 'px';
  menu.classList.remove('hidden');
  menu.onclick = async (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    menu.classList.add('hidden');
    try {
      if (b.dataset.rename !== undefined) return renameSpeaker(b.dataset.rename);
      let key = b.dataset.set;
      if (b.dataset.new) {
        const name = prompt('新しい話者の名前');
        if (!name) return;
        let n = keys.length + 1;
        while (state.cur.speakers['S' + n]) n++;
        key = 'S' + n;
        await saveSpeakers({ ...state.cur.speakers, [key]: name.trim() });
      }
      await api(`/api/recordings/${state.cur.id}/segments/${seg.id}`, { method: 'PATCH', body: { speaker: key } });
      seg.speaker = key;
      renderTranscript();
    } catch (err) { toast(err.message); }
  };
}
document.addEventListener('click', (e) => {
  if (!e.target.closest('#spk-menu') && !e.target.closest('.seg .chip')) $('#spk-menu').classList.add('hidden');
  if (!e.target.closest('.dropdown')) $$('.dropdown .menu').forEach((m) => m.classList.add('hidden'));
});

// ---------------- 本文 ----------------
function renderTranscript() {
  const r = state.cur, box = $('#transcript');
  const segs = r.segments || [];
  if (!segs.length) {
    const msg = { queued: '順番待ちです。しばらくお待ちください。', processing: '文字起こし中です…', error: '文字起こしできませんでした。', recording: '録音中です…' }[r.status] || '文字が検出されませんでした。';
    box.innerHTML = `<div class="empty-t">${msg}</div>`;
    return;
  }
  const q = state.tquery.toLowerCase();
  const editable = !q && r.status !== 'processing';
  let prev = null;
  box.innerHTML = segs.map((s, i) => {
    const cont = prev && prev.speaker === s.speaker && s.start - prev.end < 3;
    prev = s;
    let text = esc(s.text);
    if (q) text = markText(s.text, q);
    return `<div class="seg${cont ? ' cont' : ''}" data-i="${i}">
      <div class="who"><button class="chip ${speakerClass(s.speaker)}">${esc(speakerName(s.speaker))}</button>
      <button class="time" data-t="${s.start}">${fmtTime(s.start)}</button></div>
      <div class="text" ${editable ? 'contenteditable="true" spellcheck="false"' : ''}>${text}</div></div>`;
  }).join('');
  state.activeIdx = -1;
  if (q) collectMarks(); else { state.marks = []; $('#t-count').textContent = ''; }
  syncActive(true);
}
function markText(text, q) {
  let out = '', i = 0;
  const low = text.toLowerCase();
  while (true) {
    const j = low.indexOf(q, i);
    if (j < 0) break;
    out += esc(text.slice(i, j)) + '<mark>' + esc(text.slice(j, j + q.length)) + '</mark>';
    i = j + q.length;
  }
  return out + esc(text.slice(i));
}
function collectMarks() {
  state.marks = $$('#transcript mark');
  state.markIdx = state.marks.length ? 0 : -1;
  $('#t-count').textContent = state.marks.length ? `1 / ${state.marks.length}` : '0件';
  focusMark();
}
function focusMark() {
  state.marks.forEach((m) => m.classList.remove('cur'));
  const m = state.marks[state.markIdx];
  if (!m) return;
  m.classList.add('cur');
  m.scrollIntoView({ block: 'center' });
  $('#t-count').textContent = `${state.markIdx + 1} / ${state.marks.length}`;
}
function stepMark(d) {
  if (!state.marks.length) return;
  state.markIdx = (state.markIdx + d + state.marks.length) % state.marks.length;
  focusMark();
}
let tsearchT;
$('#t-search').addEventListener('input', (e) => {
  clearTimeout(tsearchT);
  tsearchT = setTimeout(() => { state.tquery = e.target.value.trim(); renderTranscript(); }, 200);
});
$('#t-search').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); stepMark(e.shiftKey ? -1 : 1); } });
$('#t-prev').onclick = () => stepMark(-1);
$('#t-next').onclick = () => stepMark(1);

const tbox = $('#transcript');
tbox.addEventListener('click', (e) => {
  const segEl = e.target.closest('.seg');
  if (!segEl) return;
  const seg = state.cur.segments[Number(segEl.dataset.i)];
  if (e.target.closest('.time')) { seek(seg.start, true); return; }
  if (e.target.closest('.chip')) { e.stopPropagation(); openSpeakerMenu(e.target.closest('.chip'), seg); }
});
tbox.addEventListener('focusin', (e) => {
  const t = e.target.closest('.text');
  if (t) t.dataset.orig = t.innerText;
});
tbox.addEventListener('keydown', (e) => {
  const t = e.target.closest('.text');
  if (!t) return;
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); t.blur(); }
  if (e.key === 'Escape') { t.innerText = t.dataset.orig; t.blur(); }
});
tbox.addEventListener('paste', (e) => {
  if (!e.target.closest('.text')) return;
  e.preventDefault();
  document.execCommand('insertText', false, e.clipboardData.getData('text/plain'));
});
tbox.addEventListener('focusout', async (e) => {
  const t = e.target.closest('.text');
  if (!t) return;
  const segEl = t.closest('.seg');
  const seg = state.cur.segments[Number(segEl.dataset.i)];
  const text = t.innerText.replace(/\n+$/, '').trim();
  if (text === seg.text) return;
  if (!text) { t.innerText = seg.text; return; }
  try {
    await api(`/api/recordings/${state.cur.id}/segments/${seg.id}`, { method: 'PATCH', body: { text } });
    seg.text = text;
    segEl.classList.remove('saved'); void segEl.offsetWidth; segEl.classList.add('saved');
  } catch (err) { toast('保存できませんでした: ' + err.message); t.innerText = seg.text; }
});

// ---------------- プレーヤー ----------------
const audio = $('#audio');
function seek(t, play = false) {
  if (!audio.src) return;
  audio.currentTime = Math.max(0, t);
  if (play) audio.play();
  syncActive(true);
}
$('#p-play').onclick = () => (audio.paused ? audio.play() : audio.pause());
$('#p-back').onclick = () => seek(audio.currentTime - 10);
$('#p-fwd').onclick = () => seek(audio.currentTime + 10);
$('#p-rate').onchange = (e) => { audio.playbackRate = Number(e.target.value); };
audio.addEventListener('play', () => { $('#p-play').textContent = '❚❚'; });
audio.addEventListener('pause', () => { $('#p-play').textContent = '▶'; });
let seeking = false;
$('#p-seek').addEventListener('input', (e) => {
  seeking = true;
  const d = audio.duration || state.cur?.duration || 0;
  $('#p-time').textContent = `${fmtTime(d * e.target.value / 1000)} / ${fmtTime(d)}`;
});
$('#p-seek').addEventListener('change', (e) => {
  seeking = false;
  const d = audio.duration || state.cur?.duration || 0;
  seek(d * e.target.value / 1000);
});
function updatePlayer() {
  const d = audio.duration || state.cur?.duration || 0;
  if (!seeking) {
    $('#p-time').textContent = `${fmtTime(audio.currentTime)} / ${fmtTime(d)}`;
    $('#p-seek').value = d ? Math.round(audio.currentTime / d * 1000) : 0;
  }
  syncActive(false);
}
audio.addEventListener('timeupdate', updatePlayer);
audio.addEventListener('loadedmetadata', updatePlayer);

function syncActive(force) {
  const segs = state.cur?.segments || [];
  if (!segs.length) return;
  const t = audio.currentTime;
  let lo = 0, hi = segs.length - 1, idx = -1;
  while (lo <= hi) { const mid = (lo + hi) >> 1; if (segs[mid].start <= t + 0.05) { idx = mid; lo = mid + 1; } else hi = mid - 1; }
  if (idx === state.activeIdx && !force) return;
  const els = tbox.children;
  if (els[state.activeIdx]) els[state.activeIdx].classList.remove('active');
  state.activeIdx = idx;
  const el = els[idx];
  if (!el || !el.classList.contains('seg')) return;
  el.classList.add('active');
  const editing = document.activeElement && document.activeElement.closest && document.activeElement.closest('.text');
  if ($('#follow').checked && !editing && !state.tquery && (!audio.paused || force)) {
    const r = el.getBoundingClientRect(), b = tbox.getBoundingClientRect();
    if (r.top < b.top + 40 || r.bottom > b.bottom - 40) el.scrollIntoView({ block: 'center' });
  }
}

document.addEventListener('keydown', (e) => {
  if (!state.cur || $('#view-detail').classList.contains('hidden')) return;
  const tag = (e.target.tagName || '').toLowerCase();
  if (['input', 'textarea', 'select'].includes(tag) || e.target.isContentEditable) return;
  if ($$('dialog[open]').length) return;
  if (e.code === 'Space') { e.preventDefault(); $('#p-play').click(); }
  else if (e.key === 'ArrowLeft') { e.preventDefault(); seek(audio.currentTime - 5); }
  else if (e.key === 'ArrowRight') { e.preventDefault(); seek(audio.currentTime + 5); }
});

// ---------------- タイトル・メモ・メニュー ----------------
$('#btn-back').onclick = () => { location.hash = ''; };
$('#d-title').addEventListener('keydown', (e) => { if (e.key === 'Enter') e.target.blur(); });
$('#d-title').addEventListener('change', async (e) => {
  try {
    const r = await api('/api/recordings/' + state.cur.id, { method: 'PATCH', body: { title: e.target.value } });
    state.cur.title = r.title; e.target.value = r.title;
    const item = state.list.find((x) => x.id === r.id); if (item) item.title = r.title;
    renderList();
  } catch (err) { toast(err.message); }
});
let memoT;
$('#memo').addEventListener('input', () => {
  $('#memo-state').textContent = '保存待ち…';
  clearTimeout(memoT);
  const id = state.cur.id;
  memoT = setTimeout(async () => {
    try {
      await api('/api/recordings/' + id, { method: 'PATCH', body: { memo: $('#memo').value } });
      if (state.cur && state.cur.id === id) { state.cur.memo = $('#memo').value; $('#memo-state').textContent = '保存しました'; }
    } catch (err) { $('#memo-state').textContent = '保存できませんでした'; }
  }, 700);
});

function toggleMenu(btn, menu) {
  btn.addEventListener('click', (e) => {
    e.stopPropagation();
    const open = menu.classList.contains('hidden');
    $$('.dropdown .menu').forEach((m) => m.classList.add('hidden'));
    menu.classList.toggle('hidden', !open);
  });
}
toggleMenu($('#btn-export'), $('#export-menu'));
toggleMenu($('#btn-more'), $('#more-menu'));

$('#export-menu').addEventListener('click', async (e) => {
  const b = e.target.closest('button[data-fmt]');
  if (!b) return;
  $('#export-menu').classList.add('hidden');
  const id = state.cur.id;
  const fmt = b.dataset.fmt;
  if (fmt === 'copy') {
    const r = await api(`/api/recordings/${id}/export?fmt=txt`);
    await navigator.clipboard.writeText(await r.text());
    return toast('コピーしました');
  }
  const url = fmt === 'txt-plain' ? `/api/recordings/${id}/export?fmt=txt&time=0&speaker=0` : `/api/recordings/${id}/export?fmt=${fmt}`;
  const a = document.createElement('a'); a.href = url; a.download = ''; document.body.appendChild(a); a.click(); a.remove();
});

$('#btn-delete').onclick = async () => {
  $('#more-menu').classList.add('hidden');
  if (!confirm(`「${state.cur.title}」を削除します。音声・本文・要約がすべて消え、元に戻せません。よろしいですか?`)) return;
  try {
    await api('/api/recordings/' + state.cur.id, { method: 'DELETE' });
    toast('削除しました');
    location.hash = '';
    await loadList();
  } catch (err) { toast(err.message); }
};

function openRetranscribe() {
  $('#more-menu').classList.add('hidden');
  $('#re-lang').value = state.cur.language || 'ja';
  $('#re-speakers').value = String(state.cur.num_speakers || 0);
  $('#re-dialog').showModal();
}
window.openRetranscribe = openRetranscribe;
$('#btn-retranscribe').onclick = openRetranscribe;
$('#re-dialog').addEventListener('close', async () => {
  if ($('#re-dialog').returnValue !== 'ok') return;
  try {
    const r = await api(`/api/recordings/${state.cur.id}/retranscribe`, {
      method: 'POST', body: { language: $('#re-lang').value, num_speakers: Number($('#re-speakers').value) },
    });
    Object.assign(state.cur, r);
    renderStatus(); renderTranscript();
    loadList();
  } catch (err) { toast(err.message); }
});

// ---------------- タブ ----------------
$$('.tab').forEach((t) => t.addEventListener('click', () => {
  $$('.tab').forEach((x) => x.classList.toggle('active', x === t));
  $$('.tab-body').forEach((b) => b.classList.toggle('hidden', b.id !== 'tab-' + t.dataset.tab));
}));

// ---------------- Markdown(最小限・安全) ----------------
function inline(s) {
  return s
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\[(\d{1,2}):(\d{2}):(\d{2})\]/g, (m, h, mi, se) => `<span class="ts" data-t="${+h * 3600 + +mi * 60 + +se}">${m}</span>`)
    .replace(/\[(\d{1,2}):(\d{2})\]/g, (m, mi, se) => `<span class="ts" data-t="${+mi * 60 + +se}">${m}</span>`);
}
function md(src) {
  const lines = esc(src).split('\n');
  let html = '', list = null, para = [];
  const flushP = () => { if (para.length) { html += `<p>${inline(para.join('<br>'))}</p>`; para = []; } };
  const flushL = () => { if (list) { html += `</${list}>`; list = null; } };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i], t = line.trim();
    if (/^\|.*\|$/.test(t) && i + 1 < lines.length && /^\|[\s:|-]+\|$/.test(lines[i + 1].trim())) {
      flushP(); flushL();
      const cells = (row) => row.trim().replace(/^\||\|$/g, '').split('|').map((c) => inline(c.trim()));
      html += '<table><thead><tr>' + cells(t).map((c) => `<th>${c}</th>`).join('') + '</tr></thead><tbody>';
      i += 2;
      while (i < lines.length && /^\|.*\|$/.test(lines[i].trim())) { html += '<tr>' + cells(lines[i]).map((c) => `<td>${c}</td>`).join('') + '</tr>'; i++; }
      html += '</tbody></table>'; i--; continue;
    }
    let m;
    if ((m = t.match(/^(#{1,4})\s+(.*)$/))) { flushP(); flushL(); const lv = Math.min(3, m[1].length + 1); html += `<h${lv}>${inline(m[2])}</h${lv}>`; }
    else if ((m = t.match(/^[-*・]\s+(.*)$/))) { flushP(); if (list !== 'ul') { flushL(); html += '<ul>'; list = 'ul'; } html += `<li>${inline(m[1])}</li>`; }
    else if ((m = t.match(/^\d+[.)]\s+(.*)$/))) { flushP(); if (list !== 'ol') { flushL(); html += '<ol>'; list = 'ol'; } html += `<li>${inline(m[1])}</li>`; }
    else if (!t) { flushP(); flushL(); }
    else if (/^-{3,}$/.test(t)) { flushP(); flushL(); html += '<hr>'; }
    else { flushL(); para.push(t); }
  }
  flushP(); flushL();
  return html;
}
document.addEventListener('click', (e) => {
  const ts = e.target.closest('.md .ts');
  if (ts) seek(Number(ts.dataset.t), true);
});

// ---------------- AI ----------------
async function streamInto(url, body, el, onDone) {
  state.aiBusy = true;
  let text = '';
  el.classList.add('typing');
  try {
    const r = await api(url, { method: 'POST', body });
    const reader = r.body.getReader();
    const dec = new TextDecoder();
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      text += dec.decode(value, { stream: true });
      const k = text.indexOf(ERR_MARK);
      if (k >= 0) throw new Error(text.slice(k + ERR_MARK.length));
      el.innerHTML = md(text);
      el.parentElement.scrollTop = el.parentElement.scrollHeight;
    }
    onDone && onDone(text);
    return text;
  } finally {
    el.classList.remove('typing');
    state.aiBusy = false;
  }
}

$('#sum-template').addEventListener('change', (e) => $('#sum-custom').classList.toggle('hidden', e.target.value !== 'custom'));
$('#btn-summarize').onclick = async () => {
  if (state.aiBusy) return;
  if (!state.cur.segments.length) return toast('文字起こしがまだありません');
  if (state.cur.summary && !confirm('今の要約を作り直します。よろしいですか?')) return;
  const btn = $('#btn-summarize'); btn.disabled = true; btn.textContent = '作成中…';
  const id = state.cur.id;
  const el = $('#summary');
  el.classList.remove('hidden'); $('#sum-editor').classList.add('hidden'); $('#sum-foot').classList.add('hidden');
  el.innerHTML = '';
  try {
    await streamInto(`/api/recordings/${id}/summary`, { template: $('#sum-template').value, custom: $('#sum-custom').value }, el, (t) => {
      if (state.cur && state.cur.id === id) { state.cur.summary = t; $('#sum-foot').classList.remove('hidden'); }
    });
  } catch (err) {
    el.innerHTML = `<p class="err">${esc(err.message)}</p>`;
  } finally { btn.disabled = false; btn.textContent = '作成'; }
};
$('#btn-sum-copy').onclick = async () => { await navigator.clipboard.writeText(state.cur.summary || ''); toast('コピーしました'); };
$('#btn-sum-edit').onclick = async () => {
  const ed = $('#sum-editor'), view = $('#summary'), btn = $('#btn-sum-edit');
  if (ed.classList.contains('hidden')) {
    ed.value = state.cur.summary || ''; ed.classList.remove('hidden'); view.classList.add('hidden'); btn.textContent = '保存';
  } else {
    try {
      await api('/api/recordings/' + state.cur.id, { method: 'PATCH', body: { summary: ed.value } });
      state.cur.summary = ed.value; view.innerHTML = md(ed.value);
      ed.classList.add('hidden'); view.classList.remove('hidden'); btn.textContent = '編集';
      toast('保存しました');
    } catch (err) { toast(err.message); }
  }
};

async function loadChat() {
  const log = $('#chat-log');
  log.innerHTML = '';
  if (!state.config.ai_enabled) return;
  const msgs = await api(`/api/recordings/${state.cur.id}/chat`).catch(() => []);
  msgs.forEach((m) => addMsg(m.role, m.content));
}
function addMsg(role, content) {
  const d = document.createElement('div');
  d.className = 'msg ' + role;
  if (role === 'user') d.textContent = content; else d.innerHTML = `<div class="md">${md(content)}</div>`;
  $('#chat-log').appendChild(d);
  return d;
}
async function sendChat(q) {
  if (!q || state.aiBusy) return;
  if (!state.cur.segments.length) return toast('文字起こしがまだありません');
  addMsg('user', q);
  const d = addMsg('assistant', '');
  const el = d.querySelector('.md');
  $('#chat-input').value = '';
  try { await streamInto(`/api/recordings/${state.cur.id}/chat`, { question: q }, el); }
  catch (err) { el.innerHTML = `<p class="err">${esc(err.message)}</p>`; }
}
$('#chat-form').addEventListener('submit', (e) => { e.preventDefault(); sendChat($('#chat-input').value.trim()); });
$('#chat-input').addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); sendChat(e.target.value.trim()); }
});
$('#chat-suggest').addEventListener('click', (e) => { if (e.target.tagName === 'BUTTON') sendChat(e.target.textContent); });
$('#chat-clear').onclick = async () => {
  if (!confirm('この録音のAIとの会話を消去しますか?')) return;
  await api(`/api/recordings/${state.cur.id}/chat`, { method: 'DELETE' });
  $('#chat-log').innerHTML = '';
};

// ---------------- 取り込み ----------------
let pendingFiles = [];
function pickFiles() { $('#file-input').value = ''; $('#file-input').click(); }
$('#btn-upload').onclick = pickFiles;
$('#home-upload').onclick = pickFiles;
$('#file-input').addEventListener('change', (e) => openUpload([...e.target.files]));
function openUpload(files) {
  files = files.filter((f) => /^(audio|video)\//.test(f.type) || /\.(m4a|mp3|wav|mp4|mov|webm|ogg|oga|opus|flac|aac|wma|mkv|avi|wmv|3gp|amr|caf)$/i.test(f.name));
  if (!files.length) return toast('音声・動画ファイルを選んでください');
  pendingFiles = files;
  $('#up-files').innerHTML = files.map((f) => `<li><span>${esc(f.name)}</span><span class="muted">${(f.size / 1048576).toFixed(1)} MB</span></li>`).join('');
  $('#up-dialog').showModal();
}
$('#up-dialog').addEventListener('close', async () => {
  if ($('#up-dialog').returnValue !== 'ok') return;
  const files = pendingFiles; pendingFiles = [];
  let first = null;
  for (let i = 0; i < files.length; i++) {
    try {
      const rec = await uploadFile(files[i], {
        language: $('#u-lang').value, num_speakers: $('#u-speakers').value,
      }, (p) => toast(`アップロード中 ${files.length > 1 ? `${i + 1}/${files.length} ` : ''}${Math.round(p * 100)}%`, 60000));
      first = first || rec;
      await loadList();
    } catch (err) { toast(`${files[i].name}: ${err.message}`, 5000); }
  }
  if (first) { toast('アップロード完了。文字起こしを始めました'); location.hash = '#/r/' + first.id; }
});
function uploadFile(file, fields, onProgress, filename) {
  return new Promise((resolve, reject) => {
    const fd = new FormData();
    fd.append('file', file, filename || file.name);
    Object.entries(fields).forEach(([k, v]) => fd.append(k, v));
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/recordings');
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress && onProgress(e.loaded / e.total);
    xhr.onload = () => {
      let d = {}; try { d = JSON.parse(xhr.responseText); } catch {}
      if (xhr.status === 401) { showLogin(); return reject(new Error('ログインしてください')); }
      xhr.status < 300 ? resolve(d) : reject(new Error(d.detail || `エラー (${xhr.status})`));
    };
    xhr.onerror = () => reject(new Error('通信エラー'));
    xhr.send(fd);
  });
}
const drop = $('#drop');
['dragenter', 'dragover'].forEach((ev) => document.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach((ev) => document.addEventListener(ev, (e) => { e.preventDefault(); if (ev === 'drop' || !e.relatedTarget) drop.classList.remove('over'); }));
document.addEventListener('drop', (e) => { if (e.dataTransfer?.files?.length) openUpload([...e.dataTransfer.files]); });

// ---------------- 録音 ----------------
const rec = { active: false };
function openRecordDialog() {
  if (rec.active) return;
  if (!navigator.mediaDevices?.getUserMedia) return alert('このブラウザでは録音できません(https または localhost で開いてください)');
  $('#r-title').value = '';
  $('#rec-dialog').showModal();
}
$('#btn-record').onclick = openRecordDialog;
$('#home-record').onclick = openRecordDialog;
$('#rec-dialog').addEventListener('close', () => {
  if ($('#rec-dialog').returnValue === 'start') startRecording().catch((err) => { cleanupRecording(); alert('録音を開始できませんでした: ' + err.message); });
});

async function startRecording() {
  const source = document.querySelector('input[name="r-source"]:checked').value;
  const opts = {
    title: $('#r-title').value.trim(), language: $('#r-lang').value,
    num_speakers: Number($('#r-speakers').value), live: $('#r-live').checked,
  };
  const streams = [];
  const mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  streams.push(mic);
  if (source === 'mix') {
    let disp;
    try { disp = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true }); }
    catch { mic.getTracks().forEach((t) => t.stop()); throw new Error('画面共有がキャンセルされました'); }
    if (!disp.getAudioTracks().length) {
      disp.getTracks().forEach((t) => t.stop()); mic.getTracks().forEach((t) => t.stop());
      throw new Error('PCの音が取得できませんでした。共有するときに「音声を共有」をオンにしてください');
    }
    disp.getAudioTracks()[0].addEventListener('ended', () => rec.active && stopRecording());
    streams.push(disp);
  }
  Object.assign(rec, { active: true, paused: false, streams, opts, elapsed: 0, startedAt: performance.now(), wsQueue: [] });

  const ctx = new AudioContext();
  rec.ctx = ctx;
  const mixNode = ctx.createGain();
  streams.forEach((s) => ctx.createMediaStreamSource(new MediaStream(s.getAudioTracks())).connect(mixNode));
  const analyser = ctx.createAnalyser(); analyser.fftSize = 512;
  mixNode.connect(analyser);
  rec.analyser = analyser;

  if (opts.live) {
    await ctx.audioWorklet.addModule('/static/pcm-worklet.js');
    const node = new AudioWorkletNode(ctx, 'pcm-worklet');
    mixNode.connect(node);
    const sink = ctx.createGain(); sink.gain.value = 0; node.connect(sink); sink.connect(ctx.destination);
    rec.worklet = node;
    const r = await api('/api/live/start', { method: 'POST', body: { title: opts.title, language: opts.language, num_speakers: opts.num_speakers } });
    rec.id = r.id;
    const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/live/${r.id}/ws`);
    ws.binaryType = 'arraybuffer';
    rec.ws = ws;
    ws.onopen = () => { rec.wsQueue.forEach((b) => ws.send(b)); rec.wsQueue = []; };
    ws.onmessage = (e) => {
      const d = JSON.parse(e.data);
      if (d.type === 'segment') addLiveLine(d);
      else if (d.type === 'error') toast('リアルタイム文字起こし: ' + d.message, 5000);
      else if (d.type === 'finished') finishLive();
    };
    ws.onclose = () => { if (rec.stopping) finishLive(); else if (rec.active) toast('サーバーとの接続が切れました。ここまでの録音は保存されています', 6000); };
    node.port.onmessage = (e) => {
      if (ws.readyState === 1) ws.send(e.data); else if (ws.readyState === 0) rec.wsQueue.push(e.data);
    };
  } else {
    const dest = ctx.createMediaStreamDestination();
    mixNode.connect(dest);
    const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg'].find((m) => MediaRecorder.isTypeSupported(m)) || '';
    const mr = new MediaRecorder(dest.stream, mime ? { mimeType: mime, audioBitsPerSecond: 64000 } : {});
    rec.chunks = [];
    mr.ondataavailable = (e) => e.data.size && rec.chunks.push(e.data);
    mr.start(1000);
    rec.recorder = mr;
    rec.mime = mr.mimeType || mime;
  }

  try { rec.wakeLock = await navigator.wakeLock?.request('screen'); } catch {}
  $('#rec-live').innerHTML = opts.live ? '<p class="muted">話し始めると、ここに文字が表示されます…</p>' : '<p class="muted">録音が終わると文字起こしを始めます。</p>';
  $('#rec-state').textContent = '録音中';
  $('#rec-pause').textContent = '一時停止';
  $('#rec-stop').disabled = false;
  $('#recording').classList.remove('hidden', 'paused');
  rec.timer = setInterval(tickRecording, 250);
  drawLevel();
}

function tickRecording() {
  const t = rec.elapsed + (rec.paused ? 0 : (performance.now() - rec.startedAt) / 1000);
  $('#rec-time').textContent = fmtTime(t);
}
function drawLevel() {
  if (!rec.active) return;
  const c = $('#rec-level'), g = c.getContext('2d');
  const buf = new Uint8Array(rec.analyser.fftSize);
  rec.analyser.getByteTimeDomainData(buf);
  let sum = 0; for (const v of buf) sum += ((v - 128) / 128) ** 2;
  const level = rec.paused ? 0 : Math.min(1, Math.sqrt(sum / buf.length) * 4);
  g.clearRect(0, 0, c.width, c.height);
  const bars = 20;
  for (let i = 0; i < bars; i++) {
    g.fillStyle = i / bars < level ? (i > 16 ? '#E5624C' : '#3E9BD8') : '#E6EAEF';
    g.fillRect(i * 8, 4, 5, 20);
  }
  requestAnimationFrame(drawLevel);
}
function addLiveLine(seg) {
  const box = $('#rec-live');
  if (box.querySelector('.muted')) box.innerHTML = '';
  const p = document.createElement('p');
  p.className = 'ln';
  p.innerHTML = `<small>${fmtTime(seg.start)}</small>${esc(seg.text)}`;
  box.appendChild(p);
  box.scrollTop = box.scrollHeight;
}

$('#rec-pause').onclick = () => {
  if (!rec.active) return;
  if (!rec.paused) {
    rec.elapsed += (performance.now() - rec.startedAt) / 1000;
    rec.paused = true;
    rec.recorder?.pause();
    rec.worklet?.port.postMessage({ enabled: false });
    $('#rec-pause').textContent = '再開'; $('#rec-state').textContent = '一時停止中';
    $('#recording').classList.add('paused');
  } else {
    rec.startedAt = performance.now();
    rec.paused = false;
    rec.recorder?.resume();
    rec.worklet?.port.postMessage({ enabled: true });
    $('#rec-pause').textContent = '一時停止'; $('#rec-state').textContent = '録音中';
    $('#recording').classList.remove('paused');
  }
};
$('#rec-stop').onclick = () => stopRecording();

async function stopRecording() {
  if (!rec.active || rec.stopping) return;
  rec.stopping = true;
  $('#rec-stop').disabled = true;
  $('#rec-state').textContent = '保存中…';
  clearInterval(rec.timer);
  if (rec.ws) {
    rec.worklet.port.postMessage({ enabled: false });
    setTimeout(() => {
      if (rec.ws.readyState === 1) rec.ws.send(JSON.stringify({ type: 'stop', finalize: true }));
      else finishLive();
    }, 200);
    rec.finishTimer = setTimeout(finishLive, 90000);
    return;
  }
  await new Promise((res) => { rec.recorder.onstop = res; rec.recorder.stop(); });
  const blob = new Blob(rec.chunks, { type: rec.mime });
  const ext = rec.mime.includes('mp4') ? 'm4a' : rec.mime.includes('ogg') ? 'ogg' : 'webm';
  const opts = rec.opts;
  cleanupRecording();
  try {
    const r = await uploadFile(blob, { title: opts.title || '', language: opts.language, num_speakers: opts.num_speakers, source: 'record' },
      (p) => toast(`録音を保存中 ${Math.round(p * 100)}%`, 60000), `recording.${ext}`);
    toast('保存しました。文字起こしを始めます');
    await loadList();
    location.hash = '#/r/' + r.id;
  } catch (err) {
    alert('録音のアップロードに失敗しました: ' + err.message + '\n録音データをダウンロードします。');
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `recording.${ext}`; a.click();
  }
}
async function finishLive() {
  if (!rec.active) return;
  clearTimeout(rec.finishTimer);
  const id = rec.id;
  cleanupRecording();
  await loadList();
  if (id) location.hash = '#/r/' + id;
  toast('録音を保存しました。高精度で仕上げています');
}
function cleanupRecording() {
  clearInterval(rec.timer);
  (rec.streams || []).forEach((s) => s.getTracks().forEach((t) => t.stop()));
  try { rec.ctx?.close(); } catch {}
  try { if (rec.ws && rec.ws.readyState <= 1) rec.ws.close(); } catch {}
  try { rec.wakeLock?.release(); } catch {}
  for (const k of Object.keys(rec)) delete rec[k];
  rec.active = false;
  $('#recording').classList.add('hidden');
}
window.addEventListener('beforeunload', (e) => { if (rec.active) { e.preventDefault(); e.returnValue = ''; } });

// ---------------- 設定 ----------------
$('#btn-settings').onclick = async () => {
  const s = await api('/api/settings');
  $('#glossary').value = s.glossary;
  const c = state.config;
  $('#sys-info').innerHTML = [
    `文字起こし: ${c.engine === 'local' ? '社内サーバー(faster-whisper)' : c.engine === 'openai' ? '外部API' : 'テストモード(ダミー)'} / ${esc(c.model)}`,
    `話者の識別: ${c.diarization ? '有効' : '無効(全員が「話者1」になります。手動で振り分けできます)'}`,
    `AI要約・質問: ${c.ai_enabled ? `有効(${esc(c.ai_model)})` : '未設定'}`,
  ].join('<br>');
  $('#set-dialog').showModal();
};
$('#set-dialog').addEventListener('close', async () => {
  if ($('#set-dialog').returnValue !== 'save') return;
  try { await api('/api/settings', { method: 'PUT', body: { glossary: $('#glossary').value } }); toast('保存しました'); }
  catch (err) { toast(err.message); }
});

boot().catch((e) => { document.body.innerHTML = `<p style="padding:30px">起動に失敗しました: ${esc(e.message)}</p>`; });
