// The sanctioning authority's page (Project 2C session 10, ADR-024 decision 23). Talks only to this service with the
// key in the X-API-Key header; the key lives in a variable, never stored, never in a URL. Everything the service
// returns goes on the page as text (textContent), never as HTML.
"use strict";
const $ = (s) => document.querySelector(s);
let KEY = null, CUR = null, REC = null;                    // REC: the recommendation, once it was asked for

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

function row(a) {
  const tr = document.createElement("tr");
  cell(tr, a.id); cell(tr, (a.product === "business_loan" ? "Business loan, " : "Home loan, ") + a.set); cell(tr, a.status.replaceAll("_", " ")); cell(tr, a.source);
  const b = document.createElement("button"); b.textContent = "Open"; b.className = "quiet";
  b.addEventListener("click", () => open(a.id).catch((e) => show(e.message)));
  cell(tr, "").appendChild(b);
  return tr;
}
async function list() {
  const every = (await call("GET", "/appraisals")).appraisals, wait = every.filter((a) => a.status === "awaiting_sanction"), review = every.filter((a) => a.status === "decline_awaiting_review");
  const done = every.filter((a) => !wait.includes(a) && !review.includes(a));
  $("#rows").replaceChildren(...wait.map(row)); $("#reviewrows").replaceChildren(...review.map(row)); $("#donerows").replaceChildren(...done.map(row));
  $("#norows").classList.toggle("hidden", wait.length > 0); $("#noreviews").classList.toggle("hidden", review.length > 0); $("#decided").classList.toggle("hidden", !done.length);
  $("#list").classList.remove("hidden");
}

// ------------------------------------------------------------ the three choices: each shows only what it needs
const picked = () => document.querySelector("input[name=decision]:checked")?.value || null;
const rupees = (n) => `Rs ${Number(n).toLocaleString("en-IN")}`;
const recommended = (d) => REC !== null && (d === "decline" ? REC.outcome === "decline" : d === "sanction" && ["sanction", "sanction_with_deviation"].includes(REC.outcome));
function choices() {
  const d = picked(), blind = CUR.blind, seen = REC !== null, plain = !d || recommended(d), shown = seen || CUR.recommendation_shown;
  $("#first").classList.toggle("hidden", blind || shown);
  $("#sanctionsays").textContent = recommended("sanction") ? `Approve ${rupees(REC.amount)}, as recommended.${REC.deviations.length ? " Needs the name of whoever approved the deviations." : " Nothing more to fill in."}` : seen ? "Approve the loan against the recommendation. Needs the amount, a reason and one line on why." : "Approve the loan.";
  $("#declinesays").textContent = recommended("decline") ? "This is what is recommended." : "Needs a reason and one line on why.";
  $("#amountbox").classList.toggle("hidden", !d || d === "decline" || plain);
  $("#limitbox").classList.toggle("hidden", !CUR.two_parts || !d || d === "decline" || plain);
  $("#whybox").classList.toggle("hidden", plain);
  $("#ifblind").classList.toggle("hidden", seen || d === "modify");
  $("#amountsays").textContent = !seen && d === "sanction" ? " (leave empty to take the recommended amount)" : "";
  $("#approverbox").classList.toggle("hidden", !d || d === "decline" || (seen && !REC.deviations.length));
  $("#submit").disabled = !d || !(blind || shown);
}

async function open(id) {
  clear();
  const a = await call("GET", `/appraisals/${encodeURIComponent(id)}`);
  CUR = a; REC = null;
  $("#title").textContent = `${a.id} · ${a.product === "business_loan" ? "Business loan" : "Home loan"} ${a.set} · ${a.status.replaceAll("_", " ")}`;
  $("#blindline").textContent = a.blind ? "Blind sample: decide from the facts; the recommendation shows after you decide." : "";
  $("#facts").textContent = a.facts.join("\n");
  $("#note").classList.add("hidden"); $("#note").textContent = "";
  $("#reveal").classList.toggle("hidden", a.blind && !a.decision);
  for (const i of document.querySelectorAll("input[name=decision]")) i.checked = false;
  for (const i of ["#amount", "#limit", "#text", "#approver", "#rtext"]) $(i).value = "";
  const sel = $("#reason"); sel.length = 1;
  for (const [k, v] of Object.entries(a.reasons)) { const o = document.createElement("option"); o.value = k; o.textContent = v.charAt(0).toUpperCase() + v.slice(1); sel.appendChild(o); }
  $("#decide").classList.toggle("hidden", a.status !== "awaiting_sanction");
  $("#reviewbox").classList.toggle("hidden", a.status !== "decline_awaiting_review");
  const d = a.decision, back = !d && a.review && !a.review.agree;
  $("#outcome").classList.toggle("hidden", !d && !back);
  $("#outcomesays").textContent = back ? `The second person (${a.review.by}) did not agree with the decline and sent the loan back: "${a.review.text}". Decide again.` : !d ? "" :
    (d.decision === "decline" ? `Declined by ${d.by}.` : `Sanctioned by ${d.by}: ${rupees(d.amount)}${d.decision === "modify" ? ", a different amount" : ""}${d.cash_credit === undefined ? "" : `; cash credit limit ${rupees(d.cash_credit)}, term loan ${rupees(d.amount - d.cash_credit)}`}.`) + (d.agrees ? " As recommended." : ` Not as recommended. The reason given: "${d.text}".`)
    + (a.status === "declined" ? ` ${a.review.by} reviewed the decline and agreed.` : a.status === "decline_awaiting_review" ? " It is final only once a second person has reviewed it." : "")
    + (d.decision === "decline" ? "" : " Next, the officer starts the closing: the loan is on the closing page now.") + " A recorded decision can't be changed on this page.";
  choices();
  $("#events").textContent = a.events.map((e) => `${e.at} ${e.by}: ${e.what}`).join("\n")
    + (a.earlier || []).map(({ decision: x, review: r }) => `\nEarlier decline by ${x.by}${x.reason_code ? ` (${x.reason_code}; ${x.text})` : ""}, sent back by ${r.by}: ${r.text}`).join("")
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
    REC = r.recommendation; $("#note").textContent = r.note; $("#note").classList.remove("hidden"); choices();
  } catch (e) { show(e.message); }
});
for (const i of document.querySelectorAll("input[name=decision]")) i.addEventListener("change", choices);
$("#submit").addEventListener("click", async () => {
  const val = (box, field) => ($(box).classList.contains("hidden") ? "" : $(field).value.trim()), amt = val("#amountbox", "#amount"), limit = val("#limitbox", "#limit");      // a hidden field is not sent
  const body = { decision: picked(), amount: amt ? Number(amt) : null, cash_credit: limit ? Number(limit) : null, reason_code: val("#whybox", "#reason") || null, text: val("#whybox", "#text") || null,
                 deviation_approved_by: val("#approverbox", "#approver") || null };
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
