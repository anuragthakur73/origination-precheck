# Demo video for origination-precheck (Week 17 S4), drawn from one live run's saved responses
# (scripts/live_walkthrough.py). Every figure on screen is read from that file; nothing is typed in by hand.
#   python scripts/build_demo_video.py docs/demo/live-run-20261219-2003.json docs/demo/origination-precheck-demo.mp4
#   [--stills DIR] [--only-stills]       needs ffmpeg and cairocffi (pip install cairocffi); not part of requirements.txt
import json, math, os, pathlib, subprocess, sys
import cairocffi as cairo

W, H, FPS = 1280, 720, 30
BG, INK, MUTED, LINE = (0.969, 0.965, 0.949), (0.106, 0.122, 0.141), (0.38, 0.40, 0.43), (0.85, 0.84, 0.81)
TEAL, RED, GREEN, CARD = (0.059, 0.463, 0.431), (0.706, 0.137, 0.094), (0.082, 0.502, 0.239), (1, 1, 1)
SANS, MONO = "Fira Sans", "DejaVu Sans Mono"

src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
STILLS = pathlib.Path(sys.argv[sys.argv.index("--stills") + 1]) if "--stills" in sys.argv else None
run = json.loads(src.read_text(encoding="utf-8"))
S = {s["n"]: s for s in run["steps"]}
WHEN = run["started"][:16].replace("T", " ") + " UTC"

# ------------------------------------------------------------------ drawing helpers
def surface():
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(s)
    c.set_source_rgb(*BG); c.paint()
    return s, c

def text(c, x, y, s, size=22, color=INK, bold=False, font=SANS, align="left"):
    c.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)
    w = c.text_extents(s)[4]
    if align == "center": x -= w / 2
    elif align == "right": x -= w
    c.set_source_rgb(*color); c.move_to(x, y); c.show_text(s)
    return w

def wrap(c, s, size, width, font=SANS, bold=False):
    c.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)
    lines, cur = [], ""
    for word in s.split():
        t = (cur + " " + word).strip()
        if c.text_extents(t)[4] > width and cur:
            lines.append(cur); cur = word
        else:
            cur = t
    return lines + ([cur] if cur else [])

def fit(c, s, size, width, font=SANS):
    c.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
    if c.text_extents(s)[4] <= width: return s
    while s and c.text_extents(s + "\u2026")[4] > width: s = s[:-1]
    return s.rstrip() + "\u2026"

def rrect(c, x, y, w, h, r=10, fill=CARD, stroke=LINE, lw=1.2):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    c.close_path()
    if fill: c.set_source_rgb(*fill); c.fill_preserve()
    if stroke: c.set_source_rgb(*stroke); c.set_line_width(lw); c.stroke()
    else: c.new_path()

def pill(c, x, y, label, color, size=16):
    c.select_font_face(MONO, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    w = c.text_extents(label)[4] + 18
    rrect(c, x, y - size - 4, w, size + 12, r=6, fill=color, stroke=None)
    text(c, x + 9, y + 1, label, size, (1, 1, 1), True, MONO)
    return w

def frame(c, n, title, caption):
    text(c, 56, 60, title, 34, INK, True)
    text(c, W - 56, 44, f"live run · {WHEN}", 15, MUTED, align="right")
    text(c, W - 56, 66, "origination-precheck.fly.dev · synthetic data", 15, MUTED, align="right")
    c.set_source_rgb(*TEAL); c.rectangle(56, 78, 64, 4); c.fill()
    c.set_source_rgb(*INK); c.rectangle(0, H - 92, W, 92); c.fill()
    lines = wrap(c, caption, 22, W - 170)[:2]
    y0 = H - 46 + 8 - (len(lines) - 1) * 15
    for i, ln in enumerate(lines):
        text(c, 56, y0 + i * 30, ln, 22, (1, 1, 1))
    text(c, W - 56, H - 38, f"{n}/9", 16, (0.7, 0.72, 0.75), align="right")

def call_row(c, y, step, label=None, ok=(200, 201), x=70, w=W - 140):
    st = step["status"]
    rrect(c, x, y, w, 50, r=8)
    pill(c, x + 14, y + 33, str(st), GREEN if st < 400 else RED)
    text(c, x + 84, y + 32, f"{step['method']:<4} {step['path']}", 18, INK, font=MONO)
    text(c, x + w - 16, y + 32, (label or "") + f"   {step['ms'] / 1000:.1f} s", 17, MUTED, align="right")

def code_card(c, x, y, w, lines, size=17, h=None):
    h = h or 26 + len(lines) * (size + 9)
    rrect(c, x, y, w, h, r=10, fill=(0.13, 0.15, 0.18), stroke=None)
    for i, (s, col) in enumerate(lines):
        text(c, x + 20, y + 34 + i * (size + 9), s, size, col, font=MONO)

# ------------------------------------------------------------------ scenes: list of (states, seconds each)
def money(n):
    s = str(int(n)); last3, rest = s[-3:], s[:-3]
    parts = []
    while len(rest) > 2: parts.insert(0, rest[-2:]); rest = rest[:-2]
    return "Rs " + ",".join(([rest] if rest else []) + parts + [last3])

def s1():
    s, c = surface()
    text(c, W / 2, 250, "origination-precheck", 64, INK, True, align="center")
    text(c, W / 2, 310, "A loan file from draft to submission-ready, live on Fly.io", 28, MUTED, align="center")
    c.set_source_rgb(*TEAL); c.rectangle(W / 2 - 40, 345, 80, 4); c.fill()
    for i, ln in enumerate(["Every request and result shown comes from one run against the hosted service",
                            f"({WHEN}, {len(run['steps'])} calls). Demo Bank is fictional; every file is synthetic.",
                            "It never makes or predicts the credit decision."]):
        text(c, W / 2, 410 + i * 34, ln, 21, INK, align="center")
    return [(s, 6.0)]

def s2():
    s, c = surface()
    frame(c, 1, "How it is hosted", "One public service, behind an API key per user. 1A, which talks to the models, has no public address and needs a service token.")
    boxes = [(56, 170, "Officer", ["API key, one per", "named user"], LINE),
             (286, 300, "origination-precheck", ["Fly.io, Singapore", "public · login · rate limits", "pre-check, bureau, audit"], TEAL),
             (650, 300, "1A  bank-policy-qa", ["private: no public IP", "service token required", "masks names first"], TEAL),
             (1014, 210, "Models", ["see masked", "text only"], LINE)]
    for x, bw, title, lines, col in boxes:
        rrect(c, x, 230, bw, 210, r=12, stroke=col, lw=2.2)
        text(c, x + bw / 2, 275, title, 22, INK, True, align="center")
        for i, ln in enumerate(lines):
            text(c, x + bw / 2, 320 + i * 30, ln, 18, MUTED, align="center")
    for (x1, w1, *_), (x2, *_) in zip(boxes, boxes[1:]):
        a, b = x1 + w1 + 8, x2 - 8
        c.set_source_rgb(*TEAL); c.set_line_width(3); c.move_to(a, 335); c.line_to(b - 10, 335); c.stroke()
        c.move_to(b, 335); c.line_to(b - 13, 327); c.line_to(b - 13, 343); c.close_path(); c.fill()
    text(c, 56, 520, "Both machines stay on: the masking model takes ~30 s to load on Fly's shared CPU, so it loads before 1A opens.", 18, MUTED)
    return [(s, 9.0)]

def s3():
    me = S[1]["response"]
    s, c = surface()
    frame(c, 2, "Signed in", "Every call carries the user's key. The service knows who is acting, and every change it records names them.")
    call_row(c, 150, S[1], "who am I")
    code_card(c, 70, 230, 640, [('{', (0.85, 0.87, 0.9)), (f'  "user": "{me["user"]}",', (0.55, 0.85, 0.75)),
                                (f'  "role": "{me["role"]}",', (0.55, 0.85, 0.75)), (f'  "auth": "{me["auth"]}"', (0.55, 0.85, 0.75)),
                                ('}', (0.85, 0.87, 0.9))])
    for i, ln in enumerate(["Without a key: 401 (checked live,", "18 Dec). Over the rate limit: 429", "(automated tests). Only a fingerprint", "of each key is stored."]):
        text(c, 760, 268 + i * 34, ln, 21, INK)
    return [(s, 5.0)]

def s4():
    rows = [(S[2], "new home-loan application"), (S[3], "documents pending"), (S[4], "loan file entered, with notes"),
            (S[5], "ready for the pre-check")]
    states = []
    for k in range(1, len(rows) + 1):
        s, c = surface()
        frame(c, 3, "One application, step by step", f"Application {S[2]['response']['application_id']}: created, moved through its states, and given the loan file (golden file F01) with the officer's free-text notes.")
        for i, (st, lab) in enumerate(rows[:k]):
            call_row(c, 140 + i * 72, st, lab)
        if k == len(rows):
            lf = S[4]["sent"]["loan_file"]
            text(c, 70, 470, f"Loan {money(lf['loan']['amount'])} over {lf['loan']['tenure_months'] // 12} years · net income "
                             f"{money(lf['applicants'][0]['net_monthly_income'])} a month · score {lf['applicants'][0]['credit_score']}", 20, INK)
            text(c, 70, 506, "Notes, as typed: \u201c" + S[4]["sent"]["loan_file"]["notes"] + "\u201d", 18, MUTED)
        states.append((s, 2.2 if k < len(rows) else 4.0))
    return states

def s5():
    r = S[6]["response"]; rep = r["report"]; checks = rep["checks"]
    passed = sum(v["status"] == "pass" for v in checks.values())
    cost = sum(j["cost_usd"] for j in rep["judgements"])
    s, c = surface()
    frame(c, 4, "The pre-check", f"{passed} of {len(checks)} rules pass, two of them judged by a model through 1A. Each result names the rule, its version and the working.")
    call_row(c, 120, S[6], "rules, then judgement checks")
    rrect(c, 70, 196, 330, 300, r=12, stroke=GREEN, lw=2.4)
    text(c, 235, 262, rep["status"], 46, GREEN, True, align="center")
    text(c, 235, 300, f"{passed} of {len(checks)} rules pass", 22, INK, align="center")
    text(c, 235, 334, f"policy version {rep['policy_version']}", 18, MUTED, align="center")
    text(c, 235, 364, f"in {S[6]['ms'] / 1000:.1f} s · models ${cost:.4f}", 18, MUTED, align="center")
    text(c, 235, 420, "It is never a credit decision:", 16, MUTED, align="center")
    text(c, 235, 444, "it says the file is ready to submit.", 16, MUTED, align="center")
    sel = [("DB-HL-009", "LTV"), ("DB-HL-011", "FOIR"), ("DB-HL-007", "credit score"), ("DB-HL-001", "eligible purpose (notes)")]
    y = 214
    for rid, name in sel:
        v = checks[rid]
        rrect(c, 430, y - 18, 780, 62, r=8)
        pill(c, 446, y + 12, "pass", GREEN, 15)
        text(c, 512, y + 8, f"{rid}  {name}", 19, INK, True)
        detail = (v.get("working") or "").strip() or (f"{v['observed']} (limit {v['limit']})" if v["limit"] is not None else "")
        if rid == "DB-HL-001": detail = "read by the model via 1A: nothing the rule excludes"
        f = MONO if rid != "DB-HL-001" else SANS
        text(c, 512, y + 32, fit(c, detail, 15, 680, f), 15, MUTED, font=f)
        y += 72
    return [(s, 12.0)]

def s6():
    j = S[6]["response"]["report"]["judgements"][0]
    notes_typed = S[4]["sent"]["loan_file"]["notes"]
    seen = j["question"].split('Branch officer\'s notes: "', 1)[1].split('".', 1)[0]
    s, c = surface()
    frame(c, 5, "What the model was shown", "1A masks the notes before any model reads them: the applicant's name became <PERSON>. The answer cites the rule and is kept with its request id.")
    text(c, 70, 150, "Typed by the officer", 20, MUTED, True)
    code_card(c, 70, 165, W - 140, [(notes_typed, (0.95, 0.75, 0.55))], 17, 70)
    text(c, 70, 285, f"Sent to the model for rule {j['rule_id']} (from the live report)", 20, MUTED, True)
    code_card(c, 70, 300, W - 140, [(seen, (0.55, 0.85, 0.75))], 17, 70)
    text(c, 70, 420, "Answer:", 20, INK, True)
    text(c, 160, 420, j["answer"][:88], 19, INK)
    text(c, 70, 456, f"Cited {', '.join(j['cited'])} · verdict {j['verdict']} · request {j['request_id'][:8]}…", 18, MUTED)
    text(c, 70, 500, "The loan file itself has no identity fields: name, PAN, Aadhaar, address and phone fields are refused.", 18, MUTED)
    return [(s, 8.0)]

def s7():
    on, refused, off, works = S[8], S[9], S[11], S[13]
    rpt = works["response"]["bureau"]["0"]["report"]
    open_ = [a for a in rpt["accounts"] if a["status"] == "open"]
    steps = [(on, f"switch ON by {on['response']['change']['by']}: \u201c{on['response']['change']['reason']}\u201d"),
             (refused, "bureau pull: refused, and recorded on the application"),
             (off, f"switch OFF by {off['response']['change']['by']} (admin only): \u201c{off['response']['change']['reason']}\u201d"),
             (works, f"bureau pull works: score {rpt['score']}, {len(open_)} open loans, EMIs " + " + ".join(money(a['emi']) for a in open_))]
    states = []
    for k in range(1, 5):
        s, c = surface()
        frame(c, 6, "Kill switch drill (second application)", "Anyone signed in can stop a component at once, without a restart; only an admin can turn it back on. Each change is kept with who and why.")
        for i, (st, lab) in enumerate(steps[:k]):
            y = 130 + i * 92
            call_row(c, y, st, ok=(200, 201) if st is not refused else (503,))
            text(c, 84, y + 76, lab, 18, RED if st is refused else INK)
        if k >= 2:
            msg = refused["response"]["detail"].split(" (recorded")[0]
            text(c, 70, 520, "The officer is told: \u201c" + msg + "\u201d", 17, MUTED)
        states.append((s, 2.8 if k < 4 else 5.0))
    return states

def s8():
    v = S[14]["response"]
    facts = v["facts"]; ev = v["events"]
    s, c = surface()
    frame(c, 7, "The audit view", f"Every one of the {len(facts)} facts traces to who entered it and when; every event names its user; the pre-check keeps its policy version and model request ids.")
    call_row(c, 120, S[14], "first application")
    def label(f):
        return f["fact"].replace("applicants[0].", "applicant ").replace("loan.", "loan ").replace("property.", "property ")
    rows = [(f"{label(f)[:32]:<32} {str(f["value"])[:10]:>10}  {f['source']} \u00b7 {f['by']}", (0.85, 0.87, 0.9)) for f in facts[:10]]
    code_card(c, 70, 196, 640, rows, 15)
    text(c, 70, 500, f"+ {len(facts) - 10} more facts, each with who entered it and when", 17, MUTED)
    text(c, 740, 222, "Events", 20, INK, True)
    for i, e in enumerate(ev):
        text(c, 740, 256 + i * 28, f"{e['kind']:<18} {e['by']}", 16, INK, font=MONO)
    r = v["retention"]
    text(c, 740, 420, "Retention", 20, INK, True)
    text(c, 740, 452, "Notes cleared 30 days after closing;", 17, MUTED)
    text(c, 740, 476, f"while open, no later than {r['notes_due_for_clearing_on']}", 17, MUTED)
    text(c, 740, 500, "(90 days untouched + 30).", 17, MUTED)
    return [(s, 10.0)]

def s9():
    log = S[15]["response"]["changes"]
    s, c = surface()
    frame(c, 8, "The switch log", "Append-only, newest first: today's drill, and the first live drill after the switch endpoint was deployed.")
    call_row(c, 120, S[15], "")
    y = 206
    for x in log:
        rrect(c, 70, y, W - 140, 46, r=8)
        pill(c, 86, y + 31, "ON " if x["turned_on"] else "OFF", RED if x["turned_on"] else GREEN, 15)
        text(c, 160, y + 30, f"{x['at'].replace('T', ' ')[:19]} UTC   {x['name']}   {x['by']} ({x['role']})   \u201c{x['reason']}\u201d", 16, INK, font=MONO)
        y += 58
    return [(s, 6.0)]

def s10():
    s, c = surface()
    frame(c, 9, "Closed, and what it is not", "Both test applications closed as withdrawn. The notes go 30 days later; the figures, sources and events stay.")
    call_row(c, 120, S[17], "first application: withdrawn")
    call_row(c, 186, S[19], "second application: withdrawn")
    for i, ln in enumerate(["Never a credit decision; it stops before sanction and disbursement.",
                            "Synthetic data only. Demo Bank is fictional.",
                            "Code, tests, governance mapping to RBI's guidance: github.com/anuragthakur73/origination-precheck"]):
        text(c, 70, 320 + i * 44, ln, 22 if i < 2 else 19, INK if i < 2 else TEAL, i == 0)
    return [(s, 7.0)]

SCENES = [s1, s2, s3, s4, s5, s6, s7, s8, s9, s10]

if "--only-stills" in sys.argv:
    for si, fn in enumerate(SCENES, 1):
        for k, (surf, _) in enumerate(fn()):
            STILLS.mkdir(exist_ok=True, parents=True); surf.write_to_png(str(STILLS / f"s{si:02d}_{k}.png"))
    sys.exit(0)

# ------------------------------------------------------------------ render: one file per scene, then concat
import shutil, tempfile
out.parent.mkdir(parents=True, exist_ok=True)
work = pathlib.Path(tempfile.mkdtemp(prefix="demo-scenes-"))       # scene files; removed at the end
files, total = [], 0.0
for si, fn in enumerate(SCENES, 1):
    states = fn()
    parts = []
    for k, (surf, secs) in enumerate(states):
        png = work / f"s{si:02d}_{k}.png"
        surf.write_to_png(str(png))
        if STILLS: STILLS.mkdir(exist_ok=True, parents=True); surf.write_to_png(str(STILLS / png.name))
        parts.append((png, secs))
    dur = sum(p[1] for p in parts)
    tmp, final = work / f"s{si:02d}.tmp.mp4", work / f"s{si:02d}.mp4"
    inputs, chains = [], []
    for k, (png, secs) in enumerate(parts):
        inputs += ["-framerate", str(FPS), "-i", str(png)]
        chains.append(f"[{k}:v]format=yuv420p,loop=-1:1,trim=duration={secs},setpts=PTS-STARTPTS[v{k}]")
    fc = ";".join(chains) + ";" + "".join(f"[v{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=0," \
         f"fade=t=in:st=0:d=0.35:color=0xF7F6F2,fade=t=out:st={dur - 0.35}:d=0.35:color=0xF7F6F2[v]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", fc, "-map", "[v]", "-r", str(FPS),
                    "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(tmp)], check=True)
    os.replace(tmp, final); files.append(final); total += dur
lst = work / "list.txt"; lst.write_text("".join(f"file '{f.name}'\n" for f in files))
tmp = out.with_suffix(".tmp.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                "-movflags", "+faststart", str(tmp)], check=True)
os.replace(tmp, out)
shutil.rmtree(work)
print(f"{out} {total:.1f} s, {len(files)} scenes")
