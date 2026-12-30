// 管理画面 共通シェル(上バー + 左メニュー)
(function () {
  const page = document.body.dataset.page || "";
  const nav = [
    // index.html は http に転送されるため、フォルダのURLを使う
    { href: "./", key: "today", label: "本日の状況", icon: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>' },
    { href: "corrections.html", key: "corrections", label: "訂正申請", icon: '<path d="M4 20h4l10-10-4-4L4 16z"/><path d="M12 8l4 4"/>', badge: true },
    { href: "enrollments.html", key: "enroll", label: "登録申請", icon: '<circle cx="9" cy="7" r="4"/><path d="M2 21v-2a6 6 0 0 1 6-6h2a6 6 0 0 1 6 6v2M19 7v6m-3-3h6"/>' },
    { href: "accounts.html", key: "staff", label: "スタッフ", icon: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4a3.5 3.5 0 0 1 0 7M21.5 20a6.5 6.5 0 0 0-4.5-6.2"/>' },
    { href: "notifications.html", key: "notify", label: "通知・サマリー", icon: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>' },
  ];
  const top = document.createElement("div");
  top.className = "topbar";
  top.innerHTML = `
    <div class="brand">
      <button type="button" class="menu-toggle" id="menuToggle" aria-label="メニュー"><svg viewBox="0 0 24 24"><path d="M4 7h16M4 12h16M4 17h16"/></svg></button>
      <span class="brand-logo"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg></span>
      <span>勤怠管理</span>
    </div>
    <div class="topbar-right">
      <span class="company">NEXT VISION</span>
      <span>管理者</span>
      <span class="avatar">管</span>
    </div>`;
  const side = document.createElement("aside");
  side.className = "sidebar";
  side.id = "sidebar";
  side.innerHTML = nav.map((n) => `
    <a href="${n.href}" class="${n.key === page ? "active" : ""}">
      <svg viewBox="0 0 24 24">${n.icon}</svg><span>${n.label}</span>${n.badge ? '<span class="nav-badge" id="navPendingBadge" hidden></span>' : ""}
    </a>`).join("");
  const main = document.querySelector(".main");
  const shell = document.createElement("div");
  shell.className = "shell";
  document.body.insertBefore(top, document.body.firstChild);
  document.body.insertBefore(shell, main);
  shell.appendChild(side);
  shell.appendChild(main);
  document.getElementById("menuToggle").addEventListener("click", () => side.classList.toggle("open"));
  main.addEventListener("click", () => side.classList.remove("open"));

  // 承認待ちの訂正申請の件数をメニューに表示
  fetch("../server/admin_api/corrections.php", { cache: "no-store" })
    .then((r) => r.json())
    .then((d) => {
      const b = document.getElementById("navPendingBadge");
      if (!b || !d.ok) return;
      const n = (d.pending || []).length;
      b.textContent = String(n);
      b.hidden = n === 0;
    })
    .catch(() => {});
})();
