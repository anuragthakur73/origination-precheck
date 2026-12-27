// The officer's case page (ADR-034). Talks only to this service, with the key in a header; the key lives in a variable. Everything the service
// returns goes on the page as text, never as HTML.
"use strict";
const $ = (s) => document.querySelector(s);
let KEY = "", CUR = null, OPT = null, OPEN = new Set();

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
// One change to the open case: the page then shows the case as the service gives it back.
async function change(path, body, said, method = "POST") {
  const buttons = [...document.querySelectorAll("button")];
  buttons.forEach((b) => { b.disabled = true; });
  try {
    clear();
    const at = `/cases/${CUR.id}${path}`;
    draw(await (method === "DELETE" ? call("DELETE", `${at}?version=${CUR.version}`) : call("POST", at, { version: CUR.version, ...body })));
    if (said) show(said, true);
  } catch (e) { show(e.message); } finally { buttons.forEach((b) => { b.disabled = false; }); }
}

async function list() {
  const data = await call("GET", "/cases");
  const body = $("#rows");
  body.replaceChildren(...data.cases.map((c) => el("tr", {}, el("td", { text: c.id }), el("td", { text: cap(words(c.product)) }), el("td", { text: cap(words(c.status)) }), el("td", { text: c.documents }),
    el("td", {}, el("button", { class: "plain", text: "Open", on: ["click", () => open(c.id)] })))));
  $("#list").classList.remove("hidden"); $("#case").classList.add("hidden");
}
async function open(id) { try { clear(); OPEN = new Set(); draw(await call("GET", `/cases/${encodeURIComponent(id)}`)); } catch (e) { show(e.message); } }

// ---------------------------------------------------------------- one value, to read and to change
const LINES = new Set(["income", "expenses", "liabilities", "assets", "added", "deducted", "other_income"]);
const DATES = new Set(["date_of_joining", "filed_on", "report_date", "year_ended", "previous_year_ended", "liability_from", "valid_from", "issued_on", "incorporated_on", "commenced_on", "registered_on"]);
const WORDS = new Set(["employer", "pay_month", "assessment_year", "itr_form", "period_from", "period_to", "valuer", "property_type", "advocate", "opinion", "certified_by", "unit", "constitution",
  "registration_type", "enterprise_type", "classification_year", "major_activity", "valid_to"]);

function editor(f, v) {                                   // -> [element, () => the value typed]
  if (LINES.has(f)) return lineEditor(v);
  if (f === "documents_to_deposit") {
    const t = el("textarea", { rows: 3, cols: 44, "aria-label": words(f) }); t.value = (v || []).join("\n");
    return [t, () => t.value.split("\n").map((x) => x.trim()).filter(Boolean)];
  }
  const text = WORDS.has(f), date = DATES.has(f) && (!v || /^\d{4}-\d\d-\d\d$/.test(v));
  const i = el("input", { type: date ? "date" : "text", size: text && String(v || "").length > 24 ? 40 : 18, class: text || date ? null : "num", "aria-label": words(f), inputmode: text || date ? null : "numeric" });
  i.value = v ?? "";
  return [i, () => { const s = i.value.trim(); if (!s) return null; if (text || date) return s; const n = Number(s.replaceAll(",", "")); if (!Number.isFinite(n)) throw new Error(`${words(f)}: give a number`); return n; }];
}
function lineEditor(rows) {
  const body = el("tbody"), all = [], prev = (rows || []).some((r) => r && "previous" in r);
  const line = (r) => {
    const a = el("input", { size: 30, "aria-label": "words of the line" }), b = el("input", { size: 11, class: "num", "aria-label": "amount" }), c = el("input", { size: 11, class: "num", "aria-label": "previous year" });
    a.value = r?.label ?? ""; b.value = r?.amount ?? ""; c.value = r?.previous ?? "";
    all.push([a, b, c]); body.append(el("tr", {}, el("td", {}, a), el("td", {}, b), prev ? el("td", {}, c) : null));
  };
  (rows || [null]).forEach(line);
  const num = (x) => { const s = x.value.replaceAll(",", "").trim(); if (!s) return null; if (!Number.isInteger(Number(s))) throw new Error("amounts are whole rupees"); return Number(s); };
  return [el("div", { class: "scroll" }, el("table", {}, body), el("button", { type: "button", class: "plain", text: "Add a line", on: ["click", () => line(null)] })),
    () => all.filter(([a]) => a.value.trim()).map(([a, b, c]) => ({ label: a.value.trim(), amount: num(b), ...(prev ? { previous: num(c) } : {}) }))];
}
function shown(f, v) {
  if (v === null || v === undefined) return el("span", { class: "quiet", text: "not on the document" });
  if (LINES.has(f)) return el("div", { class: "scroll" }, el("table", {}, el("tbody", {}, ...v.filter(Boolean).map((r) => el("tr", {}, el("td", { text: r.label }), el("td", { class: "num", text: money(r.amount) }), "previous" in r ? el("td", { class: "num", text: r.previous === null ? "" : money(r.previous) }) : null)))));
  if (Array.isArray(v)) return el("div", {}, ...v.map((x) => el("div", { text: x })));
  return el("span", { text: typeof v === "number" ? money(v) : v });
}
function statement(g) {
  if (!g) return el("p", { class: "quiet", text: "No transactions were read." });
  if (!g.ready) return el("p", { class: "tag bad", text: `No figure can be taken from it: ${g.problems.join("; ")}` });
  const months = (o) => Object.entries(o).map(([m, v]) => `${m}: Rs ${money(v)}`).join("; ");
  return el("div", {}, el("p", { text: `${g.transactions} transactions, every balance checked. Salary credits: ${months(g.salary_credits) || "none"}.` }),
    el("p", { text: `EMIs: ${g.emi_debits.map((e) => `${e.narration || "one"} Rs ${money(e.monthly)}, ${e.months.length} months`).join("; ") || "none"}. Returned payments: ${g.bounces.length || "none"}.` }));
}

// ---------------------------------------------------------------- a document: its page beside its fields
function pageOf(d) {
  const box = el("div"), img = el("img", { alt: `${d.id}, page 1` }), at = el("span", { class: "quiet" });
  let n = 1;
  const load = async () => {
    const r = await fetch(`/cases/${CUR.id}/documents/${d.id}/page?page=${n}`, { headers: KEY ? { "X-API-Key": KEY } : {} });
    if (!r.ok) { box.replaceChildren(el("p", { class: "quiet", text: "The page is no longer kept." })); return; }
    const reader = new FileReader();
    reader.onload = () => { img.src = reader.result; img.alt = `${d.id}, page ${n}`; at.textContent = `Page ${n} of ${d.pages}`; };
    reader.readAsDataURL(await r.blob());
  };
  const go = (k) => () => { n = Math.min(d.pages, Math.max(1, n + k)); load().catch((e) => show(e.message)); };
  box.append(el("div", { class: "row" }, el("button", { class: "plain", text: "Previous", on: ["click", go(-1)] }), el("button", { class: "plain", text: "Next", on: ["click", go(1)] }), at), img);
  load().catch((e) => show(e.message));
  return box;
}
function docCard(d) {
  const editable = CUR.status === "open", ask = CUR.todo.find((t) => t.kind === "confirm" && t.document === d.id), inputs = {};
  const fields = Object.keys(d.values).concat(d.kind === "bank_statement" ? ["rows"] : []);
  const table = el("tbody", {}, ...fields.map((f) => {
    const by = d.by[f], v = by && by !== "checks" && f in d.confirmed ? d.confirmed[f] : d.values[f], open_ = editable && ask && f in ask.fields;
    let what;
    if (f === "rows") {
      if (open_ && d.figures?.ready) { const c = el("input", { type: "checkbox", id: `${d.id}-rows` }); inputs.rows = () => (c.checked ? true : null); what = el("div", {}, statement(d.figures), c, el("label", { for: `${d.id}-rows`, text: " I compared the transactions with the pages" })); } else what = statement(d.figures);
    } else if (open_) { const [e, get] = editor(f, v); inputs[f] = get; what = e; } else what = shown(f, v);
    const two = d.readers.map((r) => r.values[f]).filter((x) => x !== undefined && x !== null);
    const why = by ? (by === "checks" ? el("span", { class: "tag good", text: "accepted by checks" }) : el("span", { class: "tag", text: `confirmed by ${by}` })) : el("div", {}, el("span", { class: "quiet", text: d.why[f] || "" }),
      two.length > 1 && !LINES.has(f) && f !== "rows" ? el("div", { class: "quiet", text: `The readings: ${two.join(" and ")}` }) : null);
    return el("tr", {}, el("td", { text: cap(words(f === "rows" ? "transactions" : f)) }), el("td", {}, what), el("td", {}, why));
  }));
  const right = el("div", {}, ...d.notes.map((n) => el("p", { class: "tag warn", text: words(n) })), el("div", { class: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, el("th", { text: "Field" }), el("th", { text: "Value" }), el("th", { text: "Who confirms it" }))), table)));
  const buttons = el("div", { class: "row" });
  if (ask) buttons.append(el("button", { text: "Confirm these fields", on: ["click", () => {
    try {
      const out = {};
      for (const [f, get] of Object.entries(inputs)) { const v = get(); if (f === "rows" && v === null) continue; out[f] = v; }
      change(`/documents/${d.id}/confirm`, { fields: out }, "Confirmed.");
    } catch (e) { show(e.message); }
  }] }));
  if (editable) {
    const kind = el("select", { "aria-label": "Kind of document" }, el("option", { value: "", text: "This is a different document…" }), ...Object.entries(OPT.kinds).filter(([k]) => k !== d.kind).map(([k, v]) => el("option", { value: k, text: cap(v) })));
    kind.addEventListener("change", () => { if (kind.value) change(`/documents/${d.id}/kind`, { kind: kind.value }, "Read as that kind. You confirm every field of it."); });
    buttons.append(kind, el("button", { class: "plain", text: "Read it again", on: ["click", () => change(`/documents/${d.id}/read-again`, {}, "Read again.")] }), el("button", { class: "plain", text: "Discard", on: ["click", () => change(`/documents/${d.id}`, {}, `${d.id} discarded.`, "DELETE")] }));
  }
  right.append(buttons);
  const body = el("div", { class: "doc" }), by = Object.values(d.by), n = by.filter((x) => x === "checks").length;
  const left = ask ? Object.keys(ask.fields).length : 0;
  const tag = d.kind === null ? el("span", { class: "tag bad", text: "say what this is" }) : left ? el("span", { class: "tag warn", text: `${left} for you` }) : el("span", { class: "tag good", text: `${n} by checks, ${by.length - n} by an officer` });
  const box = el("details", { id: d.id }, el("summary", {}, `${d.id} · ${cap(d.name || "kind not known")} · ${d.pages} page${d.pages > 1 ? "s" : ""} `, tag), body);
  const fill = () => { if (box.open && !body.childNodes.length) body.append(pageOf(d), right); if (box.open) OPEN.add(d.id); else OPEN.delete(d.id); };
  box.addEventListener("toggle", fill);
  if (OPEN.has(d.id)) box.open = true;
  return box;
}

// ---------------------------------------------------------------- what is left for the officer
function reasonRow(label, button, act) {
  const i = el("input", { maxlength: 300, size: 60, "aria-label": label, placeholder: label });
  return el("div", { class: "row" }, i, el("button", { text: button, on: ["click", () => act(i.value.trim())] }));
}
function task(t) {
  const box = el("div", { class: "todo" }, el("div", { text: cap(t.text) })), p = t.proposed;
  if (t.kind === "confirm" || t.kind === "document_kind") box.append(el("button", { class: "plain", text: `Open ${t.document}`, on: ["click", () => { const d = $(`#${t.document}`); d.open = true; d.scrollIntoView({ behavior: "smooth" }); }] }));
  if (t.kind === "check") {
    if (p?.note) box.append(el("p", { class: "quiet", text: `The assistant suggests: ${p.note}` }));
    if (p?.question) box.append(el("p", { class: "quiet", text: `The assistant asks: ${p.question}` }));
    box.append(reasonRow("What you found, and why the case can go on (10 characters or more)", "Clear it", (reason) => change("/checks", { code: t.code, reason }, "Cleared, with your reason on record.")));
  }
  if (t.kind === "suggestion") {
    box.prepend(el("div", { class: "quiet", text: "The completeness agent asks (it can be wrong)" }));
    box.append(el("p", { class: "quiet", text: `Why it asks: ${t.why}` }), t.before ? el("p", { class: "quiet", text: `Answered earlier on the same place, by ${t.before}` }) : "",
      el("p", { class: "quiet", text: "If a figure is wrong, correct it in the form below and save. If the file is right as it stands, say why." }),
      reasonRow("Why the file is right as it stands (10 characters or more)", "Keep it as it is", (reason) => change("/suggestions", { id: t.id, reason }, "Kept, with your reason on record.")));
  }
  if (t.kind === "head") {
    if (p?.head) box.append(el("p", { class: "quiet", text: `The assistant suggests ${words(p.head)}: ${p.why}` }));
    const s = el("select", { "aria-label": "Head" }, ...t.heads.map((h) => el("option", { value: h, text: cap(words(h)) })));
    if (p?.head) s.value = p.head;
    box.append(el("div", { class: "row" }, s, el("button", { text: "Put it there", on: ["click", () => change("/heads", { line: t.line, head: s.value }, "Saved.")] })));
  }
  if (t.kind === "bureau" && t.loans) {
    const picks = t.loans.map((a) => {
      const s = el("select", { "aria-label": `Loan ${a.ref}` }, el("option", { value: "", text: "Count its EMI" }), ...Object.entries(OPT.leave_out).map(([k, v]) => el("option", { value: k, text: `Leave out: ${v}` })));
      const e = el("input", { size: 9, class: "num", "aria-label": "EMI" }); e.value = a.emi ?? "";
      return [a, s, e];
    });
    box.append(el("div", { class: "scroll" }, el("table", {}, el("tbody", {}, ...picks.map(([a, s, e]) => el("tr", {}, el("td", { text: `${cap(words(a.kind))} (${a.ref}), outstanding Rs ${money(a.outstanding)}` }), el("td", {}, "EMI Rs ", e), el("td", {}, s)))))),
      el("button", { text: "Save the decisions", on: ["click", () => change("/loans", { decisions: picks.map(([a, s, e]) => ({ ref: a.ref, leave_out: s.value || null, emi: s.value || !e.value ? null : Number(e.value) })) }, "Saved.")] }));
  } else if (t.kind === "bureau") {
    const s = el("select", { "aria-label": "Mock report" }, el("option", { value: "", text: "Any mock report" }), ...OPT.reports.map((r) => el("option", { value: r, text: words(r) })));
    box.append(el("div", { class: "row" }, s, el("button", { text: "Pull the report", on: ["click", () => change("/bureau", { report: s.value || null })] })));
  }
  if (t.kind === "agent") box.append(el("button", { class: "plain", text: "Try it again", on: ["click", () => change("/try-agent", {})] }), reasonRow("Why the case goes on without the assistant", "Go on without it", (reason) => change("/go-on", { reason, without_agent: true })));
  return box;
}

// ---------------------------------------------------------------- the application form
const BOOL = new Set(["pension_earning", "second_itr_obtainable", "approved_plan_oc", "under_construction", "colony_authorised", "own_title_with_land_share", "independent_access", "existing_house_on_land", "bureau_consent", "defaulter_search"]);
const LABEL = { "loan.amount": "Loan amount, Rs", "loan.tenure_months": "Tenure, months", "loan.rate_pa": "Interest rate, % a year", "applicant.type": "Applicant works as", "applicant.total_experience_years": "Work experience, years",
  "property.type": "Property type", "property.under_construction": "Still under construction", "property.cost": "Property cost, Rs", "property.stamp_duty_registration": "Stamp duty and registration, Rs", "property.approved_plan_oc": "Approved plan and occupancy certificate" };
let FORM = [];
function entry(path, label, value) {
  const leaf = path.split(".").pop(), id = `f-${path.replace(/[^a-z_]/gi, "-")}`;
  const lists = { "loan.purpose": OPT.purpose, "applicant.type": OPT.type, "applicant.constitution": OPT.constitution, "property.type": OPT.property_type, bureau_case: OPT.reports, borrower: ["sole_proprietor", "partnership_firm", "llp", "company"], "property.land_charge": ["none", "demo_bank", "other_lender"] };
  let i, get;
  if (path.startsWith("doc:")) { i = el("input", { type: "checkbox", id }); i.checked = !!value; get = () => i.checked; }
  else if (lists[path] || BOOL.has(leaf)) {
    i = el("select", { id }, el("option", { value: "", text: "" }), ...(lists[path] ? lists[path].map((x) => el("option", { value: x, text: cap(words(x)) })) : [el("option", { value: "true", text: "Yes" }), el("option", { value: "false", text: "No" })]));
    i.value = value === undefined || value === null ? "" : String(value);
    get = () => (i.value === "" ? null : lists[path] ? i.value : i.value === "true");
  } else {
    i = el("input", { id, class: "num", inputmode: "decimal", size: 16 }); i.value = value ?? "";
    get = () => { const s = i.value.replaceAll(",", "").trim(); if (!s) return null; const n = Number(s); if (!Number.isFinite(n)) throw new Error(`${label}: give a number`); return n; };
  }
  FORM.push([path, get, value]);
  label = LABEL[path] || label;
  return path.startsWith("doc:") ? el("div", { class: "field" }, el("span", {}, i, el("label", { for: id, text: ` Seen: ${label}` }))) : el("div", { class: "field" }, el("label", { for: id, text: label }), i);
}
function form() {
  FORM = [];
  const c = CUR, out = [], has = new Set(), put = (p, l, v) => { if (!has.has(p)) { has.add(p); out.push(entry(p, l, v)); } };
  if (c.product === "home_loan") {
    for (const part of ["loan", "applicant", "property"]) for (const [k, v] of Object.entries(c.typed[part] || {})) put(`${part}.${k}`, LABEL[`${part}.${k}`] || cap(words(k)), v);
    put("bureau_consent", "Customer agreed to a credit bureau check", c.facts.bureau_consent);
    if (!c.facts.bureau_case && OPT.reports.length && !c.events.some((e) => e.what === "bureau report pulled")) put("bureau_case", "Mock bureau report to use (demo only)", null);
    for (const code of c.typed.documents || []) put(`doc:${code}`, words(code), true);
    for (const t of c.todo) if (t.kind === "fact" && t.field !== "bureau_consent" && t.field !== "property") put(t.field.replace("applicants[0]", "applicant"), t.text, null);
    put("property.type", LABEL["property.type"], null);
  } else {
    put("borrower", "Kind of borrower", c.typed.borrower); put("term_loan", "Term loan asked for, Rs", c.typed.term_loan); put("cash_credit", "Cash credit limit asked for, Rs", c.typed.cash_credit);
    if (c.typed.term_loan) { put("term_months", "Term loan: months to repay it", c.typed.term_months); put("asset_cost", "Term loan: cost of the machinery with taxes, Rs", c.typed.asset_cost); }
    const s = c.facts.repayment_schedule || {}, b = c.facts.credit_bureau || {};
    if (c.typed.term_loan) { put("repayment_schedule.principal", "New loan: principal due in the first year, Rs", s.principal); put("repayment_schedule.interest", "New loan: interest in the first year, Rs", s.interest); }
    put("credit_bureau.score", "Owner's credit score (leave empty if no history)", b.score);
    put("credit_bureau.npa_bool", "Borrower or a guarantor is an NPA (1 yes, 0 no)", b.npa === undefined ? null : Number(b.npa));
    put("defaulter_search", "Someone is on a wilful defaulter list", c.facts.defaulter_search); put("debtors_within_90_days", "Debtors not older than 90 days, Rs", c.facts.debtors_within_90_days);
  }
  $("#form").replaceChildren(...out);
}
function typed() {
  const out = {}, codes = [], v = Object.fromEntries(FORM.map(([p, get, was]) => [p, [get(), was]]));
  if (CUR.product === "home_loan") {
    for (const [p, [x]] of Object.entries(v)) {
      if (p.startsWith("doc:")) { if (x) codes.push(p.slice(4)); } else if (p === "bureau_consent" || p === "bureau_case") { if (x !== null) out[p] = x; } else if (x !== null) { const [a, b] = p.split("."); (out[a] ??= {})[b] = x; }
    }
    return { ...out, documents: codes };
  }
  for (const k of ["borrower", "term_loan", "cash_credit", "term_months", "asset_cost", "defaulter_search", "debtors_within_90_days"]) if (v[k]?.[0] !== null && v[k] !== undefined) out[k] = v[k][0];
  const s = [v["repayment_schedule.principal"]?.[0], v["repayment_schedule.interest"]?.[0]];
  if (s[0] != null && s[1] != null) out.repayment_schedule = { principal: s[0], interest: s[1] };
  const score = v["credit_bureau.score"][0], npa = v["credit_bureau.npa_bool"][0];
  if (npa !== null) out.credit_bureau = score === null ? { no_history: true, npa: !!npa } : { score, npa: !!npa };
  return out;
}

function draw(c) {
  CUR = c;
  const opened = c.status === "open";
  $("#list").classList.add("hidden"); $("#case").classList.remove("hidden");
  $("#title").textContent = `${cap(words(c.product))} · ${c.id}`;
  $("#status").textContent = c.status === "with_authority" ? `With the sanctioning authority, ${c.appraisal}` : cap(words(c.status));
  $("#sample").classList.toggle("hidden", !c.sample);
  const n = (a, b) => el("div", {}, el("dt", { text: a }), el("dd", { text: b }));
  $("#numbers").replaceChildren(n("Fields read", c.tally.fields), n("Accepted by checks", c.tally.by_checks), n("Confirmed by an officer", c.tally.by_officer), n("Left for you", opened ? c.todo.length : 0));
  const now = c.todo.filter((t) => t.kind !== "fact"), facts = c.todo.length - now.length;
  $("#todohead").textContent = c.todo.length ? "For you to settle" : opened ? "Nothing left to settle" : "Nothing left for you here";
  $("#todo").replaceChildren(...now.map(task), ...(facts ? [el("div", { class: "todo", text: `Fill ${facts} more field${facts > 1 ? "s" : ""} in the application form below` })] : []));
  for (const s of ["#uploadbox", "#formbox", "#onbox"]) $(s).classList.toggle("hidden", !opened);
  $("#onbox").classList.toggle("hidden", !opened || !c.todo.length);
  $("#backbox").classList.toggle("hidden", c.status !== "with_authority");
  $("#letterbox").classList.toggle("hidden", !c.letter); $("#letter").textContent = c.letter || "";
  form();
  $("#docs").replaceChildren(...(c.documents.length ? c.documents.map(docCard) : [el("p", { class: "quiet", text: "No documents yet." })]));
  $("#events").textContent = c.events.map((e) => `${e.at}  ${e.by}: ${e.what}${e.document ? " " + e.document : ""}${e.stop ? " (" + words(e.stop) + ")" : ""}`).join("\n");
}

$("#go").addEventListener("click", async () => {
  KEY = $("#key").value.trim(); $("#key").value = "";
  try { OPT = await call("GET", "/case/ui/options"); await list(); $("#signin").classList.add("hidden"); clear(); } catch (e) { KEY = ""; show(e.message); }
});
$("#new").addEventListener("click", async () => { try { clear(); draw(await call("POST", "/cases", { product: $("#product").value, as_on: $("#ason").value || null })); } catch (e) { show(e.message); } });
$("#back").addEventListener("click", () => { clear(); list().catch((e) => show(e.message)); });
$("#upload").addEventListener("click", async () => {
  const files = [...$("#files").files], password = $("#password").value || null;
  if (!files.length) { show("Choose one or more PDFs first."); return; }
  const read = (f) => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result.split(",", 2)[1]); r.onerror = no; r.readAsDataURL(f); });
  const data = await Promise.all(files.map(read));
  $("#files").value = ""; $("#password").value = "";
  await change("/files", { files: data.map((d) => ({ data: d, password })) });
});
$("#save").addEventListener("click", () => { try { change("/facts", { typed: typed() }, "Saved."); } catch (e) { show(e.message); } });
$("#sent").addEventListener("click", () => change("/letter-sent", {}, "Noted."));
$("#on").addEventListener("click", () => change("/go-on", { reason: $("#onreason").value.trim() }));
$("#reopen").addEventListener("click", () => change("/reopen", { reason: $("#backreason").value.trim() }, "Reopened. Its appraisal is withdrawn."));
