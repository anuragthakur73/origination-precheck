// Put into the service's three pages by the demo (ADR-040): signs the guest in as the person the link names, adds a bar on top, and shows the agent's steps
// while a request takes long. The pages and their scripts are the service's own, unchanged.
"use strict";
(() => {
  const PEOPLE = { officer: "the officer", authority: "the sanctioning authority", releaser: "the releaser" };
  const AT = { "/case/ui": ["officer"], "/appraisal/ui": ["authority", "releaser"], "/closing/ui": ["officer", "authority", "releaser"] };
  const key = sessionStorage.getItem("demo-key"), may = AT[location.pathname] || ["officer"], asked = new URLSearchParams(location.search).get("as");
  const as = may.includes(asked) ? asked : may[0];
  if (!key) { location.replace("/demo"); return; }
  const ask = window.fetch.bind(window), headers = { "X-API-Key": `${key}.${as}` };
  const make = (tag, text, attrs = {}) => { const e = document.createElement(tag); e.textContent = text; for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); return e; };
  const box = make("div", "", { role: "status", style: "display:none;position:fixed;right:16px;bottom:16px;max-width:min(420px,calc(100vw - 32px));max-height:50vh;overflow:auto;background:#fff;border:1px solid #1f5f99;border-radius:8px;padding:12px 16px;font-size:13px;box-shadow:0 2px 12px rgba(0,0,0,.2);z-index:3" });
  let last = 0, waiting = 0, timer = null;
  const steps = async (print) => {
    const r = await ask(`/demo/steps?after=${last}`, { headers });
    if (!r.ok) return;
    const got = await r.json();
    last = got.last;
    if (print) for (const s of got.steps) { box.append(make("div", `${s.agent}, ${s.tool.replaceAll("_", " ")}: ${s.reason}`, { style: "margin-top:6px" })); box.scrollTop = box.scrollHeight; }
  };
  const watch = async () => { try { await steps(true); } catch (e) { /* the next look may work */ } if (waiting) timer = setTimeout(watch, 1500); };
  window.fetch = async (path, opt = {}) => {
    if ((opt.method || "GET") === "GET") return ask(path, opt);
    waiting += 1;
    const slow = setTimeout(() => { box.replaceChildren(make("strong", "Working. An agent can take a minute or two; its steps show here.")); box.style.display = "block"; clearTimeout(timer); watch(); }, 1500);
    try { return await ask(path, opt); } finally {
      waiting -= 1; clearTimeout(slow);
      if (!waiting && box.style.display === "block") { clearTimeout(timer); await steps(true).catch(() => {}); box.firstChild.textContent = "Done."; setTimeout(() => { if (!waiting) box.style.display = "none"; }, 12000); }
    }
  };
  document.addEventListener("DOMContentLoaded", () => {
    const bar = make("nav", "", { "aria-label": "Demo", style: "display:flex;flex-wrap:wrap;gap:4px 16px;padding:8px 24px;background:#1f5f99;color:#fff;font-size:14px" });
    const link = (text, to) => bar.append(make("a", text, { href: to, style: "color:#fff" }));
    bar.append(make("strong", `You are ${PEOPLE[as]}`));
    link("Demo start", "/demo"); link("Officer: loans", "/case/ui?as=officer"); link("Authority: decision", "/appraisal/ui?as=authority");
    link("Second authority: declines", "/appraisal/ui?as=releaser"); link("Officer: closing", "/closing/ui?as=officer"); link("Releaser: money", "/closing/ui?as=releaser");
    document.body.prepend(bar); document.body.append(box);
    if (location.pathname === "/closing/ui") document.head.append(make("style", "#rcbox { display:none !important; }"));
    steps(false).catch(() => {});
    document.querySelector("#key").value = `${key}.${as}`; document.querySelector("#go").click();
  });
})();
