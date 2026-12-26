// The sanctioning authority's page (Project 2C session 10, ADR-024 decision 23). Talks only to this service with the
// key in the X-API-Key header; the key lives in a variable, never stored, never in a URL. Everything the service
// returns goes on the page as text (textContent), never as HTML.
"use strict";
const $ = (s) => document.querySelector(s);
let KEY = null, CUR = null;

function show(text, ok = false) { const m = $("#msg"); m.textContent = text; m.className = "msg " + (ok ? "ok" : "err"); }
function clear() { $("#msg").className = "msg hidden"; }

async function call(method, path, body) {
  const r = await fetch(path, { method, headers: { "X-API-Key": KEY, ...(body ? { "Content-Type": "application/json" } : {}) },
                                body: body ? JSON.stringify(body) : undefined });
  let data = {};
  try { data = await r.json(); } catch (e) { data = {}; }
  if (!r.ok) {
    const d = data.detail;
    throw new Error(Array.isArray(d) ? d.map((x) => x.msg).join("\n") : String(d || `HTTP ${r.status}`));
  }
  return data;
}

function cell(tr, text) { const td = document.createElement("td"); td.textContent = text; tr.appendChild(td); return td; }

async function list() {
  const data = await call("GET", "/appraisals");
  const body = $("#rows"); body.textContent = "";
  for (const a of data.appraisals) {
    const tr = document.createElement("tr");
    cell(tr, a.id); cell(tr, (a.product === "business_loan" ? "Business loan, " : "Home loan, ") + a.set); cell(tr, a.status.replaceAll("_", " ")); cell(tr, a.source);
    const b = document.createElement("button"); b.textContent = "Open"; b.className = "quiet";
    b.addEventListener("click", () => open(a.id).catch((e) => show(e.message)));
    cell(tr, "").appendChild(b);
    body.appendChild(tr);
  }
  $("#list").classList.remove("hidden");
}

async function open(id) {
  clear();
  const a = await call("GET", `/appraisals/${encodeURIComponent(id)}`);
  CUR = a;
  $("#title").textContent = `${a.id} · ${a.product === "business_loan" ? "Business loan" : "Home loan"} ${a.set} · ${a.status.replaceAll("_", " ")}`;
  $("#blindline").textContent = a.blind ? "Blind sample: decide from the facts; the recommendation shows after you decide." : "";
  $("#facts").textContent = a.facts.join("\n");
  $("#note").classList.add("hidden"); $("#note").textContent = "";
  $("#reveal").classList.toggle("hidden", a.blind && !a.decision);
  const sel = $("#reason"); sel.length = 1;
  for (const [k, v] of Object.entries(a.reasons)) { const o = document.createElement("option"); o.value = k; o.textContent = `${k}: ${v}`; sel.appendChild(o); }
  $("#decide").classList.toggle("hidden", a.status !== "awaiting_sanction");
  $("#reviewbox").classList.toggle("hidden", a.status !== "decline_awaiting_review");
  $("#events").textContent = a.events.map((e) => `${e.at} ${e.by}: ${e.what}`).join("\n")
    + (a.decision ? `\nDecision: ${a.decision.decision}${a.decision.amount ? " Rs " + a.decision.amount : ""}`
       + (a.decision.agrees ? " (as recommended)" : ` (override: ${a.decision.reason_code}; ${a.decision.text})`) : "");
  $("#case").classList.remove("hidden");
}

$("#go").addEventListener("click", async () => {
  KEY = $("#key").value.trim(); $("#key").value = "";
  try { await list(); $("#signin").classList.add("hidden"); clear(); } catch (e) { KEY = null; show(e.message); }
});
$("#refresh").addEventListener("click", () => list().catch((e) => show(e.message)));
$("#reveal").addEventListener("click", async () => {
  try {
    const r = await call("POST", `/appraisals/${encodeURIComponent(CUR.id)}/reveal`);
    $("#note").textContent = r.note; $("#note").classList.remove("hidden");
  } catch (e) { show(e.message); }
});
$("#submit").addEventListener("click", async () => {
  const amt = $("#amount").value.trim();
  const body = { decision: $("#decision").value, amount: amt ? Number(amt) : null,
                 reason_code: $("#reason").value || null, text: $("#text").value.trim() || null,
                 deviation_approved_by: $("#approver").value.trim() || null };
  try {
    const r = await call("POST", `/appraisals/${encodeURIComponent(CUR.id)}/decision`, body);
    await open(CUR.id); await list();                    // opening clears the message, so it comes last
    show(`Recorded: ${r.status.replaceAll("_", " ")}${r.agrees ? ", as recommended" : ", an override"}`, true);
  } catch (e) { show(e.message); }
});
for (const [id, agree] of [["#ragree", true], ["#rback", false]]) {
  $(id).addEventListener("click", async () => {
    try {
      const r = await call("POST", `/appraisals/${encodeURIComponent(CUR.id)}/review`, { agree, text: $("#rtext").value.trim() });
      await open(CUR.id); await list(); show(`Recorded: ${r.status.replaceAll("_", " ")}`, true);
    } catch (e) { show(e.message); }
  });
}
