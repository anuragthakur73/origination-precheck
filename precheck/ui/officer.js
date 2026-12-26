// The officer page's script (Week 18 S1, ADR-019). Talks only to this service, with the officer's key in the
// X-API-Key header. The key lives in a variable: never stored, never in a URL. Everything the service returns is put on
// the page as text (textContent), never as HTML; the report alone is HTML, shown in a sandboxed frame with no scripts.
"use strict";
const $ = (s) => document.querySelector(s);
let KEY = null, ME = null, APP = null, RUN = null, QUESTIONS = [], EXAMPLES = [], dirty = false;

const PRODUCT = { home_loan: "Home loan", vehicle_loan: "Car loan", lap: "Loan against property" };
const STATE = { draft: "Draft", documents_pending: "Documents pending", ready_for_precheck: "Ready for the pre-check",
  checked: "Checked", ready_to_submit: "Ready to submit", closed: "Closed" };
const EDITABLE = new Set(["draft", "documents_pending", "ready_for_precheck"]);
// The main figures an officer changes, by product; a figure shows when the file has that part.
const FIGS = [
  ["loan.amount", "Loan amount (Rs)", "int"], ["loan.tenure_months", "Tenure (months)", "int"],
  ["loan.rate_pa", "Interest rate (% a year)", "float"],
  ["applicants.0.age", "Main applicant's age (years)", "int"],
  ["applicants.0.net_monthly_income", "Net monthly income (Rs)", "int"],
  ["applicants.0.annual_income_itr", "Annual income in latest ITR (Rs)", "int"],
  ["applicants.0.previous_itr_income", "Annual income in the previous year's ITR (Rs)", "int", ["home_loan"]],
  ["applicants.0.third_itr_income", "Annual income in the third year's ITR (Rs)", "int", ["home_loan"]],
  ["applicants.0.existing_emis", "Existing EMIs, total (Rs a month)", "int"],
  ["applicants.0.credit_score", "Credit score (-1 = no history)", "int"],
  ["property.cost", "Property cost (Rs)", "int", ["home_loan", "lap"]],
  ["property.market_value", "Valuer's market value (Rs)", "int", ["home_loan", "lap"]],
  ["vehicle.ex_showroom", "Ex-showroom price (Rs)", "int", ["vehicle_loan"]],
];

function show(text, ok = false) {
  const m = $("#msg");
  m.textContent = text;
  m.className = "msg " + (ok ? "ok" : "err");
  if (!ok) m.scrollIntoView({ block: "nearest" });
}
function clearMsg() { $("#msg").className = "msg hidden"; $("#msg").textContent = ""; }

function detail(body, status) {
  if (body && typeof body === "object" && "detail" in body) {
    const d = body.detail;
    if (Array.isArray(d)) return d.map((x) => `${(x.loc || []).slice(1).join(".")}: ${x.msg}`).join("\n");
    return String(d);
  }
  return `HTTP ${status}`;
}

async function api(method, path, body, asText = false) {
  const headers = { "X-API-Key": KEY };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const r = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer" });
  if (asText && r.ok) return await r.text();
  let out = null;
  try { out = await r.json(); } catch { out = null; }
  if (r.status === 401) { signOut(); throw new Error("Your key was not accepted. Sign in again."); }
  if (!r.ok) {
    const e = new Error(`${r.status}: ${detail(out, r.status)}`);
    e.status = r.status;
    throw e;
  }
  return out;
}

// ------------------------------------------------------------------ paths in the loan file ("applicants.0.age")
function getPath(o, path) {
  for (const k of path.split(".")) { if (o == null) return undefined; o = o[/^\d+$/.test(k) ? Number(k) : k]; }
  return o;
}
function setPath(o, path, v) {
  const ks = path.split(".");
  for (const k of ks.slice(0, -1)) o = o[/^\d+$/.test(k) ? Number(k) : k];
  const last = ks[ks.length - 1];
  if (v === undefined) delete o[last]; else o[last] = v;
}
function hasParent(o, path) { return getPath(o, path.split(".").slice(0, -1).join(".")) != null; }

// ------------------------------------------------------------------ sign in
async function signIn() {
  clearMsg();
  KEY = $("#key").value.trim();
  $("#key").value = "";
  if (!KEY) { show("Type your API key."); return; }
  try {
    ME = await api("GET", "/me");
    EXAMPLES = (await api("GET", "/ui/examples")).examples;
  } catch (e) { KEY = null; show(e.message); return; }
  $("#who").textContent = `Signed in as ${ME.user} (${ME.role || "no role"}). Every change you make is recorded under this name.`;
  $("#signin").classList.add("hidden");
  $("#main").classList.remove("hidden");
  fillExamples($("#new-example"), $("#new-product").value, true);
  await listApps();
}
function signOut() {
  KEY = ME = APP = RUN = null;
  $("#main").classList.add("hidden");
  $("#app").classList.add("hidden");
  $("#signin").classList.remove("hidden");
  $("#report").srcdoc = "";
  $("#pdf-out").replaceChildren();
  $("#pdf-password").value = "";
}

function fillExamples(sel, product, withEmpty) {
  sel.replaceChildren();
  if (withEmpty) sel.append(new Option("An empty file", ""));
  for (const x of EXAMPLES.filter((e) => e.product === product))
    sel.append(new Option(`${x.id} · ${x.title}${x.notes ? " (with notes)" : ""}`, x.id));
  if (sel.id === "new-example") pickExampleDate();
}
function pickExampleDate() {
  const x = EXAMPLES.find((e) => e.id === $("#new-example").value);
  $("#new-ason").value = x ? x.as_on : "2027-01-15";
}

// ------------------------------------------------------------------ the list
async function listApps() {
  const rows = await api("GET", "/applications");
  const tb = $("#apps");
  tb.replaceChildren();
  if (!rows.length) {
    const tr = tb.insertRow(); const td = tr.insertCell(); td.colSpan = 6; td.textContent = "None yet."; return;
  }
  rows.sort((a, b) => String(b.updated_at).localeCompare(String(a.updated_at)));
  for (const a of rows) {
    const tr = tb.insertRow();
    for (const v of [a.application_id, PRODUCT[a.product] || a.product, STATE[a.state] || a.state, a.last_status || "—",
      String(a.updated_at).slice(0, 16).replace("T", " ")]) tr.insertCell().textContent = v;
    const b = document.createElement("button");
    b.className = "quiet"; b.textContent = "Open";
    b.addEventListener("click", () => openApp(a.application_id).catch((e) => show(e.message)));
    tr.insertCell().append(b);
  }
}

async function create() {
  clearMsg();
  const product = $("#new-product").value, gid = $("#new-example").value, as_on = $("#new-ason").value || undefined;
  let a = await api("POST", "/applications", { product, as_on });
  if (gid) {
    const ex = await api("GET", `/ui/examples/${encodeURIComponent(gid)}`);
    a = await api("POST", `/applications/${a.application_id}/state`, { version: a.version, to: "documents_pending" });
    const lf = { ...ex.file, file_id: a.application_id, as_on: as_on || ex.as_on };
    a = await api("PUT", `/applications/${a.application_id}/file`, { version: a.version, loan_file: lf });
  }
  await listApps();
  setApp(a);
  show(`Created ${a.application_id}${gid ? ` from ${gid}` : ""}.`, true);
}

// ------------------------------------------------------------------ one application
async function openApp(id) {
  clearMsg();
  setApp(await api("GET", `/applications/${encodeURIComponent(id)}`));
  if (APP.precheck) await showReport(); else $("#report-wrap").classList.add("hidden");
}

function setApp(a) {
  // another application, or this one sent back (its pre-check is cleared): never leave an old report on screen
  if (!APP || APP.application_id !== a.application_id || !a.precheck) {
    $("#report").srcdoc = "";
    $("#report-wrap").classList.add("hidden");
  }
  APP = a; RUN = null; QUESTIONS = []; dirty = false;
  $("#app").classList.remove("hidden");
  $("#app-title").textContent = `${a.application_id} · ${PRODUCT[a.product] || a.product}`;
  const last = a.precheck ? ` · last pre-check: ${a.precheck.status} (${String(a.precheck.at).slice(0, 16).replace("T", " ")})` : "";
  $("#app-state").textContent = `State: ${STATE[a.state] || a.state} · version ${a.version} · checked as on ${a.loan_file.as_on}${last}`;
  const editable = EDITABLE.has(a.state);
  $("#edit").classList.toggle("hidden", !editable);
  $("#run").disabled = !(editable && a.state !== "closed");
  $("#back").disabled = a.state !== "checked";
  $("#submit").disabled = a.state !== "checked";
  $("#close").disabled = a.state === "closed";
  $("#questions").classList.add("hidden");
  $("#audit-wrap").classList.add("hidden");
  fillExamples($("#load-example"), a.product, false);
  drawFile(a.loan_file);
  drawAgent(a);
  drawChecks(a).catch((e) => show(e.message));
  $("#app").scrollIntoView({ block: "start" });
}

function drawFile(lf) {
  const box = $("#figs");
  box.replaceChildren();
  for (const [path, label, kind, products] of FIGS) {
    if (products && !products.includes(APP.product)) continue;
    const id = "fig-" + path.replaceAll(".", "-");
    const wrap = document.createElement("div");
    const l = document.createElement("label"); l.htmlFor = id; l.textContent = label;
    const i = document.createElement("input"); i.id = id; i.type = "number"; i.step = kind === "float" ? "0.01" : "1";
    i.dataset.path = path; i.dataset.kind = kind;
    const v = getPath(lf, path); i.value = v == null ? "" : String(v);
    i.addEventListener("input", () => { dirty = true; });
    wrap.append(l, i); box.append(wrap);
  }
  $("#notes").value = lf.notes || "";
  $("#json").value = JSON.stringify(lf, null, 2);
}

function buildFile() {
  let lf;
  try { lf = JSON.parse($("#json").value); } catch (e) { throw new Error(`The whole-file JSON is not valid: ${e.message}`); }
  for (const i of document.querySelectorAll("#figs input")) {
    const raw = i.value.trim(), p = i.dataset.path;
    if (!hasParent(lf, p)) { if (raw === "") continue; setPath(lf, p.split(".").slice(0, -1).join("."), {}); }
    setPath(lf, p, raw === "" ? undefined : (i.dataset.kind === "float" ? parseFloat(raw) : parseInt(raw, 10)));
  }
  const notes = $("#notes").value.trim();
  if (notes) lf.notes = notes; else delete lf.notes;
  lf.file_id = APP.application_id; lf.product = APP.product;
  return lf;
}

async function move(to) {
  APP = await api("POST", `/applications/${APP.application_id}/state`, { version: APP.version, to });
}

async function save() {
  const lf = buildFile();
  if (APP.state === "draft") await move("documents_pending");
  APP = await api("PUT", `/applications/${APP.application_id}/file`, { version: APP.version, loan_file: lf });
  setApp(APP);
  await listApps();
  show("File saved.", true);
}

async function runPrecheck() {
  clearMsg();
  if (dirty || $("#json").value !== JSON.stringify(APP.loan_file, null, 2) || ($("#notes").value.trim() || "") !== (APP.loan_file.notes || ""))
    await save();
  if (APP.state === "draft") await move("documents_pending");
  if (APP.state === "documents_pending") await move("ready_for_precheck");
  show("Running the pre-check… (with notes it calls the policy service and can take 20 seconds)", true);
  let r;
  try {
    r = await api("POST", `/applications/${APP.application_id}/precheck`, { version: APP.version });
  } catch (e) {
    await reload();                                   // show the state the service now holds, not the one before
    throw explain(e);
  }
  await afterRun(r);
}

async function reload() {
  try { setApp(await api("GET", `/applications/${APP.application_id}`)); await listApps(); } catch { /* keep the error */ }
}

// A 503 naming 1A means the policy service did not answer: the notes were not masked, so nothing was checked.
function explain(e) {
  if (e.status === 503 && /1A|\/v1\//.test(e.message))
    e.message += "\n\nNo report was made: the officer's notes go through the policy service (1A) for masking first, "
      + "and it did not answer, so the pre-check stopped safely. Try again in a minute. If it repeats, 1A may be "
      + "stopped or restarting: check it with  fly status -a bank-policy-qa  and  fly logs -a bank-policy-qa. "
      + "A file without notes does not need 1A.";
  return e;
}

async function afterRun(r) {
  APP = r.application;
  await listApps();
  if (r.questions && r.questions.length) {
    setApp(APP);
    RUN = r.run; QUESTIONS = r.questions;
    drawQuestions(r.error);
    show("The pre-check is waiting for some facts.", true);
    return;
  }
  setApp(APP);
  await showReport();
  show(`Pre-check done: ${APP.precheck.status}.`, true);
}

function drawQuestions(error) {
  const box = $("#qlist");
  box.replaceChildren();
  if (error) { const p = document.createElement("p"); p.className = "msg err"; p.textContent = error; box.append(p); }
  QUESTIONS.forEach((q, n) => {
    const d = document.createElement("div"); d.className = "q";
    const l = document.createElement("label"); l.htmlFor = `q${n}`; l.textContent = q.label;
    const tag = document.createElement("span"); tag.className = "tag"; tag.textContent = q.rule_id ? ` · needed by ${q.rule_id}` : "";
    l.append(tag);
    let i;
    if (q.type === "choice" || q.type === "yes/no") {
      i = document.createElement("select");
      i.append(new Option("—", ""));
      const opts = q.type === "yes/no" ? [["Yes", "true"], ["No", "false"]] : (q.choices || []).map((c) => [String(c).replaceAll("_", " "), JSON.stringify(c)]);
      for (const [t, v] of opts) i.append(new Option(t, v));
    } else {
      i = document.createElement("input");
      i.type = q.type === "text" ? "text" : "number";
      if (q.type === "number") i.step = "0.01";
    }
    i.id = `q${n}`;
    const nl = document.createElement("label");
    const cb = document.createElement("input"); cb.type = "checkbox"; cb.id = `qn${n}`;
    nl.append(cb, document.createTextNode(" not available yet"));
    d.append(l, i, nl); box.append(d);
  });
  $("#questions").classList.remove("hidden");
  $("#report-wrap").classList.add("hidden");
  $("#questions").scrollIntoView({ block: "start" });
}

async function answer() {
  clearMsg();
  const answers = {};
  QUESTIONS.forEach((q, n) => {
    const raw = $(`#q${n}`).value.trim();
    if ($(`#qn${n}`).checked || raw === "") { answers[q.id] = null; return; }
    if (q.type === "yes/no") answers[q.id] = raw === "true";
    else if (q.type === "choice") answers[q.id] = JSON.parse(raw);
    else if (q.type === "whole number") answers[q.id] = parseInt(raw, 10);
    else if (q.type === "number") answers[q.id] = parseFloat(raw);
    else answers[q.id] = raw;
  });
  let r;
  try {
    r = await api("POST", `/applications/${APP.application_id}/precheck/answers`, { version: APP.version, run: RUN, answers });
  } catch (e) { await reload(); throw explain(e); }
  await afterRun(r);
}

async function showReport() {
  const html = await api("GET", `/applications/${APP.application_id}/report.html`, undefined, true);
  // links in the report (RBI paragraphs) open in a new tab; the frame runs no scripts
  $("#report").srcdoc = html.replace("<head>", '<head><base target="_blank">');
  $("#report-wrap").classList.remove("hidden");
}

async function audit() {
  const a = await api("GET", `/applications/${APP.application_id}/audit`);
  $("#audit-out").textContent = JSON.stringify(a, null, 2);
  $("#audit-wrap").classList.remove("hidden");
  $("#audit-wrap").scrollIntoView({ block: "start" });
}

async function closeApp() {
  const outcome = $("#outcome").value, reason = $("#reason").value.trim() || undefined;
  APP = await api("POST", `/applications/${APP.application_id}/close`, { version: APP.version, outcome, reason });
  setApp(APP);
  await listApps();
  show(`Closed as ${outcome}.`, true);
}

// ------------------------------------------------------------------ the agent's suggestions (Week 19 S4, ADR-020)
// Kept apart from the file and the confirm step (automation bias): each with the agent's reason, decided one at a time.
function drawAgent(a) {
  const mine = (a.suggestions || []);
  const runs = (a.events || []).filter((e) => e.kind === "agent_run");
  $("#agent").classList.toggle("hidden", !mine.length && !runs.length);
  const last = runs[runs.length - 1];
  $("#agent-run").textContent = last
    ? `Last run ${String(last.at).slice(0, 16).replace("T", " ")}: stopped (${last.detail.stop}) after ${last.detail.steps} tool calls.` +
      (last.detail.summary ? ` The agent's note: ${last.detail.summary}` : "")
    : "";
  const body = $("#agent-list");
  body.replaceChildren();
  for (const x of mine) {
    const tr = document.createElement("tr");
    const what = document.createElement("td");
    what.textContent = x.text;
    const code = document.createElement("div");
    code.className = "tag";
    code.textContent = x.kind === "bureau_pull" ? `bureau pull, applicant ${x.applicant}` : (x.item || "");
    what.append(code);
    const why = document.createElement("td");
    why.textContent = x.reason;
    const st = document.createElement("td");
    st.textContent = x.status === "open" ? "open"
      : `${x.status} by ${x.decided_by}` + (x.note ? `: ${x.note}` : "");
    const act = document.createElement("td");
    if (x.status === "open" && a.state !== "closed") {
      const note = document.createElement("input");
      note.maxLength = 200; note.size = 18; note.placeholder = "note (optional)";
      note.setAttribute("aria-label", `Note on ${x.id}`);
      const yes = document.createElement("button");
      yes.textContent = x.kind === "bureau_pull" ? "Accept: pull the report" : "Accept";
      const no = document.createElement("button");
      no.className = "quiet"; no.textContent = "Ignore";
      for (const [b, decision] of [[yes, "accepted"], [no, "ignored"]]) {
        b.dataset.sid = x.id; b.dataset.decision = decision;
        b.addEventListener("click", async () => {
          b.disabled = true;
          try { await decide(x.id, decision, note.value); } catch (e) { show(e.message); } finally { b.disabled = false; }
        });
      }
      act.append(note, yes, no);
    }
    tr.append(what, why, st, act);
    body.append(tr);
  }
}

async function drawChecks(a) {
  const got = await api("GET", `/applications/${a.application_id}/checks`);
  const open = got.open || [];
  $("#checks").classList.toggle("hidden", !open.length);
  const body = $("#checks-list");
  body.replaceChildren();
  for (const f of open) {
    const tr = document.createElement("tr");
    const what = document.createElement("td");
    what.textContent = f.text;
    const code = document.createElement("div");
    code.className = "tag";
    code.textContent = f.item;
    what.append(code);
    const act = document.createElement("td");
    if (EDITABLE.has(a.state) && a.state !== "closed") {
      const why = document.createElement("input");
      why.maxLength = 300; why.size = 28; why.placeholder = "why the figures are right";
      why.setAttribute("aria-label", `Reason for keeping ${f.item}`);
      const keep = document.createElement("button");
      keep.className = "quiet"; keep.textContent = "Checked: keep as it is";
      keep.dataset.item = f.item;
      keep.addEventListener("click", async () => {
        keep.disabled = true;
        try { await clearCheck(f.item, why.value); } catch (e) { show(e.message); } finally { keep.disabled = false; }
      });
      act.append(why, keep);
    }
    tr.append(what, act);
    body.append(tr);
  }
}

async function clearCheck(item, reason) {
  setApp(await api("POST", `/applications/${APP.application_id}/checks/clear`,
    { version: APP.version, item, reason: (reason || "").trim() }));
  await listApps();
  show(`${item} kept as it is. Logged with your name and reason.`, true);
}

async function decide(sid, decision, note) {
  const body = { version: APP.version, decision };
  if (note && note.trim()) body.note = note.trim();
  setApp(await api("POST", `/applications/${APP.application_id}/suggestions/${encodeURIComponent(sid)}`, body));
  await listApps();
  show(`${sid} ${decision}. Logged with your name.`, true);
}

// ------------------------------------------------------------------ wiring
function on(id, fn) {
  $(id).addEventListener("click", async (ev) => {
    const b = ev.currentTarget; b.disabled = true;
    try { await fn(); } catch (e) { show(e.message); } finally { b.disabled = false; if (APP) setButtons(); }
  });
}
function setButtons() {
  if (!APP) return;
  const editable = EDITABLE.has(APP.state);
  $("#run").disabled = !editable;
  $("#back").disabled = APP.state !== "checked";
  $("#submit").disabled = APP.state !== "checked";
  $("#close").disabled = APP.state === "closed";
}
// ------------------------------------------------------------------ a PDF (ADR-029): read and shown, never kept
const DOC = { salary_slip: "Salary slip", itr: "Income tax return", bank_statement: "Bank statement",
  profit_and_loss: "Profit and loss account", balance_sheet: "Balance sheet", computation: "Computation of income",
  gst_certificate: "GST certificate", udyam_certificate: "Udyam certificate" };
const READER = { text: "Read by rules", model: "Read by the model" };
const AGREE = { same: "both agree", differ: "they differ: check", one: "one reading", none: "not read: type it" };
const NOTE = { hidden_text: "The page holds text that can't be seen on it, so its text was not read.",
  overlapping_text: "Words are printed over each other, so its text was not read.", kind_not_known: "Kind of document not known.",
  pay_does_not_tie: "Gross less deductions is not the net pay, so neither was taken.", pay_not_checked: "No total of deductions was found to check the pay against.",
  income_does_not_tie: "The return's income figures don't tie, so neither was taken.", income_not_checked: "No total of deductions was found to check the income against.",
  years_disagree: "The years printed on the return don't agree.", tax_year_label: "The return uses \"tax year\": check which year it is.",
  page_break_does_not_tie: "The balance carried between two pages doesn't match: is a page missing?", no_table: "No transactions table was found.",
  net_loss: "The account shows a net loss, which the rules don't read." };
const note = (n) => n.startsWith("does_not_add_up: ") ? `It does not add up, so no figure was taken: ${n.slice(17)}.` : NOTE[n] || words(n);
const HEAD = { sales: "Sales or receipts" };             // a standard head is shown in words; only this one reads oddly
const lined = (rows) => rows.length ? rows.map((r) => `${r.label}: ${rupees(r.amount)}`).join("; ") : "none";
const MARK = (ok) => ok === null ? ["Not compared", "quietline"] : ok ? ["Agrees", "msg ok"] : ["Look at this", "msg err"];
const words = (s) => s.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
const rupees = (v) => typeof v === "number" ? v.toLocaleString("en-IN") : v === null || v === undefined ? "—" : String(v);
function line(box, text, cls = "quietline") { const p = document.createElement("p"); p.className = cls; p.textContent = text; box.append(p); }

function drawPdf(r) {
  const box = $("#pdf-out");
  box.replaceChildren();
  if (r.refer) line(box, "These papers would be referred: something below does not agree, or could not be read.", "msg err");
  line(box, `${r.pages.length} page(s)${r.locked ? ", opened with its password" : ""}; ${r.pages.filter((p) => p.kind === "scanned").length} scanned.`);
  for (const c of r.checks) { const [w, cls] = MARK(c.ok); line(box, `${w}: ${c.text}.`, cls); }
  const files = new Set(r.documents.map((d) => d.file)).size > 1 || r.pages.some((p) => p.file > 1);
  for (const d of r.documents) {
    const h = document.createElement("h2");
    h.textContent = `${DOC[d.kind] || "Not sorted"}, ${files ? `file ${d.file}, ` : ""}page ${d.pages.join(", ")}${d.person ? ` (person ${d.person})` : ""}`;
    box.append(h);
    for (const n of d.notes) line(box, note(n));
    const names = Object.keys(d.reads);
    for (const n of names) if (d.reads[n].error) line(box, `${READER[n] || n}: ${d.reads[n].error}.`);
    if (!names.length) continue;
    const t = document.createElement("table"), head = t.createTHead().insertRow(), body = t.createTBody();
    for (const x of ["Field", ...names.map((n) => READER[n] || n), "Agreement"]) { const th = document.createElement("th"); th.textContent = x; head.append(th); }
    for (const [f, how] of Object.entries(d.agree)) {
      const tr = body.insertRow();
      tr.insertCell().textContent = words(f);
      for (const n of names) {
        const v = d.reads[n].values[f === "transactions" ? "rows_read" : f];
        tr.insertCell().textContent = !Array.isArray(v) ? rupees(v) : d.lines ? `${v.length} line(s)` : lined(v);
      }
      tr.insertCell().textContent = AGREE[how];
    }
    const extra = d.figures ? (d.figures.ready ? Object.entries(d.figures) : [["problems", d.figures.problems.join("; ")]]) : Object.entries(d.business || {});
    for (const [k, v] of extra) {
      if (["ready", "from", "transactions"].includes(k) || (Array.isArray(v) && !v.length)) continue;
      const tr = body.insertRow();
      tr.insertCell().textContent = words(k);
      const td = tr.insertCell(); td.colSpan = names.length + 1;
      td.textContent = k === "emi_debits" ? v.map((e) => `${e.narration}: ${rupees(e.monthly)} in ${e.months.length} month(s)`).join("; ")
        : k === "bounces" ? v.map((e) => `${e.date} ${e.narration} ${rupees(e.amount)}`).join("; ")
        : Array.isArray(v) ? v.join(", ") : v && typeof v === "object" ? Object.entries(v).map(([a, b]) => `${a}: ${rupees(b)}`).join(", ") || "none" : rupees(v);
    }
    box.append(t);
    if (d.lines) drawLines(box, d);
  }
}
function drawLines(box, d) {                             // each line of the accounts under its standard head
  const t = document.createElement("table"), head = t.createTHead().insertRow(), body = t.createTBody();
  for (const x of ["Side", "Line as printed", "Standard head", "This year", "Last year"]) { const th = document.createElement("th"); th.textContent = x; head.append(th); }
  for (const [side, rows] of Object.entries(d.lines)) for (const r of rows) {
    const tr = body.insertRow();
    for (const x of [words(side), r.label, r.head ? HEAD[r.head] || words(r.head) : "Not sorted: choose one", rupees(r.amount), rupees(r.previous)]) tr.insertCell().textContent = x;
  }
  box.append(t);
}
const base64 = (f) => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result.slice(r.result.indexOf(",") + 1)); r.onerror = () => no(new Error(`${f.name} could not be opened.`)); r.readAsDataURL(f); });
async function readPdf() {
  const chosen = [...$("#pdf-file").files], f = chosen[0];
  if (!f) { show("Choose a PDF file first."); return; }
  if (chosen.length > 1) { await readPdfs(chosen); return; }
  const headers = { "X-API-Key": KEY, "Content-Type": "application/pdf" };
  if ($("#pdf-password").value) headers["X-PDF-Password"] = encodeURIComponent($("#pdf-password").value);
  $("#pdf-password").value = "";
  $("#pdf-out").replaceChildren();
  const kind = $("#pdf-assume").value;
  const r = await fetch("/pdf/read" + (kind ? `?assume=${kind}` : ""), { method: "POST", headers, body: f, cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer" });
  let out = null;
  try { out = await r.json(); } catch { out = null; }
  if (r.status === 401) { signOut(); throw new Error("Your key was not accepted. Sign in again."); }
  if (!r.ok) throw new Error(detail(out, r.status));
  drawPdf(out);
}
async function readPdfs(files) {                         // several files of one borrower, compared as one
  if (files.length > 10) { show("Choose at most 10 files."); return; }
  const password = $("#pdf-password").value || null;
  $("#pdf-password").value = "";
  $("#pdf-out").replaceChildren();
  const data = await Promise.all(files.map(base64));
  drawPdf(await api("POST", "/pdf/read-together", { files: data.map((d) => ({ data: d, password })), assume: $("#pdf-assume").value || null }));
}
on("#pdf-read", readPdf);
on("#signin-btn", signIn);
$("#key").addEventListener("keydown", (e) => { if (e.key === "Enter") $("#signin-btn").click(); });
on("#signout", async () => signOut());
on("#refresh", listApps);
on("#create", create);
$("#new-product").addEventListener("change", () => fillExamples($("#new-example"), $("#new-product").value, true));
$("#new-example").addEventListener("change", pickExampleDate);
on("#load", async () => {
  const gid = $("#load-example").value;
  if (!gid) return;
  const ex = await api("GET", `/ui/examples/${encodeURIComponent(gid)}`);
  drawFile({ ...ex.file, file_id: APP.application_id });
  dirty = true;
  show(`${gid} loaded into the form. Save the file (or run the pre-check) to keep it.`, true);
});
$("#notes").addEventListener("input", () => { dirty = true; });
$("#json").addEventListener("input", () => { dirty = true; });
on("#save", save);
on("#run", runPrecheck);
on("#answer", answer);
on("#back", async () => { await move("documents_pending"); setApp(APP); await listApps(); show("Sent back: you can change the file and run the pre-check again.", true); });
on("#submit", async () => { await move("ready_to_submit"); setApp(APP); await listApps(); show("Marked ready to submit.", true); });
on("#audit", audit);
on("#close", closeApp);
window.__officerReady = true;          // for the browser test
