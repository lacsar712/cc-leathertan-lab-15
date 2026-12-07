/* 皮革鞣制台 · 出厂鞣制签 */
(function () {
  const api = "/api/certs";
  const title = "出厂鞣制签";
  async function refresh() {
    const rows = await LT.get(api);
    LT.renderTable(document.getElementById("data-table"), rows.items || [], ["id", "status", "cert_code", "note"]);
    const sum = await LT.get(api + "/summary");
    document.getElementById("summary-box").textContent = JSON.stringify(sum, null, 2);
  }
  async function sealView(drumNo) {
    if (!drumNo) return;
    const out = await LT.get("/api/gate/seal?drum_no=" + encodeURIComponent(drumNo));
    const el = document.getElementById("seal-box");
    el.innerHTML = `<div class="chip ${out.green ? "ok" : "red"}">章面：${out.seal === "green" ? "绿" : "灭"}</div>` +
      `<p class="muted">${out.green ? "三账齐套，可放证" : "章面先灭，洞项逐条点名"}</p>` +
      (out.holes && out.holes.length ? `<ul class="holes-list">${out.holes.map((h) => `<li>${h}</li>`).join("")}</ul>` : "");
    LT.ledgerBook(el, out, null);
    el.innerHTML += `<p class="archive-note">证码只由放证口分配；三账不齐禁出厂签</p>`;
  }
  async function inspectView(drumNo) {
    if (!drumNo) return;
    const out = await LT.get("/api/gate/inspect?drum_no=" + encodeURIComponent(drumNo));
    LT.appendixView(document.getElementById("inspect-box"), out);
  }
  async function archiveView(drumNo) {
    if (!drumNo) return;
    const out = await LT.get("/api/gate/archive?drum_no=" + encodeURIComponent(drumNo));
    LT.archiveBox(document.getElementById("archive-box"), out);
  }
  function drumInput() {
    return document.getElementById("seal-ref").value.trim() || document.getElementById("issue-drum").value.trim();
  }
  function bind() {
    LT.wireChrome();
    document.getElementById("btn-refresh").onclick = () => refresh().catch((e) => LT.flash(e, true));
    document.getElementById("action-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const fd = new FormData(e.target);
        const body = {};
        fd.forEach((v, k) => { body[k] = v; });
        await LT.post(api, body);
        LT.flash(title + "已写入（非正式证，正式证须放证口）", false);
        e.target.reset();
        await refresh();
      } catch (ex) { LT.flash(ex, true); }
    };
    document.getElementById("btn-seal").onclick = () => sealView(drumInput()).catch((e) => LT.flash(e, true));
    document.getElementById("btn-issue").onclick = async () => {
      try {
        const drumNo = document.getElementById("issue-drum").value.trim();
        const grade = document.getElementById("issue-grade").value;
        const out = await LT.post("/api/certs/issue", { drum_no: drumNo, grade });
        LT.flash("放证成功 · 正式证码 " + out.item.cert_code, false);
        await refresh();
        await inspectView(drumNo);
        await sealView(drumNo);
      } catch (ex) {
        LT.flash(ex, true);
        // 有洞：章面先灭 + 洞项写证详情 + 归档匣。
        const drumNo = document.getElementById("issue-drum").value.trim();
        await sealView(drumNo);
        await archiveView(drumNo);
      }
    };
    document.getElementById("btn-inspect").onclick = () => inspectView(drumInput()).catch((e) => LT.flash(e, true));
    document.getElementById("btn-archive").onclick = () => archiveView(document.getElementById("archive-ref").value.trim()).catch((e) => LT.flash(e, true));
    document.getElementById("btn-cross").onclick = async () => {
      try {
        const ref = document.getElementById("cross-ref").value.trim();
        const out = await LT.get("/api/gate/snapshot?ref=" + encodeURIComponent(ref));
        document.getElementById("cross-out").textContent = JSON.stringify(out, null, 2);
        LT.renderReadiness(document.getElementById("readiness-box"), out.readiness);
      } catch (ex) { LT.flash(ex, true); }
    };
  }
  function start() {
    bind();
    setTimeout(async () => {
      try { await LT.boot(title); await refresh(); }
      catch (e) { LT.flash(e, true); }
    }, 50);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
