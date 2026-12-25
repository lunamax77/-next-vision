(() => {
  const el = id => document.getElementById(id);
  const states = {pending:"承認待ち", returned:"再申請待ち", approved:"初回設定待ち", invited:"招待中"};
  const jst = time => new Date(time.replace(" ","T")+"Z").toLocaleString("ja-JP",{timeZone:"Asia/Tokyo",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit"});
  let busy = false;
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
  function hide() {el("issued").hidden = true; el("url").value = ""}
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
          link.hash = d.token;
          el("url").value = link.href;
          el("issued").hidden = false;
          el("linkLabel").textContent = "招待 #" + d.id + "　この画面を閉じる前にコピーしてください";
          el("issued").scrollIntoView({block:"center"});
        } else {
          if (action==="cancel" && el("linkLabel").textContent.startsWith("招待 #"+row.id+"　")) hide();
          el("result").textContent = action==="approve" ? "承認しました。発行ID　"+d.login_id :
            action==="return" ? "差し戻しました。本人の申請画面に修正内容が表示されます。" :
            action==="cancel" ? "取り消しました。" : d.sent ? "通知を再送しました。" : "通知の再送に失敗しました。";
        }
      }
      await load(action==="reload");
    } catch(e) {el("error").textContent=e.message}
    finally {busy=false}
  }
  el("copy").onclick = async () => {
    try {
      await navigator.clipboard.writeText(el("url").value);
      el("result").textContent="コピーしました。本人に個別に共有してください。";
    } catch (_) {
      el("url").select();
      el("result").textContent="選択したリンクをコピーしてください。";
    }
  };
  el("hide").onclick = hide;
  el("invite").onclick = () => change("invite");
  el("reload").onclick = () => change("reload");
  change("reload");
})();
