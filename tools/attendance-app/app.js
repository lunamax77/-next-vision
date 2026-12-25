(() => {
const APP_VERSION = "2.2.1";

// 旧HTMLが版なしの app.js を読み込んだ場合、新画面の要素に触れる前に更新する。
// 旧Service Workerも初めてのクエリはネットワークから取得する。
if (!document.querySelector(`script[src="app.js?v=${APP_VERSION}"]`) || !document.getElementById("goRecords")) {
  const url = new URL(location.href);
  const message = document.getElementById("loginError");
  const button = document.getElementById("loginBtn");
  const retry = () => {
    url.searchParams.set("attendance-ui", APP_VERSION);
    location.replace(url.href);
  };
  if (!url.searchParams.has("attendance-ui") && navigator.onLine) {
    retry();
  } else {
    // オフライン、または再取得後も版が揃わない場合は、自動遷移を繰り返さない。
    if (message) message.textContent = "画面を更新できませんでした。通信を確認して「再読み込み」を押してください。";
    if (button) {
      button.disabled = false;
      button.textContent = "再読み込み";
      button.addEventListener("click", () => {
        url.searchParams.set("retry", String(Date.now()));
        retry();
      });
    }
  }
  return;
}

const STORAGE_KEY = "attendance-app-entries";
const SESSION_KEY = "attendance-app-session";
const LAST_LOGIN_ID_KEY = "attendance-app-last-login-id";
const LEGACY_PW_KEY = "attendance-app-last-login-pw";
const SESSION_MAX_AGE_MS = 24 * 60 * 60 * 1000; // ログイン後24時間で自動ログアウト

const CONFIG = window.ATTENDANCE_CONFIG || { API_URL: "", APP_TOKEN: "" };

function apiUrl(name) {
  return CONFIG.API_URL.replace(/\/save\.php$/, "/" + name);
}

const $ = (id) => document.getElementById(id);

// 案内の状態はこのブラウザ内だけで管理。勤怠・認証の保存領域とは分ける。
function setupInstallGuide() {
  const key = "attendance-app-install-reminder-v1";
  const help = $("installHelp");
  const install = $("installNow");
  const ua = navigator.userAgent;
  const ios = /iPhone|iPad|iPod/.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const android = /Android/i.test(ua);
  const line = /\bLine\//i.test(ua);
  const webview = line || /FBAN|FBAV|Instagram|;\s*wv\)/i.test(ua);
  const standalone = matchMedia("(display-mode: standalone)");
  const inApp = () => navigator.standalone || standalone.matches;
  const url = new URL(location.href);
  const requested = url.searchParams.get("install") === "1";
  // コピー先は勤怠トップ固定。招待リンクや現在のクエリ文字列を含めない。
  const link = new URL("./?install=1", location.href).href;
  if (requested) {
    url.searchParams.delete("install");
    history.replaceState(null, "", url);
  }
  let deferred = null;
  let setting = "";
  try { setting = localStorage.getItem(key) || ""; } catch {}
  function syncBanner() {
    const installed = inApp() || setting === "done";
    const hide = installed || Number(setting) > Date.now();
    $("installBanner").hidden = hide;
    $("installLogin").hidden = hide;
    $("installSettings").hidden = inApp();
    if (inApp()) closeGuide();
  }
  function closeGuide() {
    if (help.open && help.close) help.close();
    help.hidden = true;
  }
  function dismiss(value) {
    setting = value;
    try { localStorage.setItem(key, setting); } catch {}
    closeGuide();
    syncBanner();
  }
  function selectDevice(isIos) {
    const browser = isIos ? "Safari" : "Chrome";
    $("installIos").setAttribute("aria-pressed", String(isIos));
    $("installAndroid").setAttribute("aria-pressed", String(!isIos));
    $("installSteps").dataset.os = isIos ? "ios" : "android";
    $("installFirst").textContent = isIos ? "Safariで「共有」を開く" : "Chromeの「︙」を開く";
    $("installFirstNote").textContent = isIos
      ? "四角に上矢印のボタンです。見当たらないときは「…」から「共有」を選びます。"
      : "画面上部のアドレスバーの右にある、縦に並んだ3つの点を押します。";
    $("installSecondNote").textContent = isIos
      ? "下にスクロールします。見つからない場合は「アクションを編集」を確認します。"
      : "「インストールしてショートカットを作成」や「アプリをインストール」と表示される場合もあります。";
    $("installThird").textContent = isIos ? "「追加」を押す" : "「インストール」を押す";
    $("installThirdNote").textContent = isIos
      ? "「Webアプリとして開く」が表示されたらオンにして、右上の「追加」を押します。"
      : "「勤怠確認」と表示されていることを確かめ、画面の指示に従ってください。";
    const desktop = !ios && !android;
    $("installBrowser").hidden = !webview && !desktop;
    $("browserTitle").textContent = webview ? browser + "で開き直してください" : "スマホの" + browser + "で開いてください";
    $("browserHint").textContent = webview
      ? (line ? "LINE" : "アプリ") + "のメニューから外部ブラウザで開きます。開けない場合は下のURLをコピーし、" + browser + "のアドレスバーに貼り付けてください。"
      : "このページのURLをスマホに送り、スマホで次の手順に進みます。";
    install.hidden = !deferred || isIos || webview || !android;
  }
  function showGuide() {
    if (inApp()) return;
    $("copyResult").textContent = "";
    $("installUrl").hidden = true;
    selectDevice(!android);
    help.hidden = false;
    if (help.showModal && !help.open) help.showModal();
    else if (!help.showModal) help.setAttribute("open", "");
    help.scrollTop = 0;
  }
  for (const id of ["installOpen","installSettings","installLogin"]) $(id).onclick = showGuide;
  $("installIos").onclick = () => selectDevice(true);
  $("installAndroid").onclick = () => selectDevice(false);
  $("installClose").onclick = closeGuide;
  help.addEventListener("cancel", closeGuide);
  $("installLater").onclick = $("bannerLater").onclick = () => dismiss(String(Date.now() + 7 * 86400000));
  $("installDone").onclick = $("bannerDone").onclick = () => dismiss("done");
  $("copyInstallUrl").onclick = async () => {
    const field = $("installUrl");
    try {
      await navigator.clipboard.writeText(link);
      $("copyResult").textContent = "勤怠画面のURLをコピーしました。";
    } catch {
      field.hidden = false;
      field.value = link;
      field.focus();
      field.select();
      $("copyResult").textContent = "URLを長押ししてコピーしてください。";
    }
  };
  window.addEventListener("appinstalled", () => dismiss("done"));
  window.addEventListener("beforeinstallprompt", event => {
    if (!android || webview || inApp()) return;
    event.preventDefault();
    deferred = event;
    install.hidden = $("installSteps").dataset.os !== "android";
  });
  install.onclick = async () => {
    const prompt = deferred;
    if (!prompt) return;
    deferred = null;
    install.hidden = true;
    try {
      await prompt.prompt();
      if ((await prompt.userChoice).outcome === "accepted") dismiss("done");
    } catch { /* 手動の3ステップを引き続き表示 */ }
  };
  window.addEventListener("storage", e => {
    if (e.key === key) { setting = e.newValue || ""; syncBanner(); }
  });
  window.addEventListener("pageshow", syncBanner);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) syncBanner(); });
  if (standalone.addEventListener) standalone.addEventListener("change", syncBanner);
  syncBanner();
  if (requested) showGuide();
}
try { setupInstallGuide(); } catch { /* 案内の初期化に失敗しても打刻を止めない */ }

// ---- 要素 ----
const statusEl = $("status");
const modal = $("cameraModal");
const video = $("video");
const canvas = $("canvas");
const camShot = $("camShot");
const camHint = $("camHint");
const CAM_HINT_DEFAULT = camHint ? camHint.textContent : "";
const camCancel = $("camCancel");
const camTitle = $("camTitle");

const loginBox = $("loginBox");
const appBody = $("appBody");
const tabbar = $("tabbar");
const meBox = $("meBox");
const avatarEl = $("avatar");
const loginIdInput = $("loginId");
const loginPasswordInput = $("loginPassword");
const loginBtn = $("loginBtn");
const loginError = $("loginError");
const sessionNameEl = $("sessionName");
const logoutBtn = $("logoutBtn");

const extraTitle = $("extraTitle");
const extraCancel = $("extraCancel");
const extraNext = $("extraNext");
const transportMethodInput = $("transportMethod");
const routeFromInput = $("routeFrom");
const routeToInput = $("routeTo");
const stationList = $("stationList");
const historyTitle = $("historyTitle");
const historyChips = $("historyChips");
const amountInput = $("amountInput");
const extraStatusEl = $("extraStatus");
const todayLogList = $("todayLogList");
const todayList = $("todayList");

const timeField = $("timeField");
const timeLabel = $("timeLabel");
const timeSelect = $("timeSelect");
const recordDateInput = $("recordDate");
const rulesField = $("rulesField");

const syncChip = $("syncChip");
const syncChipText = $("syncChipText");
const syncBadge = $("syncBadge");

const TYPES_WITH_EXTRA = ["checkin", "move", "checkout"];
const TYPES_WITH_TIME = ["checkin", "checkout"];
const TYPES_WITH_RULES = ["checkin"]; // 入店(出勤確認)前に必ず確認してもらうルール
const SHORT_LABEL = { wakeup: "起床", checkin: "出勤", move: "移動", checkout: "退勤" };

let stream = null;
let pendingType = null;
let pendingLabel = null;
let pendingLocation = null;
let pendingExtra = null;
let session = null;
let currentScreen = "screenHome";
let resultEntryKey = null; // 結果画面に表示中の記録

// ---- 画面切替 ----
function showScreen(id) {
  currentScreen = id;
  document.querySelectorAll(".screen").forEach((s) => { s.hidden = s.id !== id; });
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.screen === id));
  window.scrollTo(0, 0);
  // 過去月の閲覧後もホームのボタンは当月の打刻だけを参照する。
  if (id === "screenHome" && monthOffset !== 0) {
    monthOffset = 0;
    renderTodayList();
    loadMonthRecords();
  }
  if (id === "screenRecords") { renderTodayLog(); loadMonthRecords(); }
  if (id === "screenSync") renderSyncScreen();
}
document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => showScreen(t.dataset.screen)));
$("goRecords").addEventListener("click", () => { monthOffset = 0; showScreen("screenRecords"); });

// ---- 時計 ----
function tickClock() {
  const d = new Date();
  const w = ["日", "月", "火", "水", "木", "金", "土"][d.getDay()];
  $("clockDate").textContent = `${d.getMonth() + 1}月${d.getDate()}日(${w})`;
  $("clockHm").textContent = `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  $("clockS").textContent = String(d.getSeconds()).padStart(2, "0");
}
tickClock();
setInterval(tickClock, 1000);

// ---- ログイン状態 ----
function prefillLoginForm() {
  try {
    loginIdInput.value = localStorage.getItem(LAST_LOGIN_ID_KEY) || "";
    loginPasswordInput.value = "";
  } catch {}
}

function loadSession() {
  try {
    return JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
  } catch {
    return null;
  }
}

function isSessionExpired(s) {
  if (!s) return false;
  if (!s.logged_in_at) return true; // 旧形式(ログイン時刻なし)は一度ログインし直してもらう
  return Date.now() - s.logged_in_at > SESSION_MAX_AGE_MS;
}

function expireSession(message = "ログインから24時間経過したため、再度ログインしてください") {
  const current = loadSession();
  if (!current || !session || current.logged_in_at === session.logged_in_at) localStorage.removeItem(SESSION_KEY);
  applySession(null);
  prefillLoginForm();
  loginError.textContent = message;
  loginError.classList.add("is-error");
}

function checkSessionExpiry() {
  if (session && isSessionExpired(session)) expireSession();
}

function applySession(s) {
  if (!s || s.login_id !== session?.login_id) {
    currentMonthRecords = [];
    pastMonthRecords = [];
    monthOffset = 0;
    corrTarget = null;
    renderHistory([]);
    cameraRequest++;
    extraNext.disabled = false;
    pendingLocation = pendingExtra = null;
    if (stream) closeCamera();
  }
  session = s;
  if (session) {
    loginBox.hidden = true;
    appBody.hidden = false;
    tabbar.hidden = false;
    meBox.hidden = false;
    sessionNameEl.textContent = session.display_name;
    avatarEl.textContent = (session.display_name || "?").trim().charAt(0);
    $("setName").textContent = session.display_name || "";
    $("setId").textContent = session.login_id || "";
    $("setStation").textContent = session.nearest_station || "未設定";
    $("setVersion").textContent = APP_VERSION;
    pruneOldEntries();
    renderTodayList();
    updateSyncState();
    loadMonthRecords();
    showScreen("screenHome");
    setTimeout(resendPendingEntries, 1500);
  } else {
    loginBox.hidden = false;
    appBody.hidden = true;
    tabbar.hidden = true;
    meBox.hidden = true;
  }
}

// ---- ユーティリティ ----
function formatEntryTime(iso) {
  return new Date(iso).toLocaleTimeString("ja-JP", { hour: "2-digit", minute: "2-digit" });
}

// サーバーの recorded_at は UTC("YYYY-MM-DD HH:MM:SS")なので Date に変換する
function serverTimeToDate(s) {
  return new Date(String(s).replace(" ", "T") + "Z");
}

function formatDateHeading(d) {
  return d.toLocaleDateString("ja-JP", { month: "numeric", day: "numeric", weekday: "short" });
}

function formatDateTime(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")} ${formatEntryTime(d)}`;
}

function ymd(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function toHalfWidthDigits(str) {
  return str.replace(/[０-９]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0xfee0));
}

amountInput.addEventListener("input", () => {
  const converted = toHalfWidthDigits(amountInput.value).replace(/[^0-9]/g, "");
  if (converted !== amountInput.value) amountInput.value = converted;
});

// ---- 端末内の記録 ----
function loadEntries() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
  } catch {
    return [];
  }
}

// 端末内保存。iPhone は localStorage が約5MBまでなので、容量超過時は
// 送信済み記録の写真を落として再試行し、それでも入らなければ古い送信済み記録から削除する。
function saveEntries(entries) {
  const write = () => localStorage.setItem(STORAGE_KEY, JSON.stringify(entries));
  try {
    write();
    return;
  } catch (e1) {
    entries.forEach((e) => { if (e.synced && e.photo) e.photo = null; });
    try {
      write();
      return;
    } catch (e2) {
      for (let i = 0; i < 50; i++) {
        let idx = -1;
        for (let j = entries.length - 1; j >= 0; j--) {
          if (entries[j].synced) { idx = j; break; }
        }
        if (idx < 0) break;
        entries.splice(idx, 1);
        try {
          write();
          return;
        } catch {}
      }
      throw new Error("保存容量が不足しています。未送信の打刻を送信してからお試しください");
    }
  }
}

// 端末内の記録は今月分だけ残す(月が変わったら前月分は削除)
function pruneOldEntries() {
  const now = new Date();
  const entries = loadEntries().filter((e) => {
    if (!e.synced) return true;
    const d = new Date(e.time);
    return d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth();
  });
  entries.forEach((e) => { if (e.synced && e.photo) e.photo = null; });
  saveEntries(entries);
}

function entryKey(e) {
  return e.clientId || (e.type + "|" + e.time);
}

function pendingEntries() {
  if (!session) return [];
  return loadEntries().filter((e) => e.loginId === session.login_id && !e.synced);
}

function setStatus(text, isError = false) {
  statusEl.textContent = text || "";
  statusEl.classList.toggle("is-error", Boolean(isError));
}

// ---- 送信状況の表示 ----
function updateSyncState() {
  const pending = pendingEntries();
  const n = pending.length;
  syncChip.classList.toggle("pending", n > 0 && !syncing);
  syncChip.classList.toggle("sending", n > 0 && syncing);
  syncChipText.textContent = n === 0 ? "すべて送信済み" : syncing ? `送信中... (${n}件)` : `未送信 ${n}件(自動で再送します)`;
  syncChip.querySelector("svg").innerHTML = n === 0
    ? '<path d="M3 12l5 5L21 6"/>'
    : '<path d="M7 18a4 4 0 0 1-.5-8 6 6 0 0 1 11.5 1.5A3.5 3.5 0 0 1 17.5 18z"/><path d="M12 11v4M12 17.5v.5"/>';
  syncBadge.hidden = n === 0;
  syncBadge.textContent = String(n);
  if (currentScreen === "screenSync") renderSyncScreen();
  if (currentScreen === "screenResult") renderResultScreen();
}

function entryCardHtml(e, chipHtml) {
  const sub = [];
  if (e.route) sub.push(e.route);
  if (e.amount !== null && e.amount !== undefined) sub.push(`¥ ${Number(e.amount).toLocaleString("ja-JP")}`);
  return `
    <div class="result-card" style="margin:0 0 10px">
      <div class="r1"><span>${SHORT_LABEL[e.type] || e.label}&nbsp;&nbsp;${formatEntryTime(e.time)}</span>${chipHtml}</div>
      ${sub.length ? `<div class="r2">${sub.join("&nbsp;&nbsp;")}</div>` : ""}
      <div class="r3">保存日時&nbsp;&nbsp;${formatDateTime(new Date(e.savedAt || e.time))}</div>
    </div>`;
}

function renderSyncScreen() {
  const list = $("syncList");
  const pending = pendingEntries().sort((a, b) => new Date(a.time) - new Date(b.time));
  const note = $("syncNote");
  const btn = $("syncResend");
  if (pending.length === 0) {
    list.innerHTML = `<div class="empty">未送信の記録はありません<br><span style="font-size:12.5px">すべてサーバーに送信済みです</span></div>`;
    note.textContent = "";
    btn.hidden = true;
    return;
  }
  list.innerHTML = pending.map((e) => entryCardHtml(e, `<span class="chip">${syncing ? "送信中" : "送信待ち"}</span>`)).join("");
  note.textContent = "通信が戻ると自動で送信します。送信が終わるまで、アプリやブラウザのデータを削除しないでください。";
  btn.hidden = false;
  btn.disabled = syncing;
}
$("syncResend").addEventListener("click", () => resendPendingEntries(true));

// ---- 結果画面 ----
function showResultScreen(entry) {
  resultEntryKey = entryKey(entry);
  showScreen("screenResult");
  renderResultScreen();
}

function renderResultScreen() {
  if (!resultEntryKey) return;
  const entry = loadEntries().find((e) => entryKey(e) === resultEntryKey);
  if (!entry) return;
  const icon = $("resultIcon");
  const synced = Boolean(entry.synced);
  const sending = inFlight.has(resultEntryKey);
  const failed = !synced && !sending && entry.lastError;
  icon.innerHTML = synced
    ? '<svg viewBox="0 0 24 24"><path d="M4 12l5 5L20 6"/></svg>'
    : '<svg viewBox="0 0 24 24"><path d="M7 18a4 4 0 0 1-.5-8 6 6 0 0 1 11.5 1.5A3.5 3.5 0 0 1 17.5 18z"/><path d="M4 4l16 16"/></svg>';
  $("resultTitle").textContent = synced ? "送信しました" : sending ? "送信しています" : "端末に保存しました";
  $("resultText").innerHTML = synced
    ? "サーバーに記録されました。"
    : "通信が戻ると自動で送信します。<br>もう一度打刻する必要はありません。";
  $("resultHead").innerHTML = `${SHORT_LABEL[entry.type] || entry.label}&nbsp;&nbsp;${formatEntryTime(entry.time)}`;
  const chip = $("resultChip");
  chip.textContent = synced ? "送信済み" : sending ? "送信中" : "送信待ち";
  chip.className = "chip" + (synced ? " ok" : "");
  const sub = [];
  if (entry.route) sub.push(entry.route);
  if (entry.amount !== null && entry.amount !== undefined) sub.push(`¥ ${Number(entry.amount).toLocaleString("ja-JP")}`);
  $("resultSub").innerHTML = sub.join("&nbsp;&nbsp;");
  $("resultSaved").innerHTML = `保存日時&nbsp;&nbsp;${formatDateTime(new Date(entry.savedAt || entry.time))}`;
  const note = $("resultNote");
  if (synced) {
    note.textContent = entry.address ? `記録地点: ${entry.address}` : "";
    if (entry.locationMismatch) note.textContent += (note.textContent ? "\n" : "") + "⚠ 登録された最寄駅から離れた場所からの打刻です";
  } else if (failed) {
    note.textContent = `前回の送信エラー: ${entry.lastError}。送信が終わるまで、アプリやブラウザのデータを削除しないでください。`;
  } else {
    note.textContent = "送信が終わるまで、アプリやブラウザのデータを削除しないでください。";
  }
  const resend = $("resultResend");
  resend.hidden = synced;
  resend.disabled = sending;
}
$("resultResend").addEventListener("click", () => resendPendingEntries(true));
$("resultHome").addEventListener("click", () => { resultEntryKey = null; showScreen("screenHome"); });

// ---- 今日の記録(ホーム)と月別の記録 ----
let recordsRequest = 0;
let currentMonthRecords = [];
let pastMonthRecords = [];
let monthOffset = 0; // 表示中の月(0 = 今月、1 = 先月 …)。最大12か月前まで

function viewedMonth() {
  const d = new Date();
  d.setDate(1);
  d.setMonth(d.getMonth() - monthOffset);
  return d;
}

function mergedItems(forCurrentMonth) {
  const pending = (forCurrentMonth ? loadEntries() : [])
    .filter((e) => e.loginId === session.login_id && !e.synced)
    .map((e) => ({
      label: e.label,
      date: new Date(e.time),
      transport_method: e.transportMethod,
      route: e.route,
      amount: e.amount,
      pending: true,
      location_mismatch: false,
    }));
  const synced = (forCurrentMonth ? currentMonthRecords : pastMonthRecords).map((r) => ({
    id: r.id,
    type: r.type,
    label: r.label,
    date: serverTimeToDate(r.time),
    transport_method: r.transport_method,
    route: r.route,
    amount: r.amount,
    pending: false,
    location_mismatch: r.location_mismatch,
    corrected: Boolean(r.corrected),
    correction: r.correction || null,
  }));
  return [...pending, ...synced].sort((a, b) => b.date - a.date);
}

function correctionChip(e) {
  const c = e.correction;
  if (c && c.status === "pending") return `<span class="chip pending">${c.type === "delete" ? "削除" : "訂正"}申請中</span>`;
  if (c && c.status === "rejected") return `<span class="chip rejected">差し戻し</span>`;
  if (e.corrected) return `<span class="chip ok">訂正済み</span>`;
  return "";
}

function itemHtml(e, offset) {
  const subParts = [];
  if (e.transport_method) subParts.push(e.transport_method);
  if (e.route) subParts.push(e.route);
  if (e.amount !== null && e.amount !== undefined) subParts.push(`¥${Number(e.amount).toLocaleString("ja-JP")}`);
  const canRequest = !e.pending && e.id && offset <= 1 && !(e.correction && e.correction.status === "pending");
  const chip = correctionChip(e);
  const rejectNote = e.correction && e.correction.status === "rejected" && e.correction.reject_reason
    ? `<span class="reject">差し戻し理由: ${escapeHtml(e.correction.reject_reason)}</span>` : "";
  const corrRow = (chip || canRequest || rejectNote)
    ? `<span class="corr">${chip || "<span></span>"}${canRequest ? `<button type="button" class="link-btn corr-btn" data-id="${e.id}">訂正を申請 ›</button>` : ""}</span>${rejectNote}`
    : "";
  return `
    <div class="log-item ${e.pending ? "pending" : ""}">
      <span class="label">${e.label}</span>
      <span class="time">${formatEntryTime(e.date)}</span>
      ${subParts.length ? `<span class="sub">${subParts.join(" ・ ")}</span>` : ""}
      ${e.location_mismatch ? '<span class="warn">⚠ 最寄駅から離れています</span>' : ""}
      ${corrRow}
    </div>`;
}

function escapeHtml(v) {
  return String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

function renderTodayList() {
  if (!session) return;
  const today = new Date().toDateString();
  const items = mergedItems(true).filter((e) => e.date.toDateString() === today);
  todayList.innerHTML = items.length === 0
    ? `<div class="empty">まだ記録がありません</div>`
    : items.map(e => itemHtml(e, 0)).join("");
}

function renderTodayLog() {
  if (!session) return;
  const vm = viewedMonth();
  $("todayLogTitle").textContent = `${vm.getFullYear()}年${vm.getMonth() + 1}月の記録`;
  $("monthPrev").disabled = monthOffset >= 12;
  $("monthNext").disabled = monthOffset <= 0;

  const items = mergedItems(monthOffset === 0);
  if (items.length === 0) {
    todayLogList.innerHTML = `<div class="empty">${monthOffset === 0 ? "まだ今月の記録はありません" : "この月の記録はありません"}</div>`;
    return;
  }
  let lastDay = "";
  todayLogList.innerHTML = items.map((e) => {
    const dayKey = e.date.toDateString();
    const heading = dayKey !== lastDay ? `<div class="log-date">${formatDateHeading(e.date)}</div>` : "";
    lastDay = dayKey;
    return heading + itemHtml(e, monthOffset);
  }).join("");
}

// ---- 訂正申請 ----
let corrTarget = null;
let corrOrigin = "screenRecords";
function handleCorrectionClick(e) {
  if (!session) return;
  const btn = e.target.closest(".corr-btn");
  if (!btn) return;
  const home = e.currentTarget === todayList;
  const item = mergedItems(home || monthOffset === 0).find(x => x.id && String(x.id) === btn.dataset.id);
  if (!item || item.correction?.status === "pending") return;
  corrOrigin = home ? "screenHome" : "screenRecords";
  openCorrection(item);
}
todayList.addEventListener("click", handleCorrectionClick);
todayLogList.addEventListener("click", handleCorrectionClick);

function toLocalInput(d) {
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}

function openCorrection(item) {
  corrTarget = item;
  $("corrBeforeHead").textContent = `${item.label}  ${formatDateHeading(item.date)} ${formatEntryTime(item.date)}`;
  const sub = [item.transport_method, item.route, item.amount !== null && item.amount !== undefined ? `¥${Number(item.amount).toLocaleString("ja-JP")}` : null].filter(Boolean);
  $("corrBeforeSub").textContent = sub.join(" ・ ");
  document.querySelector('input[name="corrKind"][value="update"]').checked = true;
  $("corrFields").hidden = false;
  $("corrType").value = item.type;
  $("corrTime").value = toLocalInput(item.date);
  $("corrTransport").value = item.transport_method || "";
  const r = splitRoute(item.route);
  $("corrFrom").value = r.from;
  $("corrTo").value = r.to;
  $("corrAmount").value = item.amount !== null && item.amount !== undefined ? String(item.amount) : "";
  $("corrReason").value = "";
  $("corrStatus").textContent = "";
  showScreen("screenCorrection");
  loadHistory();
}
document.querySelectorAll('input[name="corrKind"]').forEach((r) => r.addEventListener("change", () => {
  $("corrFields").hidden = r.value === "delete" && r.checked;
}));
$("corrBack").addEventListener("click", () => showScreen(corrOrigin));
$("corrSwap").addEventListener("click", () => { const a = $("corrFrom").value; $("corrFrom").value = $("corrTo").value; $("corrTo").value = a; });
$("corrAmount").addEventListener("input", () => {
  const v = toHalfWidthDigits($("corrAmount").value).replace(/[^0-9]/g, "");
  if (v !== $("corrAmount").value) $("corrAmount").value = v;
});

$("corrSubmit").addEventListener("click", async () => {
  if (!corrTarget || !session) return;
  const submitted = corrTarget;
  const kind = document.querySelector('input[name="corrKind"]:checked').value;
  const reason = $("corrReason").value.trim();
  const st = $("corrStatus");
  if (!reason) { st.textContent = "申請理由を入力してください"; return; }
  const body = { login_id: session.login_id, record_id: corrTarget.id, request_type: kind, reason };
  if (kind === "update") {
    const from = $("corrFrom").value.trim();
    const to = $("corrTo").value.trim();
    const time = $("corrTime").value;
    const seconds = time === toLocalInput(corrTarget.date) ? ":" + String(corrTarget.date.getSeconds()).padStart(2, "0") : "";
    body.after = {
      type: $("corrType").value,
      time_jst: time.replace("T", " ") + seconds,
      transport_method: $("corrTransport").value,
      route: from && to ? `${from} → ${to}` : (from || to),
      amount: $("corrAmount").value === "" ? null : Number($("corrAmount").value),
    };
    if (!body.after.time_jst) { st.textContent = "日時を入力してください"; return; }
  }
  $("corrSubmit").disabled = true;
  st.textContent = "";
  try {
    const res = await staffFetch(apiUrl("corrections.php"), {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-App-Token": CONFIG.APP_TOKEN || "" },
      body: JSON.stringify(body),
    });
    const data = res.data;
    if (!res.ok || !data.ok) throw new Error(data.error || "HTTP " + res.status);
    // 再取得までの間も、送信済みの打刻に再申請ボタンを出さない。
    const target = currentMonthRecords.find(r => r.id === body.record_id)
      || pastMonthRecords.find(r => r.id === body.record_id);
    if (target) target.correction = { type: kind, status: "pending" };
    renderTodayList();
    // 送信中に別の画面や打刻へ移動した場合は、現在の操作を中断しない。
    if (currentScreen !== "screenCorrection" || corrTarget !== submitted) {
      if (currentScreen === "screenRecords") renderTodayLog();
      loadMonthRecords();
      return;
    }
    showScreen(corrOrigin);
    setStatus("");
    if (corrOrigin === "screenHome") loadMonthRecords();
    alert("訂正申請を送信しました。管理者の承認をお待ちください。");
  } catch (err) {
    st.textContent = "送信に失敗しました: " + (err.message || "通信エラー");
  } finally {
    $("corrSubmit").disabled = false;
  }
});

async function loadMonthRecords() {
  if (!session || !CONFIG.API_URL) return;
  const request = ++recordsRequest;
  try {
    const vm = viewedMonth();
    const monthParam = `${vm.getFullYear()}-${String(vm.getMonth() + 1).padStart(2, "0")}`;
    const url = apiUrl("records.php") + "?login_id=" + encodeURIComponent(session.login_id) + "&month=" + monthParam;
    const res = await staffFetch(url, { headers: { "X-App-Token": CONFIG.APP_TOKEN || "" } });
    const data = res.data;
    // 申請前の遅い応答で「申請中」が消えないようにする。
    if (request !== recordsRequest) return;
    if (res.ok && data.ok && data.month === monthParam && vm.toDateString() === viewedMonth().toDateString()) {
      if (monthOffset === 0) currentMonthRecords = data.records || [];
      else pastMonthRecords = data.records || [];
      renderTodayLog();
      if (monthOffset === 0) renderTodayList();
    }
  } catch {
    // オフライン時は端末内の記録のみ表示
  }
}

$("monthPrev").addEventListener("click", () => {
  if (monthOffset >= 12) return;
  monthOffset++;
  pastMonthRecords = [];
  renderTodayLog();
  loadMonthRecords();
});
$("monthNext").addEventListener("click", () => {
  if (monthOffset <= 0) return;
  monthOffset--;
  pastMonthRecords = [];
  renderTodayLog();
  loadMonthRecords();
});

// 起動時にサーバーから最新のアカウント情報(氏名・最寄駅)を取り直す。
async function refreshProfile() {
  if (!session || !CONFIG.API_URL) return;
  try {
    const url = apiUrl("profile.php") + "?login_id=" + encodeURIComponent(session.login_id);
    const res = await staffFetch(url, { headers: { "X-App-Token": CONFIG.APP_TOKEN || "" } });
    const data = res.data;
    if (res.ok && data.ok) {
      const updated = {
        login_id: data.login_id,
        display_name: data.display_name,
        nearest_station: data.nearest_station || "",
        logged_in_at: session.logged_in_at,
        server_session: session.server_session,
      };
      localStorage.setItem(SESSION_KEY, JSON.stringify(updated));
      session = updated;
      sessionNameEl.textContent = updated.display_name;
      avatarEl.textContent = (updated.display_name || "?").trim().charAt(0);
      $("setName").textContent = updated.display_name || "";
      $("setStation").textContent = updated.nearest_station || "未設定";
    }
  } catch {
    // オフライン等で取れなくても保存済みのセッションで続行
  }
}

// ---- ログイン / ログアウト ----
loginBtn.addEventListener("click", async () => {
  const loginId = loginIdInput.value.trim();
  const password = loginPasswordInput.value;
  loginError.textContent = "";
  loginError.classList.remove("is-error");

  if (!loginId || !password) {
    loginError.textContent = "IDとパスワードを入力してください";
    loginError.classList.add("is-error");
    return;
  }
  if (!CONFIG.API_URL) {
    loginError.textContent = "サーバーが設定されていないため、ログインできません";
    loginError.classList.add("is-error");
    return;
  }

  loginBtn.disabled = true;
  try {
    const newSession = await authenticate(loginId, password);
    loginPasswordInput.value = "";
    localStorage.removeItem(LOGOUT_PENDING);
    localStorage.setItem(SESSION_KEY, JSON.stringify(newSession));
    localStorage.setItem(LAST_LOGIN_ID_KEY, newSession.login_id);
    applySession(newSession);
  } catch (err) {
    loginError.textContent = err.message;
    loginError.classList.add("is-error");
  } finally {
    loginBtn.disabled = false;
  }
});

async function staffFetch(url, options) {
  const owner = session;
  if (!owner) throw new Error("再ログインしてください");
  const res = await fetch(url, { ...options, credentials: "same-origin", cache: "no-store" });
  if (session?.login_id !== owner.login_id || session.logged_in_at !== owner.logged_in_at) {
    throw new Error("ログイン状態が変わりました");
  }
  if (res.status === 401) {
    const msg = "再ログインしてください。未送信の打刻は同じIDでログインすると再送します。";
    expireSession(msg);
    throw new Error(msg);
  }
  const data = await res.json();
  if (session?.login_id !== owner.login_id || session.logged_in_at !== owner.logged_in_at) {
    throw new Error("ログイン状態が変わりました");
  }
  return { ok: res.ok, status: res.status, data };
}

async function authenticate(loginId, password, startedAt = Date.now()) {
  if (new URL(apiUrl("login.php"), location.href).origin !== location.origin) throw new Error("接続先を確認してください。");
  const res = await fetch(apiUrl("login.php"), {
    method: "POST", credentials: "same-origin", cache: "no-store",
    headers: {"Content-Type":"application/json","X-App-Token":CONFIG.APP_TOKEN || "", "X-Attendance-Client":"2"},
    body: JSON.stringify({login_id:loginId, password,
      remaining_seconds:Math.ceil((startedAt + SESSION_MAX_AGE_MS - Date.now())/1000)})
  });
  const data = await res.json();
  if (!res.ok || !data.ok || !data.authenticated) {
    const error = new Error(data.error || "アプリを更新して、再度ログインしてください。");
    error.status = res.status;
    throw error;
  }
  return {login_id:data.login_id, display_name:data.display_name, nearest_station:data.nearest_station || "",
    logged_in_at:startedAt, server_session:true};
}

const LOGOUT_PENDING = "attendance-app-logout-pending";
async function finishLogout() {
  if (!localStorage.getItem(LOGOUT_PENDING) || loadSession()) return;
  try {
    const r = await fetch(apiUrl("logout.php"), {method:"POST", credentials:"same-origin", cache:"no-store",
      headers:{"X-App-Token":CONFIG.APP_TOKEN || ""}});
    if (r.ok) localStorage.removeItem(LOGOUT_PENDING);
  } catch {}
}
logoutBtn.addEventListener("click", async () => {
  localStorage.setItem(LOGOUT_PENDING, "1");
  localStorage.removeItem(SESSION_KEY);
  applySession(null);
  prefillLoginForm();
  loginBtn.disabled = true;
  try { await finishLogout(); } finally { loginBtn.disabled = false; }
});
window.addEventListener("online", finishLogout);
window.addEventListener("storage", event => {
  if (event.key === LEGACY_PW_KEY && event.newValue) localStorage.removeItem(LEGACY_PW_KEY);
  if (event.key === STORAGE_KEY && session) {
    renderTodayList();
    updateSyncState();
  }
  if (event.key !== SESSION_KEY) return;
  const saved = loadSession();
  if (!saved || saved.login_id !== session?.login_id || saved.logged_in_at !== session?.logged_in_at) {
    applySession(saved && saved.server_session && !isSessionExpired(saved) ? saved : null);
    if (!session) prefillLoginForm();
  }
});

// ---- 位置情報 ----
function getLocation() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      resolve(null);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => resolve({ lat: pos.coords.latitude, lng: pos.coords.longitude, accuracy: pos.coords.accuracy }),
      () => resolve(null),
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 0 }
    );
  });
}

// ---- 経路の履歴 ----
function splitRoute(route) {
  const parts = String(route || "").split("→").map((s) => s.trim());
  return parts.length >= 2 ? { from: parts[0], to: parts.slice(1).join(" → ") } : { from: route || "", to: "" };
}

function applyHistoryItem(item) {
  const r = splitRoute(item.route);
  routeFromInput.value = r.from;
  routeToInput.value = r.to;
  if (item.transport_method) transportMethodInput.value = item.transport_method;
  if (item.amount !== null && item.amount !== undefined) amountInput.value = String(item.amount);
}

function renderHistory(items) {
  historyChips.innerHTML = "";
  stationList.innerHTML = "";
  historyTitle.hidden = items.length === 0;
  if (items.length === 0) return;
  const stations = new Set();
  items.forEach((item) => {
    const r = splitRoute(item.route);
    if (r.from) stations.add(r.from);
    if (r.to) stations.add(r.to);
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "history-chip";
    const parts = [item.route];
    if (item.transport_method) parts.push(item.transport_method);
    if (item.amount !== null && item.amount !== undefined) parts.push(`¥${Number(item.amount).toLocaleString("ja-JP")}`);
    chip.textContent = parts.join(" ・ ");
    chip.addEventListener("click", () => applyHistoryItem(item));
    historyChips.appendChild(chip);
  });
  stations.forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s;
    stationList.appendChild(opt);
  });
}

async function loadHistory() {
  if (!CONFIG.API_URL || !session) return;
  try {
    const url = apiUrl("history.php") + "?login_id=" + encodeURIComponent(session.login_id);
    const res = await staffFetch(url, { headers: { "X-App-Token": CONFIG.APP_TOKEN || "" } });
    const data = res.data;
    if (res.ok && data.ok) renderHistory(data.history || []);
  } catch {
    // 履歴が取れなくても入力自体は可能なので無視
  }
}

// ---- 入力画面(1/2) ----
for (let h = 0; h < 24; h++) {
  for (const m of [0, 15, 30, 45]) {
    const opt = document.createElement("option");
    opt.value = `${h}:${m}`;
    opt.textContent = `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
    timeSelect.appendChild(opt);
  }
}

function ruleChecks() {
  return Array.from(document.querySelectorAll("#rulesList .rule-check"));
}

function setTimePickerToNow() {
  const now = new Date();
  const rounded = Math.round(now.getMinutes() / 15) * 15;
  let hour = now.getHours();
  let minute = rounded;
  if (rounded === 60) {
    minute = 0;
    hour = (hour + 1) % 24;
  }
  timeSelect.value = `${hour}:${minute}`;
  // 対象日は今日(前日まで遡れる。打刻忘れ用)
  const today = new Date();
  const yesterday = new Date(today);
  yesterday.setDate(today.getDate() - 1);
  recordDateInput.value = ymd(today);
  recordDateInput.max = ymd(today);
  recordDateInput.min = ymd(yesterday);
}

// 選択された日時を返す(選択欄が非表示なら現在時刻)
function selectedRecordTime() {
  if (timeField.hidden) return new Date();
  const [h, m] = timeSelect.value.split(":").map(Number);
  const d = recordDateInput.value ? new Date(recordDateInput.value + "T00:00:00") : new Date();
  d.setHours(h, m, 0, 0);
  return d;
}

function openExtraForm(type, label) {
  pendingType = type;
  pendingLabel = label;
  extraTitle.textContent = `${SHORT_LABEL[type]}の入力`;
  timeField.hidden = !TYPES_WITH_TIME.includes(type);
  timeLabel.textContent = `${SHORT_LABEL[type]}時刻(15分)`;
  if (!timeField.hidden) setTimePickerToNow();
  rulesField.hidden = !TYPES_WITH_RULES.includes(type);
  ruleChecks().forEach((c) => { c.checked = false; });
  transportMethodInput.value = "";
  routeFromInput.value = (session && session.nearest_station) || "";
  routeToInput.value = "";
  amountInput.value = "";
  extraStatusEl.textContent = "";
  showScreen("screenInput");
  loadHistory();
}

extraCancel.addEventListener("click", () => {
  pendingType = null;
  pendingLabel = null;
  showScreen("screenHome");
});

$("routeSwap").addEventListener("click", () => {
  const a = routeFromInput.value;
  routeFromInput.value = routeToInput.value;
  routeToInput.value = a;
});

extraNext.addEventListener("click", () => {
  const transportMethod = transportMethodInput.value;
  const routeFrom = routeFromInput.value.trim();
  const routeTo = routeToInput.value.trim();
  const route = routeFrom && routeTo ? `${routeFrom} → ${routeTo}` : "";
  const amount = amountInput.value;

  if (!transportMethod || !route || amount === "") {
    extraStatusEl.textContent = "移動手段・出発・到着・交通費はすべて入力してください";
    return;
  }
  if (!timeField.hidden && !recordDateInput.value) {
    extraStatusEl.textContent = "対象日を選択してください";
    return;
  }

  let rulesConfirmed = null;
  if (!rulesField.hidden) {
    const checks = ruleChecks();
    if (checks.some((c) => !c.checked)) {
      extraStatusEl.textContent = "入店前のルール確認にすべてチェックしてください";
      return;
    }
    rulesConfirmed = checks.map((c) => c.value);
  }

  const extra = {
    transportMethod,
    route,
    amount: Number(amount),
    recordTime: selectedRecordTime().toISOString(),
    rulesConfirmed,
  };
  openCamera(pendingType, pendingLabel, extra);
});

// ---- カメラ(2/2) ----
let cameraRequest = 0;
async function openCamera(type, label, extra) {
  if (!session) {
    setStatus("ログインしてください", true);
    return;
  }
  pendingType = type;
  pendingLabel = label;
  pendingExtra = extra || null;

  const busyTarget = currentScreen === "screenInput" ? extraStatusEl : statusEl;
  const setBusy = (t, err) => {
    if (busyTarget === extraStatusEl) { extraStatusEl.textContent = t; }
    else setStatus(t, err);
  };
  extraNext.disabled = true;
  setBusy(`${label}: 位置情報を取得中...`, false);
  const request = ++cameraRequest;
  const location = await getLocation();
  if (request !== cameraRequest) return;
  extraNext.disabled = false;
  if (!location) {
    setBusy("位置情報を取得できませんでした。端末の設定で位置情報を許可してから再度お試しください。", true);
    return;
  }
  pendingLocation = location;
  setBusy("", false);

  try {
    const capture = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" }, audio: false });
    if (request !== cameraRequest) {
      capture.getTracks().forEach(t => t.stop());
      return;
    }
    if (stream) closeCamera();
    stream = capture;
    video.srcObject = stream;
    camTitle.textContent = `${SHORT_LABEL[type]}の撮影`;
    modal.classList.add("open");
    camShot.disabled = false;
    try { await video.play(); } catch {}
  } catch (err) {
    setBusy("カメラを使用できませんでした。カメラへのアクセスを許可してから再度お試しください。", true);
  }
}

function closeCamera() {
  modal.classList.remove("open");
  camShot.disabled = false;
  if (camHint) camHint.textContent = CAM_HINT_DEFAULT;
  if (stream) {
    stream.getTracks().forEach((t) => t.stop());
    stream = null;
  }
}

let shotLock = 0;
function takeShot() {
  // iOS では pointerup と click の両方が来ることがあるので短時間の二重発火を防ぐ
  const nowTs = Date.now();
  if (nowTs - shotLock < 800) return;
  shotLock = nowTs;
  if (!stream) return;
  if (video.readyState < 2) {
    if (camHint) camHint.textContent = "カメラ準備中です。1〜2秒待ってからもう一度押してください";
    shotLock = 0;
    return;
  }
  camShot.disabled = true;
  let photo = null;
  try {
    const w = video.videoWidth || 480;
    const h = video.videoHeight || 640;
    canvas.width = w;
    canvas.height = h;
    canvas.getContext("2d").drawImage(video, 0, 0, w, h);
    photo = canvas.toDataURL("image/jpeg", 0.7);
  } catch (err) {
    photo = null; // 撮影に失敗しても打刻自体は進める
  }

  // 先にカメラを閉じる(記録処理で例外が出てもボタンが固まらないようにする)
  closeCamera();
  try {
    addEntry(pendingType, pendingLabel, pendingLocation, photo, pendingExtra);
  } catch (err) {
    const reason = err && err.message ? err.message : String(err);
    showScreen("screenHome");
    setStatus(`${pendingLabel}: 記録に失敗しました(${reason})。もう一度お試しください`, true);
  }
}

function addEntry(type, label, location, photo, extra) {
  const entry = {
    loginId: session.login_id,
    staffName: session.display_name,
    type,
    label,
    time: (extra && extra.recordTime) || new Date().toISOString(),
    savedAt: new Date().toISOString(),
    location,
    photo,
    transportMethod: extra ? extra.transportMethod : null,
    route: extra ? extra.route : null,
    amount: extra ? extra.amount : null,
    rulesConfirmed: extra && extra.rulesConfirmed ? extra.rulesConfirmed : null,
    clientId: (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : (Date.now().toString(36) + Math.random().toString(36).slice(2)),
    synced: false,
  };
  const entries = loadEntries();
  entries.unshift(entry);
  saveEntries(entries);
  setStatus("");
  renderTodayList();
  updateSyncState();
  showResultScreen(entry);
  syncEntry(entry);
}

// ---- サーバー送信 ----
let syncing = false;
const inFlight = new Set(); // 送信中の記録(同じ記録を同時に二重送信しないため)

// 同一端末の複数タブが同時に復帰しても、先行タブの送信結果を見てから判断する。
async function syncEntry(entry) {
  const key = entryKey(entry);
  const run = async () => {
    if (session?.login_id !== entry.loginId) return false;
    const latest = loadEntries().find(e => e.loginId === entry.loginId && entryKey(e) === key);
    if (!latest || latest.synced) { updateSyncState(); return true; }
    return sendEntry(latest);
  };
  return navigator.locks?.request ? navigator.locks.request("attendance-send:" + entry.loginId + ":" + key, run) : run();
}

async function sendEntry(entry) {
  if (!CONFIG.API_URL) return false;
  const key = entryKey(entry);
  if (inFlight.has(key)) return false;
  inFlight.add(key);
  updateSyncState();

  try {
    const res = await staffFetch(CONFIG.API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-App-Token": CONFIG.APP_TOKEN || "" },
      body: JSON.stringify({
        login_id: entry.loginId,
        type: entry.type,
        label: entry.label,
        time: entry.time,
        lat: entry.location ? entry.location.lat : null,
        lng: entry.location ? entry.location.lng : null,
        accuracy: entry.location ? entry.location.accuracy : null,
        photo: entry.photo,
        transport_method: entry.transportMethod,
        route: entry.route,
        amount: entry.amount,
        rules_confirmed: entry.rulesConfirmed || null,
        client_id: entry.clientId || null,
      }),
    });
    const data = res.data;
    if (!res.ok || !data.ok) throw new Error(data.error || "HTTP " + res.status);

    const entries = loadEntries();
    const target = entries.find((e) => e.loginId === entry.loginId && entryKey(e) === key);
    if (target) {
      target.synced = true;
      target.address = data.address || null;
      target.locationMismatch = Boolean(data.location_mismatch);
      target.lastError = null;
      target.photo = null; // 送信済みの写真は端末に残さない(容量対策)
      saveEntries(entries);
    }
    renderTodayList();
    loadMonthRecords();
    return true;
  } catch (err) {
    const reason = err && err.message ? err.message : "通信エラー";
    const entries = loadEntries();
    const target = entries.find((e) => e.loginId === entry.loginId && entryKey(e) === key);
    if (target && !target.synced) {
      target.lastError = reason;
      saveEntries(entries);
    }
    return false;
  } finally {
    inFlight.delete(key);
    updateSyncState();
  }
}

// 未送信の記録を自動で再送する。アプリを開いたとき・画面に戻ったとき・1分ごと・手動。
async function resendPendingEntries(manual = false) {
  if (syncing || !session || !CONFIG.API_URL) return;
  if (!navigator.onLine && !manual) return;
  const pending = pendingEntries();
  if (pending.length === 0) return;
  syncing = true;
  updateSyncState();
  try {
    pending.sort((a, b) => new Date(a.time) - new Date(b.time));
    for (const entry of pending) {
      const ok = await syncEntry(entry);
      if (!ok) break;
    }
  } finally {
    syncing = false;
    updateSyncState();
  }
}

setInterval(resendPendingEntries, 60 * 1000);
window.addEventListener("online", () => resendPendingEntries());
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) { checkSessionExpiry(); resendPendingEntries(); }
});
setInterval(checkSessionExpiry, 60 * 1000);

// ---- 打刻ボタン ----
document.querySelectorAll(".action-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const type = btn.dataset.type;
    const label = btn.dataset.label;
    if (TYPES_WITH_EXTRA.includes(type)) openExtraForm(type, label);
    else openCamera(type, label, null);
  });
});

// タップの取りこぼし対策: pointerup を優先し、click は保険(二重発火は takeShot 側で抑止)
if (window.PointerEvent) {
  camShot.addEventListener("pointerdown", () => camShot.classList.add("pressed"));
  camShot.addEventListener("pointerup", (e) => { camShot.classList.remove("pressed"); e.preventDefault(); takeShot(); });
  camShot.addEventListener("pointercancel", () => camShot.classList.remove("pressed"));
} else {
  camShot.addEventListener("touchend", (e) => { e.preventDefault(); takeShot(); }, { passive: false });
}
camShot.addEventListener("click", takeShot);
camCancel.addEventListener("click", closeCamera);

// ---- 起動 ----
async function boot() {
  const saved = loadSession();
  let legacyPassword = null;
  try {
    // 旧画面が保管していた値は次回起動時に削除。有効期限内・同一IDの場合のみ一度だけ移行に利用。
    if (saved && !saved.server_session && !isSessionExpired(saved) &&
        saved.login_id === localStorage.getItem(LAST_LOGIN_ID_KEY)) {
      legacyPassword = localStorage.getItem(LEGACY_PW_KEY);
    }
    localStorage.removeItem(LEGACY_PW_KEY);
  } catch {}
  if (saved && isSessionExpired(saved)) {
    expireSession();
  } else if (saved) {
    let current = saved;
    if (legacyPassword && navigator.onLine && CONFIG.API_URL) {
      try {
        current = await authenticate(saved.login_id, legacyPassword, saved.logged_in_at);
        if (!loadSession()) { await finishLogout(); return; }
        localStorage.setItem(SESSION_KEY, JSON.stringify(current));
      } catch (err) {
        if (err.status === 401) { expireSession("本人確認のため再ログインしてください。"); return; }
      } finally { legacyPassword = null; }
    }
    applySession(current);
    refreshProfile();
  } else {
    applySession(null);
    prefillLoginForm();
    await finishLogout();
  }
}
boot().catch(() => {
  loginError.textContent = "端末の保存設定を確認して、再度ログインしてください。";
}).finally(() => {
  loginIdInput.disabled = loginPasswordInput.disabled = loginBtn.disabled = false;
});
})();
