# Consistency checks: two facts on an application that can't both be right (21 Dec 2026, ADR-022). Fixed rules, no model.
# Written for the three disagreements the completeness agent missed in two or three of three runs (ADR-020 decision 34);
# Anurag chose rules over another agent version. Each finding is the officer's: correct a figure, or mark the finding
# checked with a reason (application.clear_check). Until then the application can't go to its pre-check, as with an
# undecided bureau report.
#   same_documents     an applicant's confirmed slip or return repeats another applicant's, figure for figure
#   value_vs_cost      the property's market value and its cost differ RATIO times or more (a digit lost or added)
#   price_vs_loan      the loan is RATIO times the vehicle's ex-showroom price or more
# Second set (21 Dec 2026, Anurag chose from Claude's list of 25 pairs; ADR-022 addendum). The five pairs the agent caught
# in all three v5 runs (#1-5) stay with the agent. #16, #17 and #20 were already rules; #19 (a return filed before its
# assessment year) is already a stop in documents.py (filed_date).
#   car:      insurance_vs_price (#6), road_tax_vs_price (#7), registration_vs_price (#8), addon_vs_price (#9)
#   property: stamp_duty_vs_cost (#10), lap_loan_vs_value (#11), plot_vs_value (#12), age_under_construction (#13),
#             building_life (#14), rent_vs_value (#15)
#   applicant: joined_before_14 (#18), emis_vs_income (#21), card_vs_income (#22), business_vs_age (#23),
#             itr_years_vs_business (#24), loan_emi_vs_income (#25)
# #21, #22 and #25 sit next to FOIR, a policy check the engine runs. Their line is RATIO times the monthly income, so they
# catch a digit error and nothing an affordability judgement would: an EMI of 60% of income is the engine's to decide.
# Every line is Claude's proposal, accepted by Anurag as proposed (21 Dec 2026); none is set from bank data.
import datetime, hashlib, json
from precheck.engine import emi
from precheck.report import rupees

RATIO = 5
CAR_SHARE = {"insurance_first_year": ("insurance_vs_price", 50, "first-year insurance"),       # % of ex-showroom
             "road_tax": ("road_tax_vs_price", 50, "road tax"),
             "registration": ("registration_vs_price", 20, "registration"),
             "accessories": ("addon_vs_price", 50, "accessories"),
             "extended_warranty": ("addon_vs_price", 50, "extended warranty")}
STAMP_PCT = (2, 20)            # stamp duty and registration together, % of cost, when any is paid. 0 is not checked:
                               # building on land already owned pays none (golden F53, F54)
LIFE_YEARS = 100               # building age + residual life
RENT_PCT = 50                  # a year's rent, % of market value
WORK_AGE = 14                  # joining a job before this age
BUSINESS_AGE = 18              # running a business before this age

def _fp(*values) -> str:
    """What a clearance was given for: if any of these values changes, the finding is new."""
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()[:16]

def _monthly(a: dict) -> float | None:
    """The applicant's monthly income as the file gives it: take-home, or the latest return's income / 12."""
    if a.get("net_monthly_income"):
        return a["net_monthly_income"]
    if a.get("annual_income_itr"):
        return a["annual_income_itr"] / 12
    return None

def _years_before(d: datetime.date, years: int) -> datetime.date:
    try:
        return d.replace(year=d.year - years)
    except ValueError:                                               # 29 February
        return d.replace(year=d.year - years, day=28)

def findings(app) -> list[dict]:
    """Every finding on the application as it stands: {item, check, where, text, fingerprint}. Figures in the text are
    the file's own; no names (employers are never quoted)."""
    out, lf = [], app.loan_file
    confirmed = [d for d in app.documents if d.confirmed is not None]
    flagged = set()
    for d in confirmed:                                              # later applicant against earlier ones
        for e in confirmed:
            if e.applicant < d.applicant and e.type == d.type and d.applicant not in flagged \
                    and e.confirmed.model_dump(mode="json") == d.confirmed.model_dump(mode="json"):
                flagged.add(d.applicant)
                out.append({"item": f"check:{d.applicant}:same_documents", "check": "same_documents",
                            "where": [d.id, e.id],
                            "text": f"applicant {d.applicant}'s {d.type.replace('_', ' ')} {d.id} repeats applicant "
                                    f"{e.applicant}'s {e.id} figure for figure: the same document twice?",
                            "fingerprint": _fp(d.id, e.id, d.confirmed.model_dump(mode="json"))})
    prop = lf.get("property") or {}
    cost, value = prop.get("cost"), prop.get("market_value")
    if cost and value and max(cost, value) >= RATIO * min(cost, value):
        out.append({"item": "check:property.market_value", "check": "value_vs_cost",
                    "where": ["property.market_value", "property.cost"],
                    "text": f"market value {rupees(value)} against a cost of {rupees(cost)}: {max(cost, value) / min(cost, value):.0f} "
                            "times apart; a digit lost or added?",
                    "fingerprint": _fp(cost, value)})
    price, amount = (lf.get("vehicle") or {}).get("ex_showroom"), (lf.get("loan") or {}).get("amount")
    if price and amount and amount >= RATIO * price:
        out.append({"item": "check:vehicle.ex_showroom", "check": "price_vs_loan",
                    "where": ["vehicle.ex_showroom", "loan.amount"],
                    "text": f"loan {rupees(amount)} against an ex-showroom price of {rupees(price)}: {amount / price:.0f} times "
                            "the price; a digit lost?",
                    "fingerprint": _fp(price, amount)})
    suspect = any(f["check"] == "price_vs_loan" for f in out)       # the price itself is in doubt: its shares say no more
    out += ([] if suspect else _car(lf)) + _property(lf) + _applicants(app, lf)
    return out

def _f(item, check, where, text, *values):
    return {"item": item, "check": check, "where": where, "text": text, "fingerprint": _fp(*values)}

def _car(lf) -> list[dict]:
    v, out = lf.get("vehicle") or {}, []
    price = v.get("ex_showroom")
    if not price:
        return out
    for field, (check, pct, name) in CAR_SHARE.items():
        x = v.get(field)
        if x and x * 100 > pct * price:
            out.append(_f(f"check:vehicle.{field}", check, [f"vehicle.{field}", "vehicle.ex_showroom"],
                          f"{name} {rupees(x)} against an ex-showroom price of {rupees(price)}: {x * 100 / price:.0f}% "
                          f"of the price, above {pct}%; a digit added?", field, x, price))
    return out

def _property(lf) -> list[dict]:
    p, loan, out = lf.get("property") or {}, lf.get("loan") or {}, []
    cost, value, sd = p.get("cost"), p.get("market_value"), p.get("stamp_duty_registration")
    if cost and sd and not STAMP_PCT[0] * cost <= sd * 100 <= STAMP_PCT[1] * cost:
        out.append(_f("check:property.stamp_duty_registration", "stamp_duty_vs_cost",
                      ["property.stamp_duty_registration", "property.cost"],
                      f"stamp duty and registration {rupees(sd)} against a cost of {rupees(cost)}: {sd * 100 / cost:.1f}% "
                      f"of the cost, outside {STAMP_PCT[0]}-{STAMP_PCT[1]}%; a digit lost or added?", sd, cost))
    amount = loan.get("amount")
    if lf.get("product") == "lap" and value and amount and amount >= RATIO * value:
        out.append(_f("check:property.market_value", "lap_loan_vs_value", ["loan.amount", "property.market_value"],
                      f"loan {rupees(amount)} against a market value of {rupees(value)}: {amount / value:.0f} times the "
                      "value; a digit lost?", "lap", amount, value))
    plot, build = p.get("plot_price"), p.get("construction_estimate")
    if value and plot and build and max(plot + build, value) >= RATIO * min(plot + build, value):
        out.append(_f("check:property.construction_estimate", "plot_vs_value",
                      ["property.plot_price", "property.construction_estimate", "property.market_value"],
                      f"plot {rupees(plot)} and construction {rupees(build)} against a market value of {rupees(value)}: "
                      f"{max(plot + build, value) / min(plot + build, value):.0f} times apart; a digit lost or added?",
                      plot, build, value))
    age, life = p.get("building_age_years"), p.get("residual_life_years")
    if p.get("under_construction") and age:
        out.append(_f("check:property.building_age_years", "age_under_construction",
                      ["property.building_age_years", "property.under_construction"],
                      f"the building is under construction but {age} years old: which is right?", age))
    if age is not None and life is not None and age + life > LIFE_YEARS:
        out.append(_f("check:property.residual_life_years", "building_life",
                      ["property.building_age_years", "property.residual_life_years"],
                      f"building age {age} and residual life {life} years: {age + life} years in all, above "
                      f"{LIFE_YEARS}; a digit added?", age, life))
    rent = p.get("rental_income_monthly")
    if rent and value and rent * 12 * 100 > RENT_PCT * value:
        out.append(_f("check:property.rental_income_monthly", "rent_vs_value",
                      ["property.rental_income_monthly", "property.market_value"],
                      f"rent {rupees(rent)} a month against a market value of {rupees(value)}: a year's rent is "
                      f"{rent * 12 * 100 / value:.0f}% of the value, above {RENT_PCT}%; a digit added?", rent, value))
    return out

def _applicants(app, lf) -> list[dict]:
    out, apps = [], lf.get("applicants") or []
    as_on = datetime.date.fromisoformat(str(lf["as_on"]))
    for i, a in enumerate(apps):
        age, monthly = a.get("age"), _monthly(a)
        joined = [d for d in app.documents if d.applicant == i and d.type == "salary_slip" and d.confirmed is not None
                  and d.confirmed.date_of_joining]
        if age is not None and joined:
            first = min(joined, key=lambda d: d.confirmed.date_of_joining)
            doj = first.confirmed.date_of_joining
            if doj <= _years_before(as_on, age - (WORK_AGE - 1)):       # surely before the 14th birthday
                out.append(_f(f"check:applicants[{i}].age", "joined_before_14", [f"applicants[{i}].age", first.id],
                              f"slip {first.id} gives a joining date of {doj}, before applicant {i}'s {WORK_AGE}th "
                              f"birthday at age {age}: is the age or the date wrong?", age, str(doj), first.id))
        emis, card = a.get("existing_emis"), a.get("card_outstanding")
        if monthly and emis and emis >= RATIO * monthly:
            out.append(_f(f"check:applicants[{i}].existing_emis", "emis_vs_income",
                          [f"applicants[{i}].existing_emis", f"applicants[{i}].income"],
                          f"applicant {i}'s existing EMIs {rupees(emis)} a month against an income of {rupees(monthly)} "
                          f"a month: {emis / monthly:.0f} times the income; a digit added?", emis, monthly))
        if monthly and card and card >= RATIO * monthly:
            out.append(_f(f"check:applicants[{i}].card_outstanding", "card_vs_income",
                          [f"applicants[{i}].card_outstanding", f"applicants[{i}].income"],
                          f"applicant {i}'s card outstanding {rupees(card)} against an income of {rupees(monthly)} a "
                          f"month: {card / monthly:.0f} times the monthly income; a digit added?", card, monthly))
        vintage, itrs = a.get("business_vintage_years"), a.get("itr_years")
        if age is not None and vintage is not None and age - vintage < BUSINESS_AGE:
            out.append(_f(f"check:applicants[{i}].business_vintage_years", "business_vs_age",
                          [f"applicants[{i}].business_vintage_years", f"applicants[{i}].age"],
                          f"applicant {i} is {age} with a business of {vintage:g} years: started at {age - vintage:g}, "
                          f"before {BUSINESS_AGE}; is the age or the vintage wrong?", age, vintage))
        if vintage is not None and itrs is not None and itrs > vintage + 1:
            out.append(_f(f"check:applicants[{i}].itr_years", "itr_years_vs_business",
                          [f"applicants[{i}].itr_years", f"applicants[{i}].business_vintage_years"],
                          f"applicant {i} has {itrs} years of returns on file for a business of {vintage:g} years: more "
                          "returns than years in business?", itrs, vintage))
    loan = lf.get("loan") or {}
    amount, rate, months = loan.get("amount"), loan.get("rate_pa"), loan.get("tenure_months")
    income = sum(m for a in apps if a.get("income_counted", True) and (m := _monthly(a)))
    if amount and rate and months and income:
        e = emi(amount, rate, months)
        if e >= RATIO * income:
            out.append(_f("check:loan.amount", "loan_emi_vs_income", ["loan.amount", "applicants.income"],
                          f"the loan's EMI {rupees(e)} a month ({rupees(amount)} over {months} months at {rate:g}%) "
                          f"against an income of {rupees(income)} a month: {e / income:.0f} times the income; a digit "
                          "added?", amount, rate, months, income))
    return out
