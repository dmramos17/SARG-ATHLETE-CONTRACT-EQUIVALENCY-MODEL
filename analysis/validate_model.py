"""Validation suite for the Athlete Tax Lab model.

Run from the repo root (after building athlete_tax.db):

    python analysis/validate_model.py

It runs every check below against the real engine (the same functions the dashboard
uses) and writes the results to:

    reports/validation_report.csv   one row per check, for spreadsheets
    reports/validation_report.md    a readable summary for the paper and the team

Status values
    PASS    matches the expected value within the stated tolerance
    REVIEW  runs, but differs from an outside estimate by more than the tolerance;
            the gap is explained in the notes (not necessarily an error)
    FAIL    breaks a rule the model must always follow

Groups
    A  Federal and payroll tax vs. IRS / SSA published figures
    B  State top marginal rates vs. Tax Foundation's 2026 table
    C  Jock-tax mechanics vs. regulations and published worked examples
    D  Duty-day calendars (every NFL team, every MLB club)
    E  Model behaviour (monotonic take-home, rate bounds, residence ranking)
    F  Tools: Offer Lab break-even, every-team ranking, schedule comparison
    G  Outside benchmark: Tax Foundation's 2026 jock tax calculator (Dak Prescott)
    H  Data coverage
"""
from __future__ import annotations

import csv
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dashboard.server import calculate  # noqa: E402  (same engine as the dashboard)
from etl.historical_taxes import sync_historical_taxes  # noqa: E402
from etl.duty_days import TaxTables, nonresident_tax  # noqa: E402
from etl.estimated_duty_days import estimate_calendar  # noqa: E402
from etl.offer_lab import catalog, run as run_offer_lab  # noqa: E402
from etl.offer_rank import rank  # noqa: E402
from etl.schedule_comparison import compare as compare_schedules  # noqa: E402
from etl.league_projection import project_player  # noqa: E402
from etl.player_directory import load_directory  # noqa: E402

REPORT_DIR = ROOT / "reports"
NO_TAX = ["AK", "FL", "NV", "NH", "SD", "TN", "TX", "WA", "WY"]
RESULTS: list[dict] = []


def record(group, check, expected, actual, passed, tolerance="", source="", note="", review=False):
    status = "PASS" if passed else ("REVIEW" if review else "FAIL")
    RESULTS.append(dict(group=group, check=check, expected=expected, actual=actual, tolerance=tolerance,
                        status=status, source=source, note=note))


def money(v):
    return f"${v:,.2f}" if abs(v) < 1000 else f"${v:,.0f}"


def calc(residence, salary, days, year=2026, filing="single", unsourced=0):
    return calculate(dict(tax_year=year, residence=residence, filing=filing, salary=salary, days=days,
                          unsourced=unsourced))


def resident_state_tax(state, income):
    """State tax for a resident who works every duty day at home."""
    return calc(state, income, {state: 170})["tax"]["residence_tax"]


# ----------------------------------------------------------------------------- A. federal & payroll
def group_a():
    g = "A. Federal & payroll"
    # IRS Rev. Proc. 2025-32: cumulative tax at the start of the 37% bracket.
    for filing, taxable, deduction, expected in [("single", 640_600, 16_100, 192_979.25),
                                                  ("mfj", 768_700, 32_200, 206_583.50)]:
        r = calc("TX", taxable + deduction, {"TX": 170}, filing=filing)
        fed = r["national"]["federal"]
        record(g, f"Federal tax at the 37% threshold ({filing})", money(expected), money(fed),
               abs(fed - expected) <= 1, "±$1", "IRS Rev. Proc. 2025-32 (2026 brackets)")
    # Social Security wage base and Medicare (SSA / IRC §3101) at $10M wages.
    wages = 10_000_000
    r = calc("TX", wages, {"TX": 170})
    pay = r["national"]["payroll"]["total"]
    expected = 0.062 * 184_500 + 0.0145 * wages + 0.009 * (wages - 200_000)
    record(g, "Payroll tax on $10M wages (SS cap + Medicare + 0.9% surtax)", money(expected), money(pay),
           abs(pay - expected) <= 1, "±$1", "SSA 2026 wage base $184,500; IRC §3101(b)")
    # Federal and payroll tax must not depend on residence.
    days = {"NY": 140, "FL": 10, "CA": 10, "TX": 10}
    feds = {s: calc(s, 30_000_000, days)["national"] for s in ("TX", "CA", "NY", "MA", "FL")}
    spread = max(v["federal"] for v in feds.values()) - min(v["federal"] for v in feds.values())
    record(g, "Federal tax is the same for every residence", "$0 spread", money(spread), spread < 1, "<$1",
           "Model rule: federal tax ignores state", "Residence changes state tax only.")


# ----------------------------------------------------------------------------- B. state top rates
TOP_RATES = {  # Tax Foundation, State Individual Income Tax Rates and Brackets, 2026 (and project memo)
    "CA": 13.3, "NJ": 10.75, "NY": 10.3, "MN": 9.85, "MA": 9.0, "WI": 7.65, "MD": 6.5,
    "GA": 4.99, "IL": 4.95, "PA": 3.07, "OH": 2.75, "AZ": 2.5,
}


def group_b():
    g = "B. State top rates"
    for state, rate in TOP_RATES.items():
        base = 5_000_000
        marginal = (resident_state_tax(state, base + 100_000) - resident_state_tax(state, base)) / 100_000 * 100
        note = ""
        if state == "NY":
            note = "NY 10.3% applies from $5M to $25M; benefit recapture is not modeled."
        if state == "MD":
            note = "State rate only; Maryland county tax is counted separately as local tax."
        if state == "GA":
            note = "HB 463 (2026) cut Georgia's rate to 4.99%."
        record(g, f"{state} top marginal rate on wages at $5M", f"{rate:.2f}%", f"{marginal:.2f}%",
               abs(marginal - rate) <= 0.05, "±0.05 pts", "Tax Foundation 2026 state rate table", note)
    worst = max(abs(resident_state_tax(s, 5_000_000)) for s in NO_TAX)
    record(g, "The 9 no-wage-tax states charge residents $0", "$0", money(worst), worst < 1, "<$1",
           "Tax Foundation 2026", ", ".join(NO_TAX))


# ----------------------------------------------------------------------------- C. jock-tax mechanics
def group_c():
    g = "C. Jock-tax mechanics"
    t = TaxTables(ROOT / "athlete_tax.db")
    ca = nonresident_tax(t, "CA", 100_000, 10_000)
    record(g, "California effective-rate method: $100K total, $10K in CA", "$574", money(ca), abs(ca - 574) <= 1,
           "±$1", "Walczak, Tax Foundation (Sept. 9, 2026) worked example")
    # Massachusetts visitor below the surtax line pays the flat 5% on MA-sourced pay.
    total, sourced = 19_820_000, 19_820_000 * 2 / 170
    ma = nonresident_tax(t, "MA", total, sourced)
    record(g, "Massachusetts visitor below the surtax line pays 5% of MA-sourced pay",
           money(0.05 * sourced), money(ma), abs(ma - 0.05 * sourced) <= 50, "±$50",
           "830 CMR 62.5A.2; Mass. DOR 2026 Form 1-ES", "2 of 170 duty days on a $19.82M salary.")
    # A no-tax resident who works only in no-tax states owes no state tax at all.
    r = calc("TX", 30_000_000, {"TX": 120, "FL": 30, "WA": 20})
    record(g, "Texas resident working only in no-tax states owes $0 state tax", "$0", money(r["tax"]["total"]),
           abs(r["tax"]["total"]) < 1, "<$1", "Model rule")
    # Home-state credit: a New York resident with California days pays at least NY's own tax and less than
    # NY + CA added together (the credit is capped at NY's rate).
    days = {"NY": 160, "CA": 10}
    r = calc("NY", 30_000_000, days)
    ny_only = calc("NY", 30_000_000, {"NY": 170})["tax"]["total"]
    ca_part = sum((r["tax"].get("nonresident") or {}).values())
    ok = ny_only - 1 <= r["tax"]["total"] < ny_only + ca_part
    record(g, "Resident credit: NY resident with CA road days", f"between {money(ny_only)} and {money(ny_only + ca_part)}",
           money(r["tax"]["total"]), ok, "range", "Walczak 2026; resident credit capped at home rate",
           "Total state tax is above NY-only tax but below NY + CA added together.")
    # DC cannot tax nonresidents' wages.
    r = calc("TX", 30_000_000, {"TX": 160, "DC": 10})
    record(g, "DC does not tax a nonresident's wages", "$0", money(r["tax"]["total"]), abs(r["tax"]["total"]) < 1,
           "<$1", "D.C. Code (no nonresident wage tax); project Week 3 memo")


# ----------------------------------------------------------------------------- D. duty-day calendars
def group_d():
    g = "D. Duty-day calendars"
    nfl = catalog()["teams"]["NFL"]
    totals, regular, playoff, mismatched = [], [], [], []
    for team in nfl:
        cal = estimate_calendar(team["id"])
        days = cal["calendar"]
        counted = sum(cal["state_days"].values()) + cal["unsourced_days"]
        totals.append((team["code"], cal["total_days"]))
        if counted != cal["total_days"] or len(days) != cal["total_days"]:
            mismatched.append(team["code"])
        # Playoff days = Jan-Feb 2025 days after the team's last regular-season game of the 2024 season.
        early = [d for d in days if d["date"] < "2025-03-01"]
        last_reg = max((d["date"] for d in early if "REG" in str(d["event"])), default="")
        extra = sum(1 for d in early if d["date"] > last_reg)
        regular.append(cal["total_days"] - extra)
        if extra:
            playoff.append((team["code"], extra))
    lo, hi = min(regular), max(regular)
    p_lo, p_hi = min(t for _, t in totals), max(t for _, t in totals)
    playoff.sort(key=lambda x: -x[1])
    record(g, "NFL: regular-season duty days are about the same for every team (playoffs set aside)",
           "140–150 days for all 32 teams", f"{lo}–{hi} days across {len(regular)} teams",
           140 <= lo and hi <= 150, "140–150", "2025 NFL schedule (camp through the last regular-season game)",
           f"Noted, not adjusted: {len(playoff)} teams also carry Jan–Feb 2025 playoff days from the 2024 season "
           f"(+{min(t for _, t in playoff)} to +{max(t for _, t in playoff)} days; "
           + ", ".join(f"{c} +{t}" for c, t in playoff[:4]) + "), so full calendars run "
           f"{p_lo}–{p_hi} days. Playoffs are outside this project's scope. Outside estimates of ~170 days "
           "(Tax Foundation; NTUF 166) count more days than our regular-season calendar, so road-state tax "
           "may run slightly high.")
    record(g, "NFL: state days + unsourced days add up to the total, for every team", "0 mismatches",
           f"{len(mismatched)} mismatches", not mismatched, "exact", "Model rule (duty-day ratio denominator)",
           ", ".join(mismatched))
    from dashboard.server import mlb_estimate  # imported here: only needed for MLB
    from etl.mlb_interface import catalog as mlb_catalog
    players = mlb_catalog()["players"]
    by_team = {}
    for p in players:
        if p.get("tax_years") and p["team_code"] not in by_team:
            by_team[p["team_code"]] = p
    totals, spring, bad = [], [], []
    for code, p in sorted(by_team.items()):
        try:
            r = mlb_estimate(calculate, p["id"], p["base_state"] or "NY")
        except Exception as error:  # a club whose sample player cannot be estimated
            bad.append(f"{code} ({error})")
            continue
        season = max((a for a in r["annual"] if a.get("calendar")), key=lambda a: a["year"], default=None)
        if not season:
            continue
        totals.append((code, season["duty_days"]))
        # Spring training = duty days before the regular season (2026 Opening Day was March 25-26).
        spring.append(sum(1 for d in season["calendar"] if d["date"] < f"{season['year']}-03-25") / season["duty_days"])
    if totals:
        lo, hi = min(t for _, t in totals), max(t for _, t in totals)
        record(g, "MLB: one player per club, latest season duty days", "200–260 days (~230 expected)",
               f"{lo}–{hi} days across {len(totals)} clubs", 200 <= lo and hi <= 260, "200–260",
               "FanGraphs (2012) ~220; project MLB review ~229", "; ".join(bad))
        share = sum(spring) / len(spring) * 100
        record(g, "MLB: share of duty days in spring training", "about 15–25%", f"{share:.0f}% on average",
               15 <= share <= 25, "15–25%", "Project MLB literature review (~19%)")


# ----------------------------------------------------------------------------- E. model behaviour
def group_e():
    g = "E. Model behaviour"
    days = {"NY": 138, "MA": 4, "MO": 2, "IL": 2, "FL": 4, "NJ": 2, "GA": 2, "NC": 2, "TX": 2, "PA": 2, "OH": 2}
    salaries = [1e6, 5e6, 10e6, 20e6, 40e6, 60e6]
    broken = []
    worst_rate, best_rate = 0, 100
    for state in ["TX", "FL", "NY", "CA", "MA", "NJ", "PA", "IL", "OH", "WA"]:
        prev = -1
        for s in salaries:
            r = calc(state, s, days)
            if r["remaining"] <= prev:
                broken.append(f"{state} at {money(s)}")
            prev = r["remaining"]
            rate = r["total_tax"] / s * 100
            worst_rate, best_rate = max(worst_rate, rate), min(best_rate, rate)
    record(g, "Take-home always rises when salary rises (10 states × 6 salaries)", "60 of 60 increasing",
           f"{60 - len(broken)} of 60", not broken, "all", "Model rule", "; ".join(broken))
    record(g, "Total tax rate stays between 0% and 60% of pay", "0–60%", f"{best_rate:.1f}%–{worst_rate:.1f}%",
           0 <= best_rate and worst_rate <= 60, "0–60%", "Model rule (top federal 37% + payroll + top state 13.3%)")
    takehome = {s: calc(s, 58_000_000, days)["remaining"] for s in [*NO_TAX, "CA", "NY", "HI", "NJ", "MA"]}
    best = max(takehome.values())
    tied = sorted(s for s in NO_TAX if abs(takehome[s] - best) < 1)
    record(g, "No-wage-tax states tie for the best residence (Bills 2025 calendar, $58M)", "all 9 tied",
           f"{len(tied)} tied: {', '.join(tied)}", len(tied) == 9, "exact", "Model rule")
    worst = min(takehome, key=takehome.get)
    record(g, "California is the costliest residence for a high earner", "CA", worst, worst == "CA", "exact",
           "Tax Foundation 2026 (CA has the highest top rate, 13.3%)")


# ----------------------------------------------------------------------------- F. tools
def group_f():
    g = "F. Tools"
    nfl = {t["code"]: t["id"] for t in catalog()["teams"]["NFL"]}
    mlb = {t["code"]: t["id"] for t in catalog()["teams"]["MLB"]}
    pairs = [("NFL", "BUF", "NY", "HOU"), ("NFL", "LAC", "CA", "MIA"), ("NFL", "NE", "MA", "SEA"),
             ("MLB", "NYY", "NY", "TB"), ("MLB", "LAD", "CA", "TEX")]
    for league, a, res, b in pairs:
        ids = nfl if league == "NFL" else mlb
        base = dict(league=league, start_year=2027, filing="single",
                    offer_a=dict(team_id=ids[a], residence=res, annual_salaries=[30_000_000] * 3),
                    offer_b=dict(team_id=ids[b]))
        solved = run_offer_lab(calculate, dict(base, mode="breakeven"))
        needed = solved["solver"]["required_gross"]
        check = run_offer_lab(calculate, dict(base, mode="compare",
                                              offer_b=dict(team_id=ids[b], annual_salaries=[needed / 3] * 3)))
        gap = check["take_home_difference"]
        record(g, f"Break-even round trip: {league} {a} → {b}", "take-home gap ≤ $1",
               f"{money(gap)} (break-even {money(needed / 3)}/yr)", abs(gap) <= 1, "±$1",
               "Offer Lab solver", "Solve for Team B's salary, then re-run the comparison at that salary."
               if a == "BUF" else "")
    same = run_offer_lab(calculate, dict(league="NFL", start_year=2027, mode="breakeven", filing="single",
                                         offer_a=dict(team_id=nfl["BUF"], residence="NY", annual_salaries=[30_000_000] * 3),
                                         offer_b=dict(team_id=nfl["BUF"], residence="NY")))
    diff = same["solver"]["required_gross"] - 90_000_000
    record(g, "Break-even against the same team and state returns the same offer", "$0 difference", money(diff),
           abs(diff) <= 1, "±$1", "Offer Lab solver")
    r = rank(calculate, dict(league="MLB", start_year=2027,
                             offer_a=dict(team_id=mlb["NYY"], annual_salaries=[20_000_000] * 3)))
    ref = [x for x in r["rows"] if x["is_reference"]][0]
    ordered = all(r["rows"][i]["take_home"] >= r["rows"][i + 1]["take_home"] - 0.01 for i in range(len(r["rows"]) - 1))
    record(g, "Every-team ranking: Offer A's own row is $0 and the list is sorted", "$0 and sorted",
           f"{money(ref['take_home_difference'])}, sorted={ordered}",
           abs(ref["take_home_difference"]) < 1 and ordered, "exact", "offer_rank.py")
    top5 = [x["residence"] for x in r["rows"][:5]]
    record(g, "Every-team ranking: top 5 MLB clubs are in no-wage-tax states", "5 of 5",
           f"{sum(s in NO_TAX for s in top5)} of 5 ({', '.join(top5)})", all(s in NO_TAX for s in top5), "5 of 5",
           "Tax Foundation 2026 (no wage tax)")
    s = compare_schedules(calculate, nfl["BUF"], "NY", 20_000_000, nfl["BUF"], 2025, "same", "actual")
    record(g, "Schedule comparison: a team against itself (same year) differs by $0", "$0",
           money(s["difference"]), abs(s["difference"]) < 1, "<$1", "schedule_comparison.py")


# ----------------------------------------------------------------------------- G. outside benchmark
def group_g():
    g = "G. Outside benchmark"
    p = project_player(calculate, "00-0033077", residence="TX")
    year = next(a for a in p["annual"] if a["year"] == 2026)
    total = year["federal"] + year["payroll"] + year["state"] + (year.get("local") or 0)
    non_federal = year["state"] + (year.get("local") or 0)
    src = "Walczak, Tax Foundation jock tax calculator (Sept. 9, 2026)"
    record(g, "Dak Prescott 2026 total tax (Texas resident)", "about $15.1M",
           f"{money(total)} ({(total / 15.1e6 - 1) * 100:+.0f}%)",
           abs(total - 15.1e6) / 15.1e6 <= 0.10, "±10%", src,
           f"Model uses ${year['cash'] / 1e6:.1f}M of 2026 cash; Tax Foundation's pay figure may differ.", review=True)
    record(g, "Dak Prescott 2026 tax to states and cities (non-federal)", "about $365K",
           f"{money(non_federal)} ({(non_federal / 365_000 - 1) * 100:+.0f}%)",
           abs(non_federal - 365_000) / 365_000 <= 0.25, "±25%", src,
           "Depends on the modeled road schedule and duty-day total; Tax Foundation's 2026 schedule "
           "assumptions are not published in detail.", review=True)


# ----------------------------------------------------------------------------- H. coverage
def group_h():
    g = "H. Data coverage"
    d = load_directory()
    meta = d["metadata"] if isinstance(d, dict) and "metadata" in d else {}
    if meta:
        share = meta.get("cash_count", 0) / meta.get("player_count", 1) * 100
        record(g, "NFL players with reported 2025 cash", "≥ 95%", f"{share:.1f}% ({meta.get('cash_count')} of {meta.get('player_count')})",
               share >= 95, "≥ 95%", "nflverse / OverTheCap snapshot")
    from etl.mlb_interface import catalog as mlb_catalog
    players = mlb_catalog()["players"]
    with_years = sum(1 for p in players if p.get("tax_years"))
    share = with_years / len(players) * 100
    record(g, "MLB players with at least one modeled tax year", "≥ 80%", f"{share:.1f}% ({with_years} of {len(players)})",
           share >= 80, "≥ 80%", "MLB Stats API active rosters (Nov 5, 2026)")


def write_reports(started):
    REPORT_DIR.mkdir(exist_ok=True)
    fields = ["group", "check", "expected", "actual", "tolerance", "status", "source", "note"]
    with open(REPORT_DIR / "validation_report.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(RESULTS)
    counts = {s: sum(r["status"] == s for r in RESULTS) for s in ("PASS", "REVIEW", "FAIL")}
    lines = [f"# Athlete Tax Lab · Validation report",
             "",
             f"Run {datetime.now():%B %d, %Y at %H:%M} · {len(RESULTS)} checks in {time.time() - started:.0f} s · "
             f"**{counts['PASS']} pass**, {counts['REVIEW']} to review, {counts['FAIL']} fail",
             "",
             "PASS = matches within tolerance · REVIEW = differs from an outside estimate, explained in the notes · "
             "FAIL = breaks a rule the model must follow.",
             ""]
    for group in dict.fromkeys(r["group"] for r in RESULTS):
        lines += [f"## {group}", "", "| Check | Expected | Model | Status |", "|---|---|---|---|"]
        for r in (x for x in RESULTS if x["group"] == group):
            lines.append(f"| {r['check']} | {r['expected']} | {r['actual']} | {r['status']} |")
        notes = [f"- **{r['check']}:** {r['note']}" for r in RESULTS if r["group"] == group and r["note"]]
        sources = sorted({r["source"] for r in RESULTS if r["group"] == group and r["source"]})
        if notes:
            lines += ["", *notes]
        lines += ["", "Sources: " + "; ".join(sources), ""]
    (REPORT_DIR / "validation_report.md").write_text("\n".join(lines), encoding="utf-8")
    return counts


def main():
    started = time.time()
    sync_historical_taxes()
    for name, fn in [("A", group_a), ("B", group_b), ("C", group_c), ("D", group_d), ("E", group_e),
                     ("F", group_f), ("G", group_g), ("H", group_h)]:
        before = len(RESULTS)
        try:
            fn()
        except Exception as error:  # report a crashed group instead of stopping the whole run
            record(f"{name}. (group error)", f"Group {name} could not finish", "runs", repr(error), False)
        print(f"Group {name}: {len(RESULTS) - before} checks")
    counts = write_reports(started)
    print(f"\n{len(RESULTS)} checks · {counts['PASS']} pass · {counts['REVIEW']} review · {counts['FAIL']} fail")
    for r in RESULTS:
        if r["status"] != "PASS":
            print(f"  {r['status']:6} {r['check']}: expected {r['expected']}, model {r['actual']}")
    print(f"\nWrote {REPORT_DIR / 'validation_report.csv'} and {REPORT_DIR / 'validation_report.md'}")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())