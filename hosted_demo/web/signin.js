// Put into the service's three pages by the demo (ADR-040): signs the guest in as the person the link names, adds a bar and a guide on top (what to do next on
// this loan, worked out by hosted_demo/guide.py), and shows the agent's steps while a request takes long. The pages and their scripts are the service's own,
// unchanged. The guide can put example values into their fields; sending them is always the visitor's click.
"use strict";
(() => {
  const PEOPLE = { officer: "the officer", authority: "the sanctioning authority", releaser: "the releaser" };
  const AT = { "/case/ui": ["officer"], "/appraisal/ui": ["authority", "releaser"], "/closing/ui": ["officer", "authority", "releaser"] };
  const key = sessionStorage.getItem("demo-key"), may = AT[location.pathname] || ["officer"], q = new URLSearchParams(location.search), asked = q.get("as");
  const as = may.includes(asked) ? asked : may[0];
  if (!key) { location.replace("/demo"); return; }
  if (q.get("loan")) sessionStorage.setItem("demo-loan", q.get("loan"));
  const ask = window.fetch.bind(window), headers = { "X-API-Key": `${key}.${as}` };
  const make = (tag, text, attrs = {}, ...kids) => { const e = document.createElement(tag); e.textContent = text; for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); e.append(...kids); return e; };

  // ------------------------------------------------------------ the agent's steps, while it works
  const box = make("div", "", { id: "demo-steps", role: "status" }), said = make("strong", ""), lines = make("div", "");
  const shut = make("button", "Close", { type: "button", class: "demo-plain" });
  shut.addEventListener("click", () => { box.style.display = "none"; });
  box.append(said, lines, shut);
  let last = 0, waiting = 0, timer = null;
  const steps = async (print) => {
    const r = await ask(`/demo/steps?after=${last}`, { headers });
    if (!r.ok) return;
    const got = await r.json();
    last = got.last;
    if (print) for (const s of got.steps) { lines.append(make("div", `${s.agent}, ${s.tool.replaceAll("_", " ")}: ${s.reason}`, { style: "margin-top:6px" })); box.scrollTop = box.scrollHeight; }
  };
  const watch = async () => { try { await steps(true); } catch (e) { /* the next look may work */ } if (waiting) timer = setTimeout(watch, 1500); };
  window.fetch = async (path, opt = {}) => {
    if ((opt.method || "GET") === "GET") { const r = await ask(path, opt); opened(String(path)); return r; }
    waiting += 1;
    const slow = setTimeout(() => { said.textContent = "Working. An agent can take a minute or two; its steps show here."; lines.replaceChildren(); shut.style.display = "none"; box.style.display = "block"; clearTimeout(timer); watch(); }, 1500);
    try { return await ask(path, opt); } finally {
      waiting -= 1; clearTimeout(slow);
      if (!waiting && box.style.display === "block") {
        clearTimeout(timer); await steps(true).catch(() => {});
        said.textContent = lines.childNodes.length ? "Done. These were the AI agent's steps, with the reasons it gave:" : "Done."; shut.style.display = "";
      }
      guide().catch(() => {});
    }
  };

  // ------------------------------------------------------------ the guide
  const card = make("section", "", { id: "demo-guide", "aria-label": "Guide" }), mark = make("style", "");
  let LOANS = {}, note = "";
  const loan = () => (LOANS[sessionStorage.getItem("demo-loan")] ? sessionStorage.getItem("demo-loan") : null);
  function opened(path) {                                  // the visitor opened a loan: the guide follows
    const id = (path.match(/^\/(?:cases|appraisals|closings)\/([A-Za-z0-9-]+)$/) || [])[1], k = id && Object.keys(LOANS).find((k) => [LOANS[k].id, LOANS[k].appraisal, LOANS[k].closing].includes(id));
    if (id && k !== loan()) { if (k) sessionStorage.setItem("demo-loan", k); else sessionStorage.removeItem("demo-loan"); note = ""; draw(); }
  }
  async function guide() {
    const r = await ask("/demo/state", { headers });
    if (r.ok) { LOANS = (await r.json()).guide; note = ""; draw(); }
  }
  async function fill(all) {
    for (const f of all) {
      const at = [...document.querySelectorAll(f.at)].filter((e) => e.offsetParent !== null);
      if (!at.length) { note = "Open the loan first, then press this again."; draw(); return; }
      if (f.paper) {
        const r = await ask(`/demo/papers/${f.paper}.pdf`), t = new DataTransfer();
        t.items.add(new File([await r.blob()], `${f.paper}.pdf`, { type: "application/pdf" }));
        at[0].files = t.files;
      } else f.values.forEach((v, i) => { if (at[i]) at[i].value = v; });
      at[0].scrollIntoView({ behavior: "smooth", block: "center" });
    }
    note = "Filled in. Nothing is sent until you press the button on the page."; draw();
  }
  const part = (head, text) => make("p", "", {}, make("strong", `${head} `), text);
  const go = (text, to) => make("a", text, { href: to, class: "demo-go" });
  function draw() {
    const k = loan(), x = LOANS[k], n = x && x.now, here = n && n.page === location.pathname && n.who === as;
    mark.textContent = here && n.at ? `${n.at} { outline:3px solid #e0a100; outline-offset:4px; scroll-margin-top:280px; border-radius:6px; }` : "";
    const hidden = sessionStorage.getItem("demo-hide") === "1", hide = make("button", hidden ? "Show the guide" : "Hide", { type: "button", class: "demo-plain" });
    hide.addEventListener("click", () => { sessionStorage.setItem("demo-hide", hidden ? "0" : "1"); draw(); });
    const done = x ? x.steps.filter((s) => s.is === "done").length : 0;
    const head = make("div", "", { class: "demo-row" }, make("strong", x ? `Guide: ${x.title}` : "Guide"), ...(x ? [make("span", n ? `Step ${done + 1} of ${x.steps.length}` : "Finished", { class: "demo-tag" })] : []), hide);
    if (hidden) { card.replaceChildren(head); return; }
    if (!x) { card.replaceChildren(head, make("p", "Choose one of the four loans on the start page, or open a loan below, and this guide says what to do next."), make("div", "", { class: "demo-row" }, go("Go to the start page", "/demo"))); return; }
    const left = make("div", ""), right = make("div", ""), row = make("div", "", { class: "demo-row" });
    if (!n) left.append(make("p", x.end), make("div", "", { class: "demo-row" }, go("Choose another loan", "/demo")));
    else {
      left.append(make("p", "", { class: "demo-now" }, make("strong", n.title), " ", make("span", `as ${PEOPLE[n.who]}`, { class: "demo-tag" })));
      if (here) {
        left.append(make("ol", "", {}, ...n.do.map((t) => make("li", t))));
        if (n.fill) { const b = make("button", "Fill in an example", { type: "button", class: "demo-plain" }); b.addEventListener("click", () => fill(n.fill).catch(() => { note = "That did not work; type it in yourself."; draw(); })); row.append(b); }
        if (n.at) { const b = make("button", "Show me where", { type: "button", class: "demo-plain" }); b.addEventListener("click", () => { const e = document.querySelector(n.at); if (e && e.offsetParent !== null) e.scrollIntoView({ behavior: "smooth" }); else { note = "Open the loan in the list below first."; draw(); } }); row.append(b); }
      } else {
        left.append(make("p", n.who === as ? "This step is on another page." : `This step belongs to another person. You now change from ${PEOPLE[as]} to ${PEOPLE[n.who]}.`));
        row.append(go(n.who === as ? "Go to that page" : `Go on as ${PEOPLE[n.who]}`, `${n.page}?as=${n.who}&loan=${k}`));
      }
      if (note) row.append(make("span", note, { role: "status" }));
      left.append(row);
      if (here && n.expect) right.append(part("What to expect:", n.expect));
      if (here && n.ai) right.append(part("The AI's part:", n.ai));
    }
    if (x.did.length) right.append(make("details", "", { open: "" }, make("summary", "What the AI agents did on this loan"), make("ul", "", {}, ...x.did.map((t) => make("li", t)))));
    card.replaceChildren(head, make("div", "", { class: "demo-two" }, left, right));
  }
  const CSS = `
    #demo-guide { position:sticky; top:0; z-index:2; margin:0; border:0; border-bottom:2px solid #1f5f99; border-radius:0; background:#eef4fa; padding:10px 24px; font-size:14px; max-height:60vh; overflow:auto; }
    #demo-guide p, #demo-guide ol, #demo-guide ul { margin:4px 0; } #demo-guide ol, #demo-guide ul { padding-left:20px; } #demo-guide details { border:0; padding:0; } #demo-guide details ul { max-height:8em; overflow:auto; }
    #demo-guide .demo-now { font-size:16px; } .demo-row { display:flex; flex-wrap:wrap; gap:6px 12px; align-items:center; } .demo-row > button:last-child { margin-left:0; }
    #demo-guide > .demo-row > button { margin-left:auto; }
    .demo-two { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1fr); gap:4px 32px; } .demo-tag { display:inline-block; font-size:12px; padding:1px 8px; border-radius:10px; background:#1f5f99; color:#fff; font-weight:400; }
    button.demo-plain, a.demo-go { padding:4px 10px; border:1px solid #1f5f99; border-radius:6px; background:#fff; color:#1f5f99; font-size:14px; cursor:pointer; } a.demo-go { background:#1f5f99; color:#fff; text-decoration:none; }
    #demo-steps { display:none; position:fixed; right:16px; bottom:16px; width:min(420px,calc(100vw - 32px)); max-height:45vh; overflow:auto; background:#fff; border:1px solid #1f5f99; border-radius:8px; padding:12px 16px; font-size:13px; box-shadow:0 2px 12px rgba(0,0,0,.2); z-index:3; }
    #demo-steps button { margin-top:8px; }
    @media (max-width:800px), (max-height:700px) { #demo-guide { position:static; max-height:none; padding:10px 12px; } .demo-two { grid-template-columns:minmax(0,1fr); } }`;

  document.addEventListener("DOMContentLoaded", async () => {
    const bar = make("nav", "", { "aria-label": "Demo", style: "display:flex;flex-wrap:wrap;gap:4px 16px;padding:8px 24px;background:#1f5f99;color:#fff;font-size:14px" });
    const link = (text, to) => bar.append(make("a", text, { href: to, style: "color:#fff" }));
    bar.append(make("strong", `You are ${PEOPLE[as]}`));
    link("Demo start", "/demo"); link("Officer: loans", "/case/ui?as=officer"); link("Authority: decision", "/appraisal/ui?as=authority");
    link("Second person: declines", "/appraisal/ui?as=releaser"); link("Officer: closing", "/closing/ui?as=officer"); link("Releaser: money", "/closing/ui?as=releaser");
    document.head.append(make("style", CSS), mark);
    if (location.pathname === "/closing/ui") document.head.append(make("style", "#rcbox { display:none !important; }"));
    if (location.pathname === "/appraisal/ui" && as === "releaser") {      // the second person has one job here
      document.head.append(make("style", "#todecide, #decided, #decide { display:none !important; }"));
      document.querySelector("header h1").textContent = "Second person: review of declined loans"; document.querySelector("header .banner").textContent = "The releaser does this review in the demo, because whoever declined a loan can't review it.";
    }
    document.body.prepend(bar, card); document.body.append(box);
    steps(false).catch(() => {});
    await guide().catch(() => {});
    // the loan of the guide opens by itself when its row appears; a closing that has to be started is left to the visitor
    const rows = document.querySelector("#list"), x = LOANS[loan()];
    if (x) {
      const look = new MutationObserver(() => {
        const tr = [...rows.querySelectorAll("tbody tr")].find((r) => [x.id, x.appraisal].includes(r.firstChild && r.firstChild.textContent)), b = tr && tr.querySelector("button");
        look.disconnect();
        if (b && b.textContent === "Open") b.click();
      });
      look.observe(rows, { childList: true, subtree: true });
    }
    document.querySelector("#key").value = `${key}.${as}`; document.querySelector("#go").click();
  });
})();
