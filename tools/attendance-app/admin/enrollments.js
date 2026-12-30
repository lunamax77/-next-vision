(() => {
  const el = id => document.getElementById(id);
  const states = {pending:"承認待ち", returned:"再申請待ち", approved:"初回設定待ち", invited:"招待中"};
  const jst = time => new Date(time.replace(" ","T")+"Z").toLocaleString("ja-JP",{timeZone:"Asia/Tokyo",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit"});
  let busy = false;
  const approvedText = [
    "勤怠アプリの登録を承認しました。",
    "最初と同じリンクをもう一度開いて、",
    "パスワードを決めてください（7日以内）。",
    "",
    "IDとパスワードは必ず控えてください。"
  ].join("\n");
  // 再発行時は申請の進み具合に合わせて、本人が次にすることを書く。
  function lineText(link, status) {
    const link7 = ["", "▼あなた専用のリンク（7日以内）", link, ""];
    if (status === "approved") return ["勤怠アプリのリンクを新しくしました。", "下のリンクを開いて、パスワードを決めてください。",
      ...link7, "IDとパスワードは必ず控えてください。"].join("\n");
    if (status === "pending") return ["勤怠アプリのリンクを新しくしました。", "申請は受付済みです。承認の連絡をしたら、", "下のリンクを開いてください。",
      ...link7, "前のリンクは使えません。"].join("\n");
    return ["勤怠アプリの登録をお願いします。", "下のリンクから申請してください。", ...link7,
      "エリアとグループが分からないときは、", "聞いてください。", "", "申請が終わったら教えてください。"].join("\n");
  }
  async function copyText(text, field) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (_) {
      const t = field || document.body.appendChild(document.createElement("textarea"));
      if (!field) t.value = text;
      t.focus();
      t.select();
      let ok = false;
      try { ok = document.execCommand("copy"); } catch (_) {}
      if (!field) t.remove();
      return ok;
    }
  }
  function add(parent, tag, value, css) {
    const n = document.createElement(tag);
    n.textContent = value || "";
    if (css) n.className = css;
    parent.append(n);
    return n;
  }
  async function api(input) {
    const config = input ? {
      method:"POST", headers:{"Content-Type":"application/json","X-Enrollment":"1"}, body:JSON.stringify(input)
    } : {cache:"no-store"};
    const r = await fetch("../server/admin_api/enrollments.php",config);
    const data = await r.json();
    if (!r.ok || !data.ok) throw Error(data.error || "取得できませんでした。");
    return data;
  }
  function card(row) {
    const box = add(el("requests"),"article",null,"card card-pad");
    box.id = "request-" + row.id;
    const head = add(box,"div",null,"page-head");
    add(head,"h3","#" + row.id + "　" + (row.display_name || "招待リンク"));
    add(head,"span",states[row.status],"state");
    add(box,"p",(row.submitted_at ? "申請 " + jst(row.submitted_at) + "　" : "") + "期限 " + jst(row.expires_at),"note");
    if (row.expired) add(box,"p","期限切れです。本人を確認してリンクを再発行してください。","warn");
    if (row.phone_number) {
      const info = add(box,"dl");
      for (const [key,title] of Object.entries({phone_number:"電話番号",nearest_station:"最寄駅",area:"エリア",group_name:"グループ"})) {
        add(info,"dt",title);
        add(info,"dd",row[key]);
      }
      if (!Number(row.located)) add(box,"p","最寄駅の座標を取得できませんでした。駅名をご確認ください。","warn");
    }
    if (row.login_id) add(box,"p","発行済みID　"+row.login_id+"　本人のパスワード設定後に有効になります。");
    if (row.reason) add(box,"p","差し戻し理由　" + row.reason);
    const pending = row.status === "pending";
    if (pending) add(box,"p",({sent:"申請通知を送信受付済み",sending:"通知を送信中",failed:"通知の送信に失敗しました"})[row.mail_status],row.mail_status==="failed"?"warn":"note");
    const actions = add(box,"div",null,"actions");
    function button(name,action,css="secondary") {
      const b = add(actions,"button",name,"btn "+css);
      b.onclick = () => change(action,row);
    }
    if (pending) {
      if (!row.expired) button("承認して登録","approve","");
      button("差し戻す","return");
      if (row.mail_status==="failed") button("通知を再送","resend");
    }
    if (row.status === "approved") {
      add(actions,"button","承認の連絡文をコピー","btn").onclick = async () => {
        el("result").textContent = await copyText(approvedText)
          ? "承認の連絡文をコピーしました。LINEで本人に送ってください。" : "コピーできませんでした。";
      };
    }
    button("リンク再発行","reissue");
    if (row.status !== "approved") button("取消","cancel","danger");
  }
  async function load(focus) {
    const data = await api();
    el("requests").replaceChildren();
    const n = data.requests.filter(r=>r.status==="pending").length;
    el("count").textContent = "承認待ち " + n + "件　／　招待・申請一覧 " + data.requests.length + "件";
    for (const row of data.requests) card(row);
    if (!data.requests.length) add(el("requests"),"p","現在、招待中・手続き中のスタッフはいません。","note");
    if (focus && /^#request-\d+$/.test(location.hash)) el(location.hash.slice(1))?.scrollIntoView();
  }
  function hide() {el("issued").hidden = true; el("url").value = ""; el("lineText").value = ""}
  async function change(action,row) {
    if (busy) return;
    const input = {action};
    if (row) {
      Object.assign(input,{id:row.id,status:row.status,revision:Number(row.revision)});
      if (action === "return") {
        const reason = prompt("本人に伝える修正内容を入力してください（300文字以内）");
        if (!reason?.trim()) return;
        input.reason = reason.trim();
      }
      if (action === "approve" && !confirm(row.display_name + " さんを承認し、スタッフIDを発行しますか？")) return;
      if (action === "reissue" && !confirm("本人確認は済みましたか？旧リンクを無効にします。新しいリンクは必ず本人だけにお渡しください。")) return;
      if (action === "cancel" && !confirm("#" + row.id + " の招待と申請情報を削除しますか？")) return;
    }
    busy = true;
    el("error").textContent = "";
    el("result").textContent = "";
    try {
      if (action !== "reload") {
        const d = await api(input);
        if (d.token) {
          const link = new URL("../join.html",location.href);
          // LINEで押したとき、LINE内ではなくSafariやChromeで開かせる指定。
          link.search = "?openExternalBrowser=1";
          link.hash = d.token;
          el("url").value = link.href;
          el("lineText").value = lineText(link.href, row?.status);
          el("issued").hidden = false;
          el("linkLabel").textContent = "招待 #" + d.id + "　この画面を閉じる前にコピーしてください";
          el("issued").scrollIntoView({block:"center"});
        } else {
          if (action==="cancel" && el("linkLabel").textContent.startsWith("招待 #"+row.id+"　")) hide();
          el("result").textContent = action==="approve" ? "承認しました。発行ID　"+d.login_id+"　下の「承認の連絡文をコピー」から本人に知らせてください。" :
            action==="return" ? "差し戻しました。本人の申請画面に修正内容が表示されます。" :
            action==="cancel" ? "取り消しました。" : d.sent ? "通知を再送しました。" : "通知の再送に失敗しました。";
        }
      }
      await load(action==="reload");
    } catch(e) {el("error").textContent=e.message}
    finally {busy=false}
  }
  el("copy").onclick = async () => {
    el("result").textContent = await copyText(el("url").value, el("url"))
      ? "コピーしました。本人に個別に共有してください。" : "選択したリンクをコピーしてください。";
  };
  el("copyLine").onclick = async () => {
    el("result").textContent = await copyText(el("lineText").value, el("lineText"))
      ? "LINE用の文面をコピーしました。本人とのトークに貼り付けてください。" : "選択した文面をコピーしてください。";
  };
  el("hide").onclick = hide;
  el("invite").onclick = () => change("invite");
  el("reload").onclick = () => change("reload");
  change("reload");
})();
