## Play 1: empty seat

**Works as intended?** Not proven, and not safe to send from yet. It has never produced a live row (one snapshot exists), and two paths produce a false "X left" pitch.
**Biggest risk:** the play can email the person who just left, or claim a departure when Apollo's answer proves nothing.
**Biggest cheap win:** tighten `watch.confirm` (#2, #3), then pass the departed person's name to the person step (#1). A few lines, no new spend.

"Repro" means I ran it with fake provider answers in a temp folder: no treg calls, no repo edits. `runner.py`, `cli.py` and `treg.py` are being edited in the working tree, so their line numbers refer to commit 028d5b8.

| # | Sev | Type | Finding | Evidence | Smallest fix |
|---|---|---|---|---|---|
| 1 | high | defect | The contact can be the leaver. `left_name` only goes into the signal text, and people finders hold stale employers. Repro: "Allen Gone" left and was pitched "Saw your Head of IT moved on". | p1:62-66; runner:140; spine.person:52-65 | Put `left_name` and LinkedIn URL on the target; `person()` skips that person |
| 2 | high | defect | An empty enrich answer counts as a confirmed departure. Repro: `person: None` returns a dict, so the company is pitched. | watch:162-168 | Return None when `person` is empty |
| 3 | high | defect | An alias domain counts as a departure. The employer name is compared only when Apollo gives no domain. Repro: watchlist `getacme.com`, Apollo `acme.com`, both "Acme" → "left, now at Acme". | watch:165 | Still employed if domain **or** normalised name matches |
| 4 | high | defect | The date is when Apollo noticed, not when they left, so "at most one snapshot interval" is unproven. 41 of 249 rows were last refreshed before December, the oldest in May. | p1:5-6, 64-65; leaders CSV `last_refreshed_at` | Read the old job's `end_date` from the enrich already paid for (`arrival_detail` reads `employment_history` there). The maximum age is the owner's call. |
| 5 | high | defect | One failure in discovery loses the run. A `TregError` or budget stop inside `find` or `check` exits before `targets` is written. Repro: no output files in either case. An uncaught `TregError` also stops `week mon` before play 2. README says a capped run "keeps what it has". | runner:113-128; cli:47; p1:58 | Catch `TregError` per candidate; on `BudgetExceeded`, return the targets found so far |
| 6 | high | defect | Departures get lost. `find` stops at `max_companies`, and next week compares a newer pair, so the rest never return. An extra midweek snapshot also hides Monday-to-midweek departures unless play 1 ran on it. | p1:47-52, 67 | Keep a pending file of unprocessed departures |
| 7 | med | defect | `week mon --budget 0` takes and writes a real snapshot. A Sunday dry run makes Monday's diff one day long and hides the week before (#6). treg also replays identical calls for 24 hours, so Monday may return Sunday's data. | cli:145-146; watch:97-99; treg skill, "Keys last 24 hours" | Skip the snapshot at budget 0 |
| 8 | med | defect | Confirms have no cap. The estimate assumes 3 per target, but the loop buys until 5 pass. An empty Apollo answer is saved as a valid snapshot. Repro on live rows: 142 candidates, $3.69 at an unrestricted budget, 0 rows, against $2.09 printed. | p1:18-22, 55-60; watch:127, 151 | Stop at `CANDIDATES_PER_TARGET × max_companies`; refuse to write a snapshot that is empty or far smaller than the last |
| 9 | med | defect | The monthly `watch build` creates false candidates. Leaders at companies dropped from the list vanish, and each costs a $0.026 confirm. 137 of 178 mapped companies have one leader, so the "whole company vanished" guard misses them. | watch:151; p1:53-58 | Skip candidates whose domain is not in the current companies.csv |
| 10 | med | defect | Only one departure per company is kept. If the first is still employed, a real second one is never checked. Repro confirmed. | watch:146 | Return all; stop per company after the first confirmed |
| 11 | med | defect | Own-list cost is missing from the estimate: $0.04 a domain, so 100 domains can cost $4 against $2.09 printed. This path uses the PredictLeads `leaves` data that discovery dropped (1 usable in 5), with no employment check. | p1:72-88; DECISIONS 2026-12-23 | Add `0.04 × domains` to the estimate; flag these rows "unconfirmed" |
| 12 | med | proposal | "CEO under 50 people" cannot fire from the watchlist: its smallest company has 50. | companies.csv; campaign.json plays.1 | Raise `ceo_under_employees`, or drop the claim |
| 13 | med | proposal | "Most senior leader" is not what runs. The ladder starts at VP Engineering, so when a CTO leaves, a report is pitched before the CEO. | campaign.json `leader_titles`; p1:33 | CTO left → CEO first; VP left → CTO first |
| 14 | med | defect | Shared link hosts are treated as company domains: `calendly.com` is SmartTAB, `linktr.ee` Recall Labs, `bit.ly` Centurion, `form.jotform.com` iConsult. | companies.csv; companies.py:10 | Add them to the blocked domains; rebuild |
| 15 | low | defect | Raw titles reach the opener: "Saw your CTO \| Head of Product / R&D / Operations moved on". Loose matches also count as leaders, such as "VP, Technology Partnerships & ISVs". | leaders CSV; p1:65 | Use the matched title from the list |
| 16 | low | proposal | "CTO/Co-Founder", "SVP Engineering" and "Chief Technical Officer" do not match, so those leaders are never watched. | companies.py:44-69, checked | Add title variants |

**Coverage.** The docs say 1,000 companies. The live list has 585, and leaders map to only 178. 14 leader rows have no domain, some because of name suffixes ("MarqVision (YC S21)"). My estimate, assuming 20-25% yearly turnover: about one real departure a week from 249 leaders, not five.

**Checked and fine.** The $0.026 confirm matches DECISIONS. A same-day rerun is cached. Promotions and renames that keep the same domain are rejected after a paid confirm. The 500-page cap is far away at 249 rows. Tests: 40 pass, 7 in `test_watch.py`.

**Dedup.** Every row in `plays.csv` blocks its domain permanently for all plays, including `no_contact` and `error` rows that were never pitched. A second departure at the same company is therefore never pitched.

**Command gap.** `play1.md` never mentions snapshots. Running `/play1` alone re-diffs old files without a staleness warning.

### Missing test
The highest-value one is a table test of `confirm()`: empty person, alias domain with the same name, no current employer, same domain with a new title, and a real move. Only "same domain" and "moved" are covered today, and #2 and #3 sit in the gaps. Next: a runner test where the people finder returns the departed person.

### Open questions for the owner
- What is the oldest departure worth pitching: 30, 60 or 90 days?
- Opener 1 has no `{offer}`, and I found no decision recording why. Intended?
- If the same snapshot pair shows a replacement already hired, should play 1 skip the company? It currently asks "Backfilling the role?" anyway.
- Should the Apollo snapshot drop its size and location filters? The watchlist already applies them, and a company crossing 1,000 people would look like a departure.
- Widen the watchlist (now 585, growth ≥5%), or accept about one row a week?
- Should `no_contact` and `error` rows stay blocked forever?
