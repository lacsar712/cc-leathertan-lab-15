/* 皮革鞣制台 · 中和复鞣 · 复鞣渗透账 */
(function () {
  const api = "/api/neuts";
  const title = "中和复鞣 · 复鞣渗透账";
  let currentDrum = "";
  async function refresh() {
    const rows = await LT.get(api);
    LT.renderTable(document.getElementById("data-table"), rows.items || [], ["id", "status", "note"]);
    const sum = await LT.get(api + "/summary");
    document.getElementById("summary-box").textContent = JSON.stringify(sum, null, 2);
    if (!currentDrum && rows.items && rows.items.length) currentDrum = String(rows.items[0].drum_no || "");
    await loadLedger(currentDrum);
  }
  async function loadLedger(drumNo) {
    if (!drumNo) return;
    const out = await LT.get(api + "/ledger?drum_no=" + encodeURIComponent(drumNo));
    LT.ledgerBook(document.getElementById("ledger-box"), out, "penetration");
    const ap = await LT.get("/api/neuts/appendix?drum_no=" + encodeURIComponent(drumNo));
    LT.appendixView(document.getElementById("appendix-box"), ap);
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
        currentDrum = String(body.drum_no || currentDrum);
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
    const box = document.getElementById("ledger-ref");
    if (box) box.onchange = () => { currentDrum = box.value.trim(); loadLedger(currentDrum).catch((e) => LT.flash(e, true)); };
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
