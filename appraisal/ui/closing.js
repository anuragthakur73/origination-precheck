// The closing page (ADR-036): sanction to handover. Talks only to this service, with the key in a header; the key lives in a variable. Everything the service returns
// goes on the page as text, never as HTML. What may be done is the service's to say: the page only shows its answer.
"use strict";
const $ = (s) => document.querySelector(s);
let KEY = "", CUR = null, ME = { role: null };

const el = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "on") e.addEventListener(v[0], v[1]); else if (k === "text") e.textContent = v; else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...kids.filter((k) => k !== null));
  return e;
};
const words = (s) => String(s).replaceAll("_", " ");
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const money = (n) => Number(n).toLocaleString("en-IN");
function show(text, ok = false) { const m = $("#msg"); m.textContent = text; m.className = "msg " + (ok ? "ok" : "err"); }
function clear() { $("#msg").className = "msg hidden"; }

async function call(method, path, body) {
  const r = await fetch(path, { method, headers: { ...(KEY ? { "X-API-Key": KEY } : {}), ...(body ? { "Content-Type": "application/json" } : {}) }, body: body ? JSON.stringify(body) : undefined });
  let data = {};
  try { data = await r.json(); } catch (e) { data = {}; }
  if (!r.ok) throw new Error(Array.isArray(data.detail) ? data.detail.map((x) => x.msg).join("\n") : String(data.detail || `HTTP ${r.status}`));
  return data;
}
async function text(path) {
  const r = await fetch(path, { headers: KEY ? { "X-API-Key": KEY } : {} });
  if (!r.ok) throw new Error((await r.json()).detail || `HTTP ${r.status}`);
  return r.text();
}
// One change to the open loan: the page then shows it as the service gives it back.
async function change(path, body, said) {
  const buttons = [...document.querySelectorAll("button")];
  buttons.forEach((b) => { b.disabled = true; });
  try {
    clear();
    draw(await call("POST", `/closings/${CUR.id}/${path}`, { version: CUR.version, ...body }));
    if (said) show(said, true);
  } catch (e) { show(e.message); } finally { buttons.forEach((b) => { b.disabled = false; }); }
}
const biz = (c) => c.product === "business_loan";
const officer = () => ME.role !== "authority", decides = () => ME.role !== "officer";
const button = (t, f, plain) => el("button", { text: t, class: plain ? "plain" : null, on: ["click", f] });
const field = (label, input) => { input.setAttribute("aria-label", label); return el("div", { class: "field" }, el("label", { text: label }), input); };
const paper = (title, path) => {                          // a text for the borrower, fetched when it is opened
  const pre = el("pre", { text: "Loading" }), d = el("details", {}, el("summary", { text: title }), pre);
  d.addEventListener("toggle", async () => { if (d.open) try { pre.textContent = await text(path); } catch (e) { pre.textContent = e.message; } });
  return d;
};

async function list() {
  const data = await call("GET", "/closings");
  const row = (a, p, n, s, o, b) => el("tr", {}, el("td", { text: a }), el("td", { text: p === "business_loan" ? "Business loan" : "Home loan" }), el("td", { class: "num", text: money(n) }), el("td", { text: s }), el("td", { text: o }), el("td", {}, b));
  $("#rows").replaceChildren(
    ...data.ready.map((r) => row(r.appraisal, r.product, r.amount, "Sanctioned", "", officer() ? button("Start", async () => { try { clear(); draw(await call("POST", "/closings", { appraisal: r.appraisal })); } catch (e) { show(e.message); } }) : null)),
    ...data.closings.map((c) => row(c.appraisal, c.product, c.amount, cap(words(c.status)) + (c.overdue ? `, ${biz(c) ? "work after the payout" : "mortgage"} overdue` : ""), c.status === "open" ? c.open_conditions : "", button("Open", () => open(c.id), true))));
  $("#none").classList.toggle("hidden", data.ready.length + data.closings.length > 0);
  $("#list").classList.remove("hidden"); $("#rcbox").classList.toggle("hidden", !officer()); $("#closing").classList.add("hidden");
}
async function open(id) { try { clear(); draw(await call("GET", `/closings/${encodeURIComponent(id)}`)); } catch (e) { show(e.message); } }

function drawKfs(c, on) {
  const k = c.kfs[c.kfs.length - 1], out = [];
  if (k) {
    out.push(el("p", { text: `${k.number}. ${k.emi === null ? "" : `EMI Rs ${money(k.emi)}, APR ${k.apr.toFixed(2)}%. `}Issued ${k.issued_on}, valid until ${k.valid_until}. ` + (k.accepted ? `Accepted by the borrower on ${k.accepted.on}.` : "Waiting for the borrower.") }));
    out.push(paper(k.emi === null ? "Read the statement" : "Read the statement and the repayment schedule", `/closings/${c.id}/kfs`));
    if (!k.accepted && on) {
      const ticks = [["explained", `Explained to the borrower in ${k.language}`], ["understood", "The borrower said they understood it"], ["accepted", "The borrower signed and accepts the terms"]]
        .map(([n, t]) => { const i = el("input", { type: "checkbox", id: `t-${n}` }); return [n, i, el("div", {}, i, " ", el("label", { for: `t-${n}`, text: t }))]; });
      out.push(...ticks.map((t) => t[2]), el("div", { class: "row" }, button("Record the acceptance", () => change("kfs-accepted", Object.fromEntries(ticks.map(([n, i]) => [n, i.checked])), "Recorded."))));
    }
  }
  if (on) {
    const rate = el("input", { size: 6, inputmode: "decimal", class: "num" }), lang = el("input", { size: 12 }), rows = Object.entries(c.charge_names).map(([key, name]) => {
      const a = el("input", { size: 9, class: "num", inputmode: "numeric", "aria-label": `${name}, Rs` }), b = el("select", { "aria-label": `${name}: actual or limit` }, el("option", { value: "actual", text: "actual cost" }), el("option", { value: "upper_limit", text: "upper limit" }));
      const was = k?.given[key]; a.value = was ? was.amount : ""; b.value = was ? was.basis : "actual";
      return [key, a, b, el("tr", {}, el("td", { text: name }), el("td", {}, a), el("td", {}, b))];
    });
    rate.value = k ? k.benchmark : ""; lang.value = k ? k.language : "English";
    const form = el("div", {}, el("p", { class: "quiet", text: `${biz(c) ? "Every charge but the stamp duty comes" : "The processing fee and the CERSAI charge come"} from the policy, and GST is added where it applies. Give the rest in rupees, with 0 where there is none.` }),
      el("div", { class: "scroll" }, el("table", {}, el("tbody", {}, ...rows.map((r) => r[3])))),
      el("div", { class: "row" }, field("RBI repo rate today, %", rate), field("Language the borrower understands", lang), button(k ? "Issue a new statement" : "Issue the statement", () => {
        const n = (i) => { const s = i.value.trim().replaceAll(",", ""); if (s === "" || !Number.isFinite(Number(s))) throw new Error("Fill every charge and the repo rate; use 0 where there is none."); return Number(s); };
        try { change("kfs", { benchmark: n(rate), language: lang.value.trim(), charges: Object.fromEntries(rows.map(([key, a, b]) => [key, { amount: n(a), basis: b.value }])) }); } catch (e) { show(e.message); }
      })));
    out.push(k ? el("details", {}, el("summary", { text: "Issue a new statement: the old one, its acceptance and the letter fall away" }), form) : form);
  }
  $("#kfs").replaceChildren(...out);
}

function drawLetter(c, on) {
  const L = c.letter, k = c.kfs[c.kfs.length - 1], out = [];
  if (L) {
    out.push(el("p", { text: `${L.number}, issued ${L.issued_on}. ` + (L.accepted ? `Accepted by the borrower on ${L.accepted.on}.` : "Waiting for the borrower.") }), paper("Read the letter", `/closings/${c.id}/letter`));
    if (!L.accepted && on) out.push(el("div", { class: "row" }, button("The borrower signed the letter", () => change("letter-accepted", {}, "Recorded."))));
  } else if (k?.accepted && on) out.push(el("div", { class: "row" }, button("Issue the sanction letter", () => change("letter", {}))));
  else out.push(el("p", { class: "quiet", text: "The letter follows once the borrower has accepted the Key Facts Statement." }));
  if (!L && c.status === "open" && ME.role !== "officer") {
    const t = el("input", { size: 60, maxlength: 300 });
    out.push(el("div", { class: "row" }, field("Add a condition of your own, before the letter", t), button("Add", () => change("condition", { text: t.value }), true)));
  }
  $("#letter").replaceChildren(...out);
}

function stock(c, x) {
  const s = c.stock || {}, day = el("input", { type: "date" }), figures = [["stock", "Stock, Rs"], ["trade_creditors", "Owed to suppliers, Rs"], ["debtors_within_90_days", "Debtors not older than 90 days, Rs"]]
    .map(([k, label]) => { const i = el("input", { size: 12, class: "num", inputmode: "numeric" }); i.value = s[k] ?? ""; return [k, label, i]; });
  day.value = s.as_at || "";
  return el("div", { class: "row stock" }, field("Statement as at", day), ...figures.map(([, label, i]) => field(label, i)), button(x.met ? "Record a newer statement" : "Record the statement", () => {
    const got = Object.fromEntries(figures.map(([k, , i]) => [k, i.value.trim().replaceAll(",", "")]));
    if (!day.value || Object.values(got).some((v) => !/^\d+$/.test(v))) { show("Give the date and the three amounts in whole rupees; use 0 where there is none."); return; }
    change("stock", { as_at: day.value, ...Object.fromEntries(Object.entries(got).map(([k, v]) => [k, Number(v)])) }, "Recorded.");
  }, Boolean(x.met)));
}

function condition(c, x) {
  const on = officer() && (c.status === "open" || (c.status === "handed_over" && x.stage === "after")), kids = [];
  kids.push(el("div", {}, el("span", { class: "tag " + (x.met ? "good" : "warn"), text: x.met ? "Met" : "Open" }), ` ${x.id}. ${x.text} `, el("span", { class: "quiet", text: [x.rule, x.stage === "after" ? "after payout" : null, x.who === "bank" ? "the bank's own work" : null].filter(Boolean).join(", ") })));
  const due = c.after.find((a) => a.id === x.id);
  if (due && c.status === "handed_over") kids.push(el("div", { class: "quiet", text: due.due ? `Due by ${due.due}${due.overdue ? ": overdue" : ""}` : "Give the date of the sale deed or possession to see when this is due" }));
  if (x.met) kids.push(el("div", { class: "quiet", text: `${x.met.on}, ${x.met.by}: ${x.met.evidence}` }));
  const m = !x.met && c.matches.find((m) => m.condition === x.id);
  if (m) { const p = c.papers.find((p) => p.id === m.paper); kids.push(el("div", { class: "quiet", text: `The assistant suggests ${p.id}, "${p.text}". Look at the paper before you mark it met.` })); }
  if (x.key === "stock_statement") {                       // figures, not words: the service works out the drawing power from them
    if (on && c.letter) kids.push(stock(c, x));
  } else if (on && (c.letter || x.stage === "after")) {
    const t = el("input", { size: 50, maxlength: 300 });
    kids.push(x.met ? (c.status === "open" ? el("div", { class: "row" }, field("Why it is open again", t), button("Open again", () => change("open-again", { condition: x.id, reason: t.value }), true)) : null)
      : el("div", { class: "row" }, field("What you saw: the paper, its date or number", t), button("Mark met", () => change("met", { condition: x.id, evidence: t.value }))));
  }
  return el("div", { class: "todo" }, ...kids.filter(Boolean));
}

function draw(c) {
  CUR = c;
  const on = officer() && c.status === "open";
  $("#list").classList.add("hidden"); $("#rcbox").classList.add("hidden"); $("#closing").classList.remove("hidden");
  $("#title").textContent = `${biz(c) ? "Business" : "Home"} loan ${c.appraisal}: ${words(c.status)}`;
  $("#draftrules").classList.toggle("hidden", !c.draft_policy);
  const n = (a, b) => el("div", {}, el("dt", { text: a }), el("dd", { text: b })), k = c.kfs[c.kfs.length - 1], t = c.terms;
  $("#numbers").replaceChildren(n("Sanctioned", `Rs ${money(t.amount)}`),
    ...(biz(c) ? [...(t.term_loan ? [n("Term loan", `Rs ${money(t.term_loan)}`)] : []), ...(t.cash_credit ? [n("Cash credit limit", `Rs ${money(t.cash_credit)}`)] : [])] : []),
    ...(t.tenure_months ? [n("Term", `${t.tenure_months} months`)] : []), n("Rate", biz(c) ? `Repo rate + ${t.spread}%` : `${t.rate_pa}%`), ...(c.stock ? [n("Drawing power", `Rs ${money(c.stock.drawing_power)}`)] : []), ...(k && k.apr !== null ? [n("APR", `${k.apr.toFixed(2)}%`)] : []), ...(c.pay_by ? [n("Pay out by", c.pay_by)] : []));
  const h = c.handover;
  $("#gatehead").textContent = h ? `Handed over on ${h.on}` : c.status !== "open" ? cap(words(c.status)) : c.blocks.length ? `Payout is shut: ${c.blocks.length} point${c.blocks.length > 1 ? "s" : ""} open` : "Nothing is open: this loan can be released";
  $("#blocks").replaceChildren(...(h ? [`${h.number}: Rs ${money(h.amount)}, released by ${h.by}. This is a mock loan system: no money moved.`,
    ...(h.parts || []).map((p) => (p.what === "term_loan" ? `Term loan of Rs ${money(p.amount)}, paid to ${p.to}` : `Cash credit limit of Rs ${money(p.amount)}, ${p.to}; may be used now: Rs ${money(p.may_use_now)}`))] : c.blocks).map((b) => el("li", { text: b })));
  $("#release").replaceChildren(...(c.status === "open" && decides() ? [el("div", { class: "row" }, button("Release this loan", () => change("handover", {}, "Released to the mock loan system.")))] : c.status === "open" && !c.blocks.length ? [el("p", { class: "quiet", text: "The authority, or another person who did not work on it, releases it." })] : []));
  drawKfs(c, on); drawLetter(c, on);
  const deed = el("input", { type: "date" }); deed.value = c.deed_on || "";
  $("#conds").replaceChildren(...c.conditions.map((x) => condition(c, x)), ...(officer() && !biz(c) && c.status !== "cancelled" ? [el("div", { class: "row" }, field("Date of the sale deed or possession, whichever is earlier", deed), button("Save the date", () => (deed.value ? change("deed", { on: deed.value }) : show("Choose the date first.")), true))] : []));
  $("#askbox").classList.toggle("hidden", !on || !c.letter);
  if (on && c.letter) {
    const p = el("input", { size: 50, maxlength: 300 }), last = c.runs[c.runs.length - 1];
    $("#ask").replaceChildren(el("div", { class: "row" }, field("A paper the customer gave you", p), button("Add to the list", () => change("paper", { text: p.value }), true)),
      el("ul", {}, ...c.papers.map((p) => el("li", { text: `${p.id}. ${p.text} (${p.on})` }))),
      ...(c.agent_on ? [el("div", { class: "row" }, button("Let the assistant match the papers and word the requests", () => change("agent", {})))] : []),
      ...(last ? [el("p", { class: "quiet", text: last.stop === "submitted" ? `The assistant: ${last.summary}` : `The assistant stopped (${words(last.stop)}): the draft uses the conditions' own words.` })] : []),
      ...(c.draft ? [el("p", { class: "quiet", text: "A draft for you to check and send yourself:" }), el("pre", { text: c.draft })] : []));
  }
  $("#events").textContent = c.events.map((e) => `${e.at}  ${e.by}: ${e.what}${e.condition ? " " + e.condition : ""}${e.number ? " " + e.number : ""}${e.stop ? " (" + words(e.stop) + ")" : ""}`).join("\n");
}

$("#go").addEventListener("click", async () => {
  KEY = $("#key").value.trim(); $("#key").value = "";
  try { ME = await call("GET", "/me"); await list(); $("#signin").classList.add("hidden"); clear(); } catch (e) { KEY = ""; show(e.message); }
});
$("#back").addEventListener("click", () => { clear(); list().catch((e) => show(e.message)); });
$("#rcgo").addEventListener("click", async () => {
  try {
    clear();
    const f = $("#rcfile").files[0];
    if (!f || !$("#paid").value) throw new Error("Choose the PDF and give the date of payout.");
    const data = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result.split(",", 2)[1]); r.onerror = no; r.readAsDataURL(f); });
    const got = await call("POST", "/rc/check", { data, chassis: $("#chassis").value, engine: $("#engine").value, disbursed_on: $("#paid").value });
    $("#rcout").replaceChildren(...got.findings.map((x) => el("div", { class: "todo" }, el("span", { class: "tag " + (x.ok ? "good" : x.ok === false ? "bad" : "warn"), text: x.ok ? "Fine" : x.ok === false ? "Wrong" : "Look" }), " " + x.text)), el("p", { class: "quiet", text: got.note }));
  } catch (e) { $("#rcout").replaceChildren(); show(e.message); }
});
