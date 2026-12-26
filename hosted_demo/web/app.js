// The demo's start page (ADR-040). The key is kept in this tab's session storage, so the three pages can be opened without typing it again; closing the tab
// forgets it. Everything the service returns goes on the page as text.
"use strict";
const $ = (s) => document.querySelector(s);
const show = (text, ok = false) => { const m = $("#msg"); m.textContent = text; m.className = "msg" + (ok ? " ok" : ""); };
const words = (s) => String(s).replaceAll("_", " ");
const usd = (n) => `$${n.toFixed(2)}`;

async function call(method, path) {
  const r = await fetch(path, { method, headers: { "X-API-Key": `${sessionStorage.getItem("demo-key")}.officer` } });
  let data = {};
  try { data = await r.json(); } catch (e) { data = {}; }
  if (!r.ok) throw Object.assign(new Error(String(data.detail || `HTTP ${r.status}`)), { status: r.status });
  return data;
}
async function load() {
  const s = await call("GET", "/demo/state"), m = s.spend, st = await call("GET", "/demo/steps");
  $("#hello").textContent = `Signed in as ${s.guest}, until ${s.until}`;
  const left = Math.min(m.daily_limit - m.today, m.your_limit - m.yours_today, m.monthly_limit - m.month);
  $("#live").textContent = !s.live ? "agents are off" : left > 0.4 ? "agents are live" : "today's agent budget is nearly used";
  $("#live").className = "tag " + (s.live && left > 0.4 ? "good" : "warn");
  $("#spend").textContent = `Agents today: ${usd(m.yours_today)} of your ${usd(m.your_limit)}, and ${usd(m.today)} of ${usd(m.daily_limit)} for all guests. At a limit the agents stop and people carry on without them.`;
  for (const e of document.querySelectorAll("[data-loan]")) { const x = s.loans[e.dataset.loan]; e.textContent = x ? words(x) : ""; }
  for (const e of document.querySelectorAll("[data-id]")) e.textContent = s.ids[e.dataset.id];
  $("#steps").replaceChildren(...st.steps.map((x) => { const li = document.createElement("li"); li.textContent = `${x.agent}, ${words(x.tool)}: ${x.reason}`; return li; }));
  $("#nosteps").classList.toggle("hidden", st.steps.length > 0);
  $("#signin").classList.add("hidden"); $("#in").classList.remove("hidden");
}
function out() { sessionStorage.removeItem("demo-key"); $("#in").classList.add("hidden"); $("#signin").classList.remove("hidden"); }
async function start() { try { await load(); $("#msg").className = "msg hidden"; } catch (e) { if (e.status === 401) out(); show(e.message); } }

$("#go").addEventListener("click", () => { const k = $("#key").value.trim(); $("#key").value = ""; if (k) { sessionStorage.setItem("demo-key", k); start(); } });
$("#key").addEventListener("keydown", (e) => { if (e.key === "Enter") $("#go").click(); });
$("#out").addEventListener("click", () => { out(); show("Signed out.", true); });
$("#reset").addEventListener("click", async () => {
  const b = $("#reset"), sure = b.dataset.sure;
  if (!sure) { b.dataset.sure = "1"; b.textContent = "Reset: everything you did here goes. Click again"; setTimeout(() => { delete b.dataset.sure; b.textContent = "Reset my loans"; }, 5000); return; }
  b.disabled = true;
  try { await call("POST", "/demo/reset"); await load(); show("Your loans are as they were at the start.", true); } catch (e) { show(e.message); } finally { b.disabled = false; delete b.dataset.sure; b.textContent = "Reset my loans"; }
});
if (sessionStorage.getItem("demo-key")) start();
