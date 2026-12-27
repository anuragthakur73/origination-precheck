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
const make = (tag, text, attrs = {}, ...kids) => { const e = document.createElement(tag); e.textContent = text; for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); e.append(...kids); return e; };
const WHAT = {                                           // what a visitor sees in each loan, and the agent at work in it
  differs: ["A salary slip shows Rs 10,000 more than the bank received. Code finds it, you explain it, the AI writes the note, you decide.", "Completeness agent and Appraisal copilot"],
  shop: ["One PDF with a small shop's accounts, returns and certificates goes in. Most figures need nobody. The AI writes the credit memo.", "Credit memo assistant"],
  home: ["The whole way: decision, Key Facts Statement, letter, conditions and payout. No money moves.", "Completeness agent, Appraisal copilot and Closing agent"],
  odd: ["Three awkward papers, one of them with an order to the AI written on it. See what the agent does with each.", "Document agent"],
};
function card(k, x) {
  const done = x.steps.filter((i) => i.is === "done").length, n = x.now;
  const kids = [make("h3", `${x.title} `, {}, make("span", !n ? "finished" : x.touched ? `step ${done + 1} of ${x.steps.length}` : `about ${x.minutes} minutes`, { class: "tag" + (!n ? " good" : x.touched ? " warn" : "") })),
    make("p", WHAT[k][0]), make("p", `AI at work: ${WHAT[k][1]}. Loan number ${x.id}.`, { class: "quiet" })];
  if (n) kids.push(make("p", "", {}, make("a", x.touched ? "Go on" : "Start", { class: "go", href: `${n.page}?as=${n.who}&loan=${k}`, "aria-label": `${x.touched ? "Go on" : "Start"}: ${x.title}` })), ...(x.touched ? [make("p", `Next, as the ${n.who}: ${n.title}`, { class: "quiet" })] : []));
  else kids.push(make("p", x.end));
  kids.push(make("details", "", {}, make("summary", "The steps"), make("ol", "", { class: "steps" }, ...x.steps.map((i) => make("li", `${i.title} (${i.who})${i.is === "done" ? ", done" : ""}`, { class: i.is })))));
  return make("div", "", { class: "loan" }, ...kids);
}
async function load() {
  const s = await call("GET", "/demo/state"), m = s.spend, st = await call("GET", "/demo/steps");
  $("#hello").textContent = `Signed in as ${s.guest}, until ${s.until}`;
  const left = Math.min(m.daily_limit - m.today, m.your_limit - m.yours_today, m.monthly_limit - m.month);
  $("#live").textContent = !s.live ? "agents are off" : left > 0.4 ? "agents are live" : "today's agent budget is nearly used";
  $("#live").className = "tag " + (s.live && left > 0.4 ? "good" : "warn");
  $("#spend").textContent = `Agents today: ${usd(m.yours_today)} of your ${usd(m.your_limit)}, and ${usd(m.today)} of ${usd(m.daily_limit)} for all guests. At a limit the agents stop and people carry on without them.`;
  $("#loans").replaceChildren(...Object.entries(s.guide).map(([k, x]) => card(k, x)));
  if (!Object.keys(s.guide).length) $("#loans").replaceChildren(make("p", "The guide is not available just now. The loans themselves work: use \"Look around without the guide\" below."));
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
