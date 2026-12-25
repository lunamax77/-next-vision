(() => {
  const el = id => document.getElementById(id);
  const token = location.hash.slice(1);
  const fields = {display_name:"name", phone_number:"phone", nearest_station:"station", area:"area", group_name:"group"};
  let browser, revision, busy = false, timer, choices = [];
  function device() {
    if (!/^[a-f0-9]{64}$/.test(token)) throw Error("管理者から届いた招待リンクで開いてください。");
    const key = "attendance-invite-" + token.slice(0, 20);
    try {
      if (!localStorage.getItem(key)) {
        const bytes = crypto.getRandomValues(new Uint8Array(32));
        localStorage.setItem(key, Array.from(bytes, n => n.toString(16).padStart(2, "0")).join(""));
      }
      return localStorage.getItem(key);
    } catch (_) {
      throw Error("ブラウザの保存機能が必要です。通常のブラウザでリンクを開いてください。");
    }
  }
  function options(id, values, selected) {
    const select = el(id);
    select.replaceChildren(new Option("選択してください", ""));
    const list = Array.from(new Set(values));
    list.forEach(v => select.add(new Option(v, v)));
    select.value = list.includes(selected) ? selected : list.length === 1 ? list[0] : "";
  }
  function groups(selected) {
    options("group", choices.filter(c => c.area === el("area").value).map(c => c.group_name), selected);
  }
  el("area").onchange = () => groups();
  function render(data) {
    clearTimeout(timer);
    const s = data.status;
    const edit = ["invited", "returned"].includes(s);
    const labels = {
      invited:["入力", "スタッフ登録", "すべての項目を入力してください。"],
      returned:["要修正", "内容をご確認ください", "以下の項目を修正して再申請してください。"],
      pending:["申請済み", "管理者の承認待ちです", "申請を受け付けました。承認後、この画面でパスワードを設定できます。閉じた場合は同じ招待リンクから戻れます。"],
      approved:["承認済み", "初回パスワードの設定", "ログインIDを控え、7日以内に本人専用のパスワードを設定してください。"],
      done:["登録済み", "登録が完了しました", "下のIDと設定したパスワードでログインできます。"]
    };
    [el("tag").textContent, el("title").textContent, el("message").textContent] = labels[s];
    el("reason").textContent = data.reason || "";
    el("apply").hidden = !edit;
    el("setup").hidden = s !== "approved";
    el("account").hidden = !data.login_id;
    el("login").textContent = data.login_id || "";
    el("installGuide").hidden = s !== "done";
    el("inviteNote").hidden = s === "done";
    const ios = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
      (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    el("installHint").textContent = ios ? "iPhone・iPadは、次の画面でSafariの共有から「ホーム画面に追加」を選びます。" :
      /Android/.test(navigator.userAgent) ? "Androidは、次の画面でChromeのメニューから「アプリをインストール」または「ホーム画面に追加」を選びます。" :
      "スマホのSafariまたはChromeで勤怠画面を開くと、ホーム画面から起動できます。";
    el("refresh").hidden = s !== "pending";
    if (edit) {
      revision = data.revision;
      choices = data.choices;
      const v = data.fields || {};
      for (const key of ["display_name","phone_number","nearest_station"]) el(fields[key]).value = v[key] || "";
      options("area", choices.map(c => c.area), v.area);
      groups(v.group_name);
      el("submit").textContent = s === "returned" ? "修正して再申請する" : "この内容で申請する";
    }
    if (s === "pending") timer = setTimeout(() => { if (!document.hidden) run("view"); }, 30000);
    if (s === "done") el("setup").reset();
  }
  async function run(action, values = {}) {
    if (busy) return;
    busy = true;
    el("error").textContent = "";
    document.querySelectorAll("button").forEach(b => b.disabled = true);
    try {
      browser = browser || device();
      const r = await fetch("server/api/enrollment.php", {
        method:"POST", cache:"no-store", headers:{"Content-Type":"application/json","X-Enrollment":"1"},
        body:JSON.stringify({action, token, browser, ...values})
      });
      const data = await r.json();
      if (!r.ok || !data.ok) throw Error(data.error || "通信に失敗しました。");
      render(data);
    } catch (e) {
      if (action === "view") el("title").textContent = "申請状況を確認できません";
      el("refresh").hidden = false;
      el("error").textContent = e.message;
    } finally {
      document.querySelectorAll("button").forEach(b => b.disabled = false);
      busy = false;
    }
  }
  el("apply").onsubmit = e => {
    e.preventDefault();
    const values = {revision};
    for (const key in fields) values[key] = el(fields[key]).value;
    run("submit", values);
  };
  el("setup").onsubmit = e => {
    e.preventDefault();
    const password = el("password").value;
    if (password !== el("again").value) {
      el("error").textContent = "パスワードが一致しません。";
      return;
    }
    run("activate", {password});
  };
  el("refresh").onclick = () => run("view");
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && !el("refresh").hidden && el("apply").hidden && el("setup").hidden) run("view");
  });
  window.addEventListener("hashchange", () => location.reload());
  run("view");
})();
