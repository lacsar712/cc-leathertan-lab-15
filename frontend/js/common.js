window.LT = {
  tokenKey: "leathertan_token",
  getToken() { try { return sessionStorage.getItem(this.tokenKey) || ""; } catch (_) { return ""; } },
  setToken(token) {
    try {
      if (token) sessionStorage.setItem(this.tokenKey, token);
      else sessionStorage.removeItem(this.tokenKey);
    } catch (_) {}
  },
  headers(extra) {
    const h = Object.assign({}, extra || {});
    const token = this.getToken();
    if (token) h["X-Leathertan-Token"] = token;
    return h;
  },
  wireChrome() {
    const btn = document.getElementById("btn-logout");
    if (btn && !btn.dataset.bound) {
      btn.dataset.bound = "1";
      btn.onclick = async () => {
        try { await this.post("/api/logout", {}); } catch (_) {}
        this.setToken("");
        location.href = "/login";
      };
    }
  },
  async boot(title) {
    this.wireChrome();
    let me = null;
    try { me = await this.get("/api/me"); } catch (_) { me = null; }
    if (!me || !me.user) { location.href = "/login"; return; }
    const banner = document.getElementById("session-banner");
    if (banner) banner.textContent = me.user.username + " · " + me.user.role + (title ? " · " + title : "");
    if (me.user.role !== "dispatcher") {
      document.querySelectorAll("[data-write-only]").forEach((el) => {
        el.style.opacity = .5;
        el.querySelectorAll("input,button,select").forEach(i => i.disabled = true);
      });
    }
    this.renderChainHint();
  },
  renderChainHint() {
    const box = document.getElementById("triage-hint");
    if (!box) return;
    this.get("/api/gate/triage").then((data) => {
      if (!data.items || !data.items.length) {
        box.innerHTML = '<span class="chip ok">当前无阻断提示</span>';
        return;
      }
      box.innerHTML = `<p class="muted">共 ${data.count} 条</p><ul>` +
        data.items.slice(0, 12).map(i => `<li><span class="chip warn">${i.kind}</span> ${i.ref} · ${i.text}</li>`).join("") +
        "</ul>";
    }).catch((e) => { box.textContent = e.message || String(e); });
  },
  renderReadiness(el, readiness) {
    if (!el || !readiness) return;
    el.innerHTML = `<p>${readiness.summary_zh || ""}</p>` + (readiness.checks || []).map(c =>
      `<div class="chip ${c.ok ? "ok" : "warn"}">${c.title}: ${c.ok ? "可继续" : "阻断"}</div> <span class="muted">${c.detail}</span><br/>`
    ).join("");
  },
  async get(url) {
    const r = await fetch(url, { credentials: "same-origin", headers: this.headers() });
    if (r.status === 401) { this.setToken(""); location.href = "/login"; throw new Error("未登录"); }
    return r.json();
  },
  async post(url, body) {
    const r = await fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: this.headers({ "Content-Type": "application/json" }),
      body: JSON.stringify(body || {})
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || ("HTTP " + r.status));
    return data;
  },
  async api(method, url, body) {
    if (method === "GET") return this.get(url);
    const data = await this.post(url, body);
    if (data.token) this.setToken(data.token);
    return data;
  },
  renderTable(el, rows, prefer) {
    if (!el) return;
    if (!rows || !rows.length) { el.innerHTML = "<p class=\"muted\">暂无数据</p>"; return; }
    const keys = prefer && prefer.length ? [...new Set([...prefer, ...Object.keys(rows[0])])] : Object.keys(rows[0]);
    el.innerHTML = "<table><thead><tr>" + keys.map(k => `<th>${k}</th>`).join("") + "</tr></thead><tbody>" +
      rows.map(r => "<tr>" + keys.map(k => `<td>${r[k] ?? ""}</td>`).join("") + "</tr>").join("") + "</tbody></table>";
  },
  flash(msg, err) {
    const bar = document.getElementById("flash-bar");
    if (!bar) { alert(msg); return; }
    bar.classList.remove("hidden");
    bar.classList.toggle("err", !!err);
    bar.textContent = String(msg && msg.message ? msg.message : msg);
  }
};
LT.wireChrome();

LT.ledgerBook = function (el, data, focus) {
  if (!el || !data) return;
  const L = data.ledgers || {};
  const names = { chrome: "铬滴定账", penetration: "复鞣渗透账", moisture: "烘干含水账" };
  const cells = ["chrome", "penetration", "moisture"].map((k) => {
    const b = L[k] || {};
    const cls = b.ok ? "green" : "red";
    const star = focus === k ? " · 本席" : "";
    return `<div class="ledger-cell ${cls}"><h3>${names[k]}${star}</h3>` +
      `<div class="val">${b.ok ? "齐" : "有洞"} · 值=${b.value ?? "空"}</div></div>`;
  }).join("");
  const holes = (data.holes || []).length
    ? `<ul class="holes-list">${data.holes.map((h) => `<li>${h}</li>`).join("")}</ul>`
    : '<p class="chip ok">三账齐套</p>';
  el.innerHTML = `<div class="chip ${data.green ? "ok" : "red"}">章面：${data.green ? "绿" : "灭"}${data.cert_code ? " · 证码 " + data.cert_code : ""}</div>` +
    `<div class="ledger-book">${cells}</div>${holes}`;
};

LT.appendixView = function (el, data) {
  if (!el || !data) return;
  LT.ledgerBook(el, data);
  const badge = data.external_release
    ? `<p class="chip ok">客商占验 · 可外发 · 正式证码 ${data.cert_code}</p>`
    : `<p class="chip red">客商占验 · 禁外发 · ${data.cert_code ? "证码 " + data.cert_code : "无正式证码"}</p>`;
  el.innerHTML += badge;
};

LT.archiveBox = function (el, data) {
  if (!el || !data) return;
  const items = data.items || [];
  if (!items.length) { el.innerHTML = '<p class="muted">归档匣为空</p>'; return; }
  el.innerHTML = items.map((i) =>
    `<div class="chip page red">只读归档 #${i.id} · ${i.drum_no} · 禁外发</div>` +
    `<ul class="holes-list">${String(i.holes || "").split("；").filter(Boolean).map((h) => `<li>${h}</li>`).join("")}</ul>`
  ).join("");
};
