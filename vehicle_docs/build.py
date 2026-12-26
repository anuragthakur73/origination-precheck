# Synthetic registration certificates of cars, with known contents (phase 5, ADR-036). Every number and name is invented, and every page says so.
#
# run: python -m vehicle_docs.build     writes vehicle_docs/files/*.pdf and vehicle_docs/expected.json
#
#   form23, card      the two layouts precheck/rc.py was written on: the rows of Form 23 (Central Motor Vehicles Rules), and the short form on a smart card's printout
#   app, letterhead   drawn after the rules were frozen (rc-text-v1), to see how they do on a layout they were not written on
import io, json, pathlib

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "files"
OURS = {"chassis": "MZ9SPEC1TEST00001", "engine": "SP12T0000001", "made": "2027-03", "valid_to": "2042-04-04", "financier": "Demo Bank"}
CARS = {"good": OURS, "other_lender": OURS | {"financier": "Sample Finance Ltd"}, "no_charge": OURS | {"financier": "none"},
        "other_car": OURS | {"chassis": "MZ9SPEC1TEST00077", "engine": "SP12T0000077"}}
MONTHS = "January February March April May June July August September October November December".split()

def _dmy(iso, sep="/"):
    return sep.join(reversed(iso.split("-")))

def form23(c, v):
    y, m = v["made"].split("-")
    c.setFont("Helvetica-Bold", 13); c.drawString(230, 800, "FORM 23"); c.drawString(170, 780, "CERTIFICATE OF REGISTRATION")
    c.setFont("Helvetica", 10)
    rows = [("Registration Number", "ZZ 00 AA 0000"), ("Name of Registered Owner", "SPECIMEN OWNER"), ("1. Class of vehicle", "Motor Car"), ("2. Maker's name", "Example Motors"),
            ("4. Month and year of manufacture", f"{MONTHS[int(m) - 1]} {y}"), ("5. Number of cylinders", "4"), ("6. Chassis Number", v["chassis"]), ("7. Engine number", v["engine"]),
            ("8. Fuel used in the engine", "Petrol"), ("13. Seating capacity (including driver)", "5")]
    for i, (a, b) in enumerate(rows):
        c.drawString(50, 745 - 20 * i, a); c.drawString(300, 745 - 20 * i, b)
    c.drawString(50, 520, f"This certificate is valid from 05/04/2027 to {_dmy(v['valid_to'])}")
    c.drawString(50, 500, "Note: The motor vehicle above described is"); c.drawString(50, 480, "(iii) Subject to Hypothecation in favour of " + ("Nil" if v["financier"] == "none" else v["financier"]))

def card(c, v):
    y, m = v["made"].split("-")
    c.setFont("Helvetica-Bold", 12); c.drawString(60, 800, "Registration Certificate (specimen card)")
    c.setFont("Helvetica", 9)
    left = [("Regn. No", "ZZ00AA0000"), ("Chassis No", v["chassis"]), ("Engine No", v["engine"]), ("Owner Name", "SPECIMEN OWNER")]
    right = [("Mfg Date", f"{m}/{y}"), ("Regn. Validity", _dmy(v["valid_to"], "-")), ("Colour", "White"), ("Financier", "NIL" if v["financier"] == "none" else v["financier"].upper())]
    for x, rows in ((60, left), (320, right)):
        for i, (a, b) in enumerate(rows):
            c.drawString(x, 770 - 22 * i, f"{a}: {b}")

# ------------------------------------------------------------------ drawn after the rules were frozen
def app(c, v):
    """A phone app's printout: a small label with its value under it, two columns."""
    y, m = v["made"].split("-")
    c.setFont("Helvetica-Bold", 14); c.drawString(50, 800, "Vehicle Registration Certificate")
    cells = [("Registration No.", "ZZ00AA0000"), ("Owner Name", "SPECIMEN OWNER"), ("Chassis No.", v["chassis"]), ("Engine / Motor No.", v["engine"]), ("Fuel", "PETROL"),
             ("Month & Year of Mfg.", f"{m}-{y}"), ("Registration Valid Upto", f"{_dmy(v['valid_to']).split('/')[0]}-{MONTHS[int(v['valid_to'][5:7]) - 1][:3]}-{v['valid_to'][:4]}"),
             ("Hypothecated To", "NA" if v["financier"] == "none" else f"{v['financier'].upper()}")]
    for i, (a, b) in enumerate(cells):
        x, top = 50 + 270 * (i % 2), 760 - 52 * (i // 2)
        c.setFont("Helvetica", 8); c.drawString(x, top, a)
        c.setFont("Helvetica-Bold", 11); c.drawString(x, top - 14, b)

def letterhead(c, v):
    """An office's extract: label, a colon in its own column, value; some labels in other words."""
    y, m = v["made"].split("-")
    c.setFont("Helvetica-Bold", 12); c.drawString(150, 800, "OFFICE OF THE REGISTERING AUTHORITY"); c.drawString(170, 782, "Certificate of Registration (extract)")
    c.setFont("Helvetica", 10)
    rows = [("Regd. No.", "ZZ-00-AA-0000"), ("Regd. Owner", "SPECIMEN OWNER"), ("Maker", "Example Motors"), ("Chassis Number", v["chassis"]), ("Engine Number", v["engine"]),
            ("Date of Mfg.", f"{MONTHS[int(m) - 1][:3].upper()}-{y}"), ("Colour", "Grey"), ("Valid up to", _dmy(v["valid_to"], ".")),
            ("Name of Financier", "None" if v["financier"] == "none" else f"M/s {v['financier']}")]
    for i, (a, b) in enumerate(rows):
        c.drawString(70, 740 - 19 * i, a); c.drawString(230, 740 - 19 * i, ":"); c.drawString(250, 740 - 19 * i, b)

LAYOUTS = {"form23": form23, "card": card, "app": app, "letterhead": letterhead}

def pdf(draw, v) -> bytes:
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=(595, 842), invariant=1)
    draw(c, v)
    c.setFont("Helvetica", 8); c.drawString(50, 40, "SYNTHETIC SPECIMEN. Not a real certificate.")
    c.save()
    return b.getvalue()

def main():
    FILES.mkdir(exist_ok=True)
    out = {}
    for name, draw in LAYOUTS.items():
        for car, v in CARS.items():
            (FILES / f"{name}-{car}.pdf").write_bytes(pdf(draw, v))
            out[f"{name}-{car}.pdf"] = v
    (ROOT / "expected.json").write_text(json.dumps({"synthetic": True, "files": out}, indent=1) + "\n", encoding="utf-8", newline="\n")

if __name__ == "__main__":
    main()
