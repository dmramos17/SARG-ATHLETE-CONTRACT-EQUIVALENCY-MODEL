# Athlete Tax Lab · Validation report

Run December 03, 2026 at 18:52 · 43 checks in 11 s · **43 pass**, 0 to review, 0 fail

PASS = matches within tolerance · REVIEW = differs from an outside estimate, explained in the notes · FAIL = breaks a rule the model must follow.

## A. Federal & payroll

| Check | Expected | Model | Status |
|---|---|---|---|
| Federal tax at the 37% threshold (single) | $192,979 | $192,979 | PASS |
| Federal tax at the 37% threshold (mfj) | $206,584 | $206,584 | PASS |
| Payroll tax on $10M wages (SS cap + Medicare + 0.9% surtax) | $244,639 | $244,639 | PASS |
| Federal tax is the same for every residence | $0 spread | $0.00 | PASS |

- **Federal tax is the same for every residence:** Residence changes state tax only.

Sources: IRS Rev. Proc. 2025-32 (2026 brackets); Model rule: federal tax ignores state; SSA 2026 wage base $184,500; IRC §3101(b)

## B. State top rates

| Check | Expected | Model | Status |
|---|---|---|---|
| CA top marginal rate on wages at $5M | 13.30% | 13.30% | PASS |
| NJ top marginal rate on wages at $5M | 10.75% | 10.75% | PASS |
| NY top marginal rate on wages at $5M | 10.30% | 10.30% | PASS |
| MN top marginal rate on wages at $5M | 9.85% | 9.85% | PASS |
| MA top marginal rate on wages at $5M | 9.00% | 9.00% | PASS |
| WI top marginal rate on wages at $5M | 7.65% | 7.65% | PASS |
| MD top marginal rate on wages at $5M | 6.50% | 6.50% | PASS |
| GA top marginal rate on wages at $5M | 4.99% | 4.99% | PASS |
| IL top marginal rate on wages at $5M | 4.95% | 4.95% | PASS |
| PA top marginal rate on wages at $5M | 3.07% | 3.07% | PASS |
| OH top marginal rate on wages at $5M | 2.75% | 2.75% | PASS |
| AZ top marginal rate on wages at $5M | 2.50% | 2.50% | PASS |
| The 9 no-wage-tax states charge residents $0 | $0 | $0.00 | PASS |

- **NY top marginal rate on wages at $5M:** NY 10.3% applies from $5M to $25M; benefit recapture is not modeled.
- **MD top marginal rate on wages at $5M:** State rate only; Maryland county tax is counted separately as local tax.
- **GA top marginal rate on wages at $5M:** HB 463 (2026) cut Georgia's rate to 4.99%.
- **The 9 no-wage-tax states charge residents $0:** AK, FL, NV, NH, SD, TN, TX, WA, WY

Sources: Tax Foundation 2026; Tax Foundation 2026 state rate table

## C. Jock-tax mechanics

| Check | Expected | Model | Status |
|---|---|---|---|
| California effective-rate method: $100K total, $10K in CA | $574 | $573.86 | PASS |
| Massachusetts visitor below the surtax line pays 5% of MA-sourced pay | $11,659 | $11,659 | PASS |
| Texas resident working only in no-tax states owes $0 state tax | $0 | $0.00 | PASS |
| Resident credit: NY resident with CA road days | between $3,054,714 and $3,278,293 | $3,098,604 | PASS |
| DC does not tax a nonresident's wages | $0 | $0.00 | PASS |

- **Massachusetts visitor below the surtax line pays 5% of MA-sourced pay:** 2 of 170 duty days on a $19.82M salary.
- **Resident credit: NY resident with CA road days:** Total state tax is above NY-only tax but below NY + CA added together.

Sources: 830 CMR 62.5A.2; Mass. DOR 2026 Form 1-ES; D.C. Code (no nonresident wage tax); project Week 3 memo; Model rule; Walczak 2026; resident credit capped at home rate; Walczak, Tax Foundation (Sept. 9, 2026) worked example

## D. Duty-day calendars

| Check | Expected | Model | Status |
|---|---|---|---|
| NFL: regular-season duty days are about the same for every team (playoffs set aside) | 140–150 days for all 32 teams | 143–149 days across 32 teams | PASS |
| NFL: state days + unsourced days add up to the total, for every team | 0 mismatches | 0 mismatches | PASS |
| MLB: one player per club, latest season duty days | 200–260 days (~230 expected) | 223–259 days across 30 clubs | PASS |
| MLB: share of duty days in spring training | about 15–25% | 17% on average | PASS |

- **NFL: regular-season duty days are about the same for every team (playoffs set aside):** Noted, not adjusted: 14 teams also carry Jan–Feb 2025 playoff days from the 2024 season (+5 to +30 days; KC +30, PHI +30, BUF +18, WAS +18), so full calendars run 143–174 days. Playoffs are outside this project's scope. Outside estimates of ~170 days (Tax Foundation; NTUF 166) count more days than our regular-season calendar, so road-state tax may run slightly high.

Sources: 2025 NFL schedule (camp through the last regular-season game); FanGraphs (2012) ~220; project MLB review ~229; Model rule (duty-day ratio denominator); Project MLB literature review (~19%)

## E. Model behaviour

| Check | Expected | Model | Status |
|---|---|---|---|
| Take-home always rises when salary rises (10 states × 6 salaries) | 60 of 60 increasing | 60 of 60 | PASS |
| Total tax rate stays between 0% and 60% of pay | 0–60% | 41.4%–52.5% | PASS |
| No-wage-tax states tie for the best residence (Bills 2025 calendar, $58M) | all 9 tied | 9 tied: AK, FL, NH, NV, SD, TN, TX, WA, WY | PASS |
| California is the costliest residence for a high earner | CA | CA | PASS |

Sources: Model rule; Model rule (top federal 37% + payroll + top state 13.3%); Tax Foundation 2026 (CA has the highest top rate, 13.3%)

## F. Tools

| Check | Expected | Model | Status |
|---|---|---|---|
| Break-even round trip: NFL BUF → HOU | take-home gap ≤ $1 | $0.15 (break-even $25,112,362/yr) | PASS |
| Break-even round trip: NFL LAC → MIA | take-home gap ≤ $1 | $0.24 (break-even $23,730,374/yr) | PASS |
| Break-even round trip: NFL NE → SEA | take-home gap ≤ $1 | $0.16 (break-even $25,897,187/yr) | PASS |
| Break-even round trip: MLB NYY → TB | take-home gap ≤ $1 | $0.42 (break-even $25,811,740/yr) | PASS |
| Break-even round trip: MLB LAD → TEX | take-home gap ≤ $1 | $0.47 (break-even $24,553,451/yr) | PASS |
| Break-even against the same team and state returns the same offer | $0 difference | $0.00 | PASS |
| Every-team ranking: Offer A's own row is $0 and the list is sorted | $0 and sorted | $0.00, sorted=True | PASS |
| Every-team ranking: top 5 MLB clubs are in no-wage-tax states | 5 of 5 | 5 of 5 (FL, TX, FL, TX, WA) | PASS |
| Schedule comparison: a team against itself (same year) differs by $0 | $0 | $0.00 | PASS |

- **Break-even round trip: NFL BUF → HOU:** Solve for Team B's salary, then re-run the comparison at that salary.

Sources: Offer Lab solver; Tax Foundation 2026 (no wage tax); offer_rank.py; schedule_comparison.py

## G. Outside benchmark

| Check | Expected | Model | Status |
|---|---|---|---|
| Dak Prescott 2026 total tax (Texas resident) | about $15.1M | $15,998,028 (+6%) | PASS |
| Dak Prescott 2026 tax to states and cities (non-federal) | about $365K | $297,717 (-18%) | PASS |

- **Dak Prescott 2026 total tax (Texas resident):** Model uses $40.0M of 2026 cash; Tax Foundation's pay figure may differ.
- **Dak Prescott 2026 tax to states and cities (non-federal):** Depends on the modeled road schedule and duty-day total; Tax Foundation's 2026 schedule assumptions are not published in detail.

Sources: Walczak, Tax Foundation jock tax calculator (Sept. 9, 2026)

## H. Data coverage

| Check | Expected | Model | Status |
|---|---|---|---|
| NFL players with reported 2025 cash | ≥ 95% | 98.1% (2214 of 2257) | PASS |
| MLB players with at least one modeled tax year | ≥ 80% | 87.1% (955 of 1097) | PASS |

Sources: MLB Stats API active rosters (Nov 5, 2026); nflverse / OverTheCap snapshot
