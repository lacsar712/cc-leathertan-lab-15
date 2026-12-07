/* 皮革鞣制台 · 生皮点收 */
(function () {
  const api = "/api/hides";
  const title = "生皮点收";
  async function refresh() {
    const rows = await LT.get(api);
    LT.renderTable(document.getElementById("data-table"), rows.items || [], ["id", "status", "note"]);
    const sum = await LT.get(api + "/summary");
    document.getElementById("summary-box").textContent = JSON.stringify(sum, null, 2);
  }
  async function badges() {
    const out = await LT.get("/api/gate/hides_board");
    const el = document.getElementById("badge-box");
    if (!el) return;
    el.innerHTML = (out.items || []).map((i) =>
      `<div class="chip ${i.complete_badge ? "ok" : "red"}">${i.hide_lot} · ${i.drum_no || "未配对"} · ${i.complete_badge ? "完工" : "禁完工"}</div>` +
      ((i.holes || []).length ? `<ul class="holes-list">${i.holes.map((h) => `<li>${h}</li>`).join("")}</ul>` : "")
    ).join("");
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
        LT.flash(title + "已写入", false);
        e.target.reset();
        await refresh();
      } catch (ex) { LT.flash(ex, true); }
    };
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
      try { await LT.boot(title); await refresh(); await badges(); }
      catch (e) { LT.flash(e, true); }
    }, 50);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
