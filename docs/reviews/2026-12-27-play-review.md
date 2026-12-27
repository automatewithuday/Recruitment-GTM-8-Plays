# Independent review of the eight plays, 2026-12-27

Eight fresh Opus subagents, one per play, no shared context, read-only, no treg spend. Each had the play's module,
the shared spine, campaign.json, the ICP example, DECISIONS.md, the command file and every live run folder for
that play, plus the same seven-point checklist (signal truth, contact and email, cost model, cache and dedup,
error paths, tests, intended use vs build). Code at commit 028d5b8. Their reports are in `parts/`, verbatim,
and follow the cross-play section below.

**Type.** `defect` = a code bug or wrong constant, fixable without changing a human decision. `proposal` = a
threshold, title list, opener, prompt or ICP change: only the owner approves. Nothing has been changed yet.

## Cross-play findings (raised independently by two or more reviewers)

| # | raised by | type | finding | smallest fix |
|---|---|---|---|---|
| X1 | plays 1, 2, 3, 4, 5, 7, 8 | defect | **Discovery errors lose paid work.** A `TregError` or `BudgetExceeded` inside `find` or `check` escapes before `targets.json` is written, so every confirm, gate and page already paid for is lost; `cli.run_one` catches only `BudgetExceeded`, so one failed play aborts the rest of `week`. README's "a run keeps what it has" is false for discovery. | In each `find`: catch `TregError` per company (log, skip: unknown is not "no signal"), return what was found on `BudgetExceeded` (play 5 already does). In the runner's own-list loop: catch per domain. In `cli.run_one`: catch `TregError`, report, return 2. One test per play. |
| X2 | plays 1, 2, 4, 5, 6 | defect | **`error` and `budget` rows block a domain for ever.** They land in plays.csv, so `pitched_domains` treats them as pitched, and `done` skips them on a same-day rerun with more budget. `no_contact` and `no_email` rows too: retrying those is the owner's call. | Leave `error` and `budget` rows out of `done` and `pitched_domains`. Owner: should `no_contact`/`no_email` rows become eligible again after N days? |
| X3 | plays 2, 5, 7 (6 variant) | defect | **A blank `role` matches every agreed candidate.** Plays 2 and 5 set `role: ""`, and `runner.candidates` with an empty role matches all agreed rows, so the offer line says "I have {n} backend engineer profiles" counting a GRC architect. Dormant only because the bench has 0 agreed. Play 6's title fallback when Sonnet fails has the same effect by word overlap. | In `_finish`: `row.get("role") or cfg.get("talent_role")`. Play 6: no skill means no candidates (see P6 #1). |
| X4 | plays 1, 2, 3, 4, 5, 8 | defect | **The worst-case estimate is wrong both ways.** Own lists are priced as one discovery page whatever their length (100 domains can cost $4 on play 1, $5.48 on play 3). The contact ladder is added for plays that never run it (2: $1.10 of $1.74; 5: $0.80 of $5.70), so every default run trips the "over $1" rule. The second email lookup ($0.05) is never counted. | `_estimate`: skip the ladder when the play supplies the contact or sets `FALLBACK = False`; add `EMAIL_CAP` twice; each play's `estimate(cfg, domains)` prices own lists per domain. |
| X5 | plays 3, 8 | defect | **The growth list is sliced before pitched domains are skipped.** `find` takes the first `SCREEN_PER_TARGET × max` rows, then skips pitched ones. With a stable icypeas order the pool starves after about four runs: 5 rows a week, then 0, with the $0.038 list bought every time. 297 eligible companies exist; the plays only ever see the first 100. | Filter `skip` first, then slice; page by token as `watch.build` does. |
| X6 | plays 2, 4 | defect | **Unverified emails carry no flag.** Only `off_domain` and `invalid` are flagged; `catch_all`, `unknown`, `provider` and blank verdicts look ready to send. README says only `valid` reaches the CSV. | Flag any verdict other than `valid`. |
| X7 | plays 4, 6 | defect | **`qualifies` checks size and industry before date.** Own-list `check` accepts `size`/`industry` rejects (the agency chose the company), so an off-band company skips the age and description checks: a 3-day-old post was pitched as "up for over two months"; a null date crashes. | Test date, age and description before size and industry. |
| X8 | plays 6, 8 | defect | **`anonymised` leaks the employer.** The free-text `reason` names the current company ("at Teleport since Sep 2024"); 3 of 20 bench rows do. | Strip the row's `company` and `name` from the text; score prompt puts gaps in a separate field. |
| X9 | plays 3, 8 | defect | **Invented growth.** When the icypeas row has no percentage, the threshold is printed as fact. Rare (0 of 585 watchlist rows), but a false number in an opener. | Skip rows without a figure. |
| X10 | plays 6, 7 | defect | **An LLM failure fills the output silently.** Play 6 ships the job title as the skill; play 7 appends 20 score-0 rows that are then "known" and never rescored. Failures now go to `runs/log.jsonl` (this commit), but the rows still ship. | Play 6: drop or flag `no_skill`, do not cache. Play 7: never append score 0, do not cache a batch that failed. |
| X11 | plays 1, 2, 4 | proposal | **Leader title gaps.** "SVP Engineering", "VP of Software Engineering", "Director, Software Engineering", "Head of Software Engineering", "Chief Technical Officer", "CTO/Co-Founder" match nothing; "CTO (Part-time)", "Deputy CTO", "Office of the CTO", "Acting CTO", "Board Member & CTO" pass. | Owner adds the four titles to `contact_titles`/`leader_titles` and the modifiers to `EXCLUDE_WORDS`. |
| X12 | plays 4, 5, 6 | proposal | **Cleared and defense work gets through.** 4 of 12 play 4 companies asked for TS/SCI or Secret; LaunchTech (play 5) lists a CAGE code; Andromeda and Rackner (play 6) are federal health IT. The subindustry exclusion misses them. | Free client-side drop on `clearance|TS/SCI|polygraph` in the description, for plays 4, 5 and 6. Owner decides. |
| X13 | play 3 (affects 1, 3, 8) | proposal | **The icypeas industry label is split.** `Technology, Information and Internet` is unquoted inside a flow list in `config/icp.yaml` and the example, so icypeas receives "Technology" and "Information and Internet" (the blitzapi block quotes it). Confirmed by reading both files. The watchlist got 585 of 1,000 asked for and 0 rows of that label. | Owner quotes the label in both yaml files; rebuild the watchlist and re-count the play 3 pool. |
| X14 | plays 2, 4, 5, 7, 8 | check | **Idempotency keys have no date.** Reviewers read treg's docs as a 24-hour key life, so a weekly rerun of the same body gets fresh data; a same-day rerun replays free. Not yet confirmed against a live weekly rerun. | Confirm on the first Monday with two snapshots; if keys live longer, salt the key with the date. |
| X15 | plays 3, 4, 5, 8 | docs | README costs are the 10 Dec figures and predate the hirebase price change and the AI Ark move; dry runs print $1.83 to $5.70 for 5 companies. | Re-measure on the next live runs, then fix the table. |

## Decisions only the owner can make (collected from the eight "open questions" lists)

1. **Copy that overclaims.** Play 3's "without posting a single role" (proof: no active post in two indexes today); play 5's "nobody in talent acquisition" (proof: two titles searched); play 4's "over two months" at day 89; play 1's and 3's and 5's openers with no `{offer}`; play 6's offer naming `talent_role` after a skill-specific opener; play 8's opener naming no candidate detail. Approve new lines or keep.
2. **Contact ladders.** Head of Talent as a contact (plays 4, 6, 8: the in-house competitor); play 3 and play 8 falling through to Head of Talent and executives (`FALLBACK = False` as play 5?); play 1 "most senior leader" (CTO left → CEO first); President/Owner/Managing Partner for 10-100 person firms (play 5).
3. **Windows and thresholds.** Play 1 oldest departure worth pitching (30/60/90 days); play 2 window 2 months or 1 ("first month"); play 2 minimum agreed profiles before claiming (1 or 3); play 7 `min_score` floor (7?); play 3 `SCREEN_PER_TARGET` 4 → 7 and a growth ceiling (100%?); play 1 `ceo_under_employees` 50 cannot fire on a watchlist whose smallest company is 50.
4. **ICP.** Quote the icypeas label (X13); drop "IT Services and IT Consulting" for play 8 (115 of 297 companies; InfoStride's roles are in Noida); company HQ country for play 2 (today only the leader's location is filtered); clearance keyword drop (X12); "IT engineer" and junior roles in `job_titles`.
5. **Spend.** PredictLeads confirm for play 8 ($0.04 a kept company, matching role titles, not any opening); a reject cache for plays 3, 5 and 8 (30 to 90 days); plays 3 and 8 order each month (reviewer: play 3 first, the rarer signal); play 5 weekly or monthly at 1 pitchable company per $0.36 page.
6. **Retry policy.** `no_contact` and `no_email` rows eligible again after N days, or blocked for ever as today.
7. **Live CSVs to hold.** Play 8's three rows claim a candidate with 0 agreed; play 5's 2026-12-23 rows predate the liveness check; play 2's three recovered rows carry a mangled flag. Release the domains or keep them pitched.

## Recommended fix order (code defects, after the owner's yes)

1. X1 and X2 (lost work, blocked domains): shared runner and cli change plus one guard per `find`; tests for plays 1, 3, 4, 5, 8.
2. X3, X8, X10 (false claims in copy and candidates): `_finish` role fallback, `anonymised` redaction, play 6 `no_skill`, play 7 score-0 guard and shortlist slice (P7 #2), play 7 `utf-8-sig` read (P7 #4).
3. X5, X9, X7 (signal truth): skip-then-slice, no invented growth, `qualifies` order; play 1 `confirm` tightening (P1 #1, #2, #3); play 5 own-list limit 25 (P5 #1) and `title_excluded` off for the recruiter check (P5 #2); play 4 Greenhouse redirect as gone (P4 #2).
4. X4, X6 (estimates and flags).
5. The rest, by play.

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

## Play 2: new boss, new team

**Verdict**
- **Works as intended?** Mostly. The AI Ark path finds real, month-dated leaders, and all 5 live rows now have `valid` emails. The arrivals path has never run live (only one snapshot exists).
- **Biggest risk:** false claims in the copy. The candidate count ignores role when play 2 calls it, and an undated Apollo arrival is written up as "started between X and Y".
- **Biggest cheap win:** sort by start month, newest first. 4 of the 5 live rows started 2026-10, so they were roughly 8 to 12 weeks in at run time.

Checks: 40 tests pass and the dry run works. "Simulated" means I ran the repo code on fake rows; no treg calls. Line numbers are HEAD 028d5b8. `runner.py`, `treg.py`, `check.py` and `llm.py` were being edited (logging) while I reviewed.

| # | Sev | Type | Finding | Evidence | Smallest fix |
|---|---|---|---|---|---|
| 1 | high | defect | **False candidate claim.** Play 2 sets `role: ""`, and a blank role matches every agreed row. One agreed "ServiceNow GRC Architect" gave "I have 1 backend engineer profiles". Dormant only because the bench has 0 agreed. | p2:98,120; runner.py:89; simulated | In `_finish`, pass `row.get("role") or cfg.get("talent_role")` |
| 2 | high | defect | **Undated arrivals pass as new.** A missing start date becomes 0 months. A leader Apollo merely indexed late gets "New CTO, started between…" and a congratulations. | p2:118,121; watch.py:197 | Drop when `started` is empty |
| 3 | high | defect | **Arrival start date can come from another job.** The code takes the first current job, not the one at that company (the docstring says it does). A CTO since 2019 with a newer side role came back "2026-11". The enriched title is not rechecked: "Fractional CTO" passed. | watch.py:194-197; simulated | Match the job's organization to the company; rerun `title_matches` and `title_excluded` |
| 4 | high | defect | **Wrong company possible.** Title, date and size come from `position_groups`; name and domain come from the top-level `company`. If they differ, we congratulate them on the wrong employer. Not seen live. | p2:88-92; simulated: position NewCo, output OldCo | Drop when both names exist and `norm_name` differs |
| 5 | high | proposal | **Oldest leaders are pitched first.** Provider order is kept, then cut to `--max`. The month arithmetic also lets "2 months" reach almost 3. The play's own sequence says "first month". | p2:58,127-133; targets.json | Sort by `signal_date` descending. Owner decides whether the window drops to 1 |
| 6 | med | defect | **Only page 0 is ever read.** If AI Ark's order is stable, each Monday buys the same top 50 and the usable rows run out, against 598 US leaders measured within 3 months. The order is unverified. | p2:39; DECISIONS 2026-12-23 | Read page 1 when unpitched targets are below `max_companies`; add it to the estimate |
| 7 | med | defect | **Failed rows are lost for good.** An `error` row is not retried the same day (`done`), and from the next day its domain counts as pitched. `budget` and `no_email` rows hit the same dedup. Shared by all plays. | runner.py:20-26,130-133; simulated | Leave `error` and `budget` rows out of `done` and `pitched_domains` |
| 8 | med | defect | **Unverified emails carry no flag.** Only `off_domain` and `invalid` are flagged; a `catch_all` verdict gave empty flags. README says only `valid` reaches the CSV. Shared. | runner.py:147-150; simulated | Flag any verdict other than `valid` |
| 9 | med | defect | **No name retry on a LinkedIn miss.** The retry fires only on `off_domain`. If the lookup returns nothing, the row ends `no_email` without trying name + domain. | spine.py:88; simulated: 1 call | Also retry when `email` is empty |
| 10 | med | defect | **One failed call kills discovery.** A `TregError` in `find` or `check` is uncaught. One bad enrich aborts the run before AI Ark is called; one bad domain aborts an own list. | runner.py:121-127; p2:117; simulated | Catch per arrival and per domain, log, continue |
| 11 | med | defect | **Side role listed first hides the leader.** Only the first open position group is read. | p2:79-81; simulated: None | Scan all open groups for the matching position |
| 12 | med | proposal | **ICP leaks.** The location filter is on the person, not the company. There is no staffing exclusion, and a staffing row passed `parse`. Somos Internet (`.co`, telecom) and Meriplex (IT services) deserve an owner look. | p2:33-38; icp.yaml aiark; plays.csv | Add an agency drop on row industries; owner decides on company country |
| 13 | med | proposal | **Title gaps both ways.** Accepted: "CTO (Part-time)", "Deputy CTO", "Office of the CTO", "Acting CTO", "Board Member & CTO". Missed: "SVP Engineering", "VP of Software Engineering", "Chief Technology & Product Officer". | companies.py:55-69; simulated | Extend `EXCLUDE_WORDS` and `leader_titles` |
| 14 | low | defect | **Estimate is wrong both ways.** It adds 11 person searches play 2 never makes ($1.10 of the $1.74), so every default run trips the "over $1, ask" rule. It omits the email retry. Own lists print one $0.09 page, but 100 domains can cost $0.91. | cli.py:19-22; p2:42-45,137 | Skip the person ladder for play 2, count two email caps, price lists at 5 rows × domains |
| 15 | low | defect | **Live CSV is corrupted.** The three recovered rows read `o;f;f;_;d;o;m;a;i;n` though the email is `valid`, and they never got a phone lookup. This looks like the hand patch; the runner code does not produce it. | plays.csv rows 1, 3, 5 | Clear those flags |
| 16 | low | defect | Empty company gives "new role at ." | p2:91; simulated | Drop the row when name is empty |

**Checked and fine**
- `_size_ok`: 11-50 and 1001-5000 are out, 51-200 is in. A row with no size passes.
- A missing LinkedIn URL falls back to name + domain.
- Next-week re-pitching is blocked by domain.
- Fewer than two snapshots is handled with a message.
- treg's docs give idempotency keys a 24-hour life, so next Monday's identical search is fresh. A same-day rerun after a crash replays successful calls free.
- `--max 1` still reserves a 50-row page ($0.09). That is cheap enough to leave.
- "An empty page is free" is only a code comment; I could not verify it.

**Docs vs build**
- `play2.md` says offer profiles "only if 3 agreed profiles exist"; the code offers at 1.
- README's "about $0.50" is dated 10 Dec, before the AI Ark move on 23 Dec.
- DECISIONS records no total for the live run.
- Promotions count as new bosses (a test asserts it), but neither README nor DECISIONS says so.

**Missing test**
Run `p2.find` with two snapshot files and a fake enrich returning three arrivals: one dated at the right company, one with no start date, and one whose first current job is at another employer. Only the first should survive. Today `arrivals` and `arrival_detail` are tested separately and `_arrivals` never is, though it goes live once a second snapshot exists. Second choice: `_finish` with a blank role and an agreed candidate for a different role.

**Open questions for the owner**
- Window: keep 2 calendar months (up to almost 3 in practice), or 1 to match the "first month" sequence?
- Should an internal promotion get "Congrats on the new role"?
- Minimum agreed profiles before the offer claims them: 1 or 3?
- Company HQ in the US, or only the leader?
- If play 1 pitched a company's empty seat, should play 2 pitch the replacement? Domain dedup blocks it forever today.

## Play 3: quiet hiring

**Verdict.**
- **Works as intended?** Partly. The code runs, but it proves "no *active* post in two indexes *today*" while the opener claims "without posting a single role" in 6 months.
- **Biggest risk:** a CEO who advertised last month, or has a LinkedIn-only post, gets a false opener.
- **Biggest cheap win:** remove already-pitched domains *before* slicing the growth list. Today a repeat run can stop inside the same first 20-40 companies.

How checked: code at 028d5b8, free dry runs, `pytest` (40 pass) and local fakes. No treg calls. There is no `runs/*-p3-*` folder, so contacts, emails and openers for this play have no saved live output to review. The 14% rate rests on 45 companies, of which only 6 reached PredictLeads.

`p3` = plays/p3_quiet_hiring.py.

| # | Sev | Type | Finding | Evidence | Smallest fix |
|---|---|---|---|---|---|
| 1 | high | proposal | **The claim exceeds the proof.** Posts opened and closed inside the window pass. So do posts neither index holds; no LinkedIn source is queried directly. | p3:38 `active_only`; campaign.json openers.3 | Copy: "...and I can't find a single open role." Or drop `active_only` and reject recent `first_seen_at`; response and price need one probe. |
| 2 | high | defect | **The slice runs before the skip.** Only the first `4*max` rows are considered, and pitched domains use up slots. Fake: first 20 of 100 pitched gives 0 targets, 80 never looked at. There is also no paging: 100 rows pulled from a 182 pool. If icypeas order is stable (unverified), monthly runs stall. | p3:56-60; companies.py:108,115; same in p8:39-43 | Filter `skip` first, then slice. Page by token as `watch.build` does. |
| 3 | high | proposal | **The ICP label is probably broken.** Unquoted `Technology, Information and Internet` parses as two labels, "Technology" and "Information and Internet". The blitzapi block quotes it. The watchlist, using the same icypeas industry filter, wanted 1,000 and got 585: 349 Software Development, 236 IT Services, 0 of this label. The 182 pool may be understated; plays 1 and 8 are affected too. | icypeas `industry` block in config/icp.yaml and icp.example.yaml:34; runs/watch/companies.csv | Owner quotes the label in both files. Confirm icypeas accepts it, then re-count. |
| 4 | high | defect | **Provider failure looks like "nobody qualifies".** `except Exception: return False` hides 401, 402, 5xx and timeouts. Fake with PredictLeads down: 0 rows, no message, `targets.json` cached as `[]`, so a same-day rerun also returns 0. | p3:36-40; runner.py:127-128 | Treat only the odd-domain 400 as unconfirmed; re-raise or print the rest. |
| 5 | high | defect | **Errors in discovery lose paid work.** `BudgetExceeded`, or one `TregError` from the jobs gate, exits before targets are written. Fake at $0.50: 2 confirmed keepers lost, no files. README says a run "keeps what it has"; that is false here. The CLI does not catch `TregError`. | p3:56-64; runner.py:113-128; cli.py:45-49 | In `find`, skip and report a company on `TregError`; on `BudgetExceeded`, return `out`. Guard the runner's own-list loop too. |
| 6 | med | proposal | **Falls back past executives.** The ladder continues through VP Engineering to Head of Talent. The fake pitched "Growing through referrals?" to Head of Talent. Docs say CEO or COO. | runner.py:137-139; no `FALLBACK` in p3 | `FALLBACK = False`, as Play 5. Also cuts worst case by $0.16 a target. |
| 7 | med | proposal | **No LinkedIn check, though a cheap one exists.** icypeas returns each company's LinkedIn URL, and Play 5 already uses `blitzapi.jobs.company` at $0.001 a row. | p5:23-25,60; companies.py:122 | Call it before the $0.04 confirm. Stale rows occur (Thunderbird 0 of 16 live), so pair with the $0.001 liveness check. |
| 8 | med | defect | **Fails open on missing metadata.** An empty answer without `no_active_openings_confirmed` counts as confirmed. DECISIONS says 3 of 6 were untracked, the case this must reject. | p3:42 | Default to `False` after checking the key's place in one real response. |
| 9 | med | defect | **Invented growth.** With no percentage in the row, the threshold (15) is stated as fact. Low frequency: 0 of 585 watchlist rows lack it. `growth_of` also falls back to the 6-month figure for unsupported spans. | p3:63; companies.py:128 | Skip rows with no growth value. |
| 10 | med | proposal | **Implausible growth.** 9 of 171 watchlist rows in the play's size and growth band show 100% or more (saiera 700%, Eliza 375%). May be acquisitions or profile changes. | runs/watch/companies.csv | Owner sets a ceiling, e.g. 100%. |
| 11 | med | proposal | **4 per target underfills.** At 14%, `--max 5` screens 20 and yields about 3; `--max 10` about 6. | p3:51; DECISIONS:20 | About 7 per target, after fix 2. |
| 12 | low | defect | **Own-list gaps.** History under 6 months is still called "6 months" (fake: 2 months of history gives 20.0). Openers read "20.0%". The estimate ignores list length: 100 domains can reserve $5.48 in screening against a $2.59 total quoted. | companies.py:163-171; p3:18-19,75 | Require `months+1` points, format with `:g`, pass list length to the estimate. |

**Checked, not worth fixing alone**
- **Unsettled $0.04:** correct for the billed 400. For uncharged failures it only overstates spend. Fix 4 covers it.
- **Re-screening cost:** the measured average is $0.018 a company, not $0.045 (the ceiling). `--max 10` with 34 rejects wastes about $0.62 a month, $1.53 at worst. The stronger case for a reject cache is reach: it moves the run on to new companies. A 60-90 day expiry would suit.
- **402 history:** `limit: 1` at $0.00175 fits the $0.005 cap, and the fake guards it.
- **icypeas:** a 4xx raises before any screening; empty leads give 0 rows.

**Docs vs build**
- `WEEK` correctly excludes Play 3.
- README's "$0.75 for 5" is the 10 Dec figure and predates the hirebase price change. Dry runs print $2.59 (max 5) and $5.14 (max 10).
- CLAUDE.md suggests `--budget 2 --max 10`. By measured averages that should fit, but if it runs out during screening, fix 5's loss applies.
- README's source column omits the hirebase gate.

### Missing test
Run `runner.run(p3, ...)` with several growth companies, a budget that runs out mid-screen, and one jobs-gate `TregError`. Assert that companies confirmed earlier are still written to `targets.json`. The current test has two companies, no failures and no budget pressure. Its PredictLeads fake returns no `meta`, so it only exercises the fail-open path in #8; add an untracked response in the same change.

### Open questions for the owner
- Should the opener promise "no posts in 6 months" or "none open now"? This decides #1.
- CEO/COO/Founder only, or is a VP Engineering fallback acceptable? Head of Talent looks wrong for this message.
- Is the missing `{offer}` deliberate? It reads as a pure question, unlike Plays 2, 4 and 6.
- Is the CEO right up to 300 people, or should the COO lead above some size?
- Approve a reject cache, and for how long?
- Quote the icypeas label (#3)? It changes the pool for Plays 1, 3 and 8.

**Note for the coordinator:** `check.py`, `llm.py`, `runner.py`, `treg.py` and a new `log.py` appeared as uncommitted changes during my review. I edited nothing. Line numbers for `runner.py` are from before those edits. In the diff I saw, runner logging covers the row loop only; an out-of-budget stop during discovery (#5) is not logged there.

## Play 4: stale opening

**Verdict**
- **Works as intended?** Partly. Discovery, dedup and the 60-90 day filter work in code. All 12 companies in the live runs date from the old 150-day ceiling (149-150 days live), so the 90-day window has never run live.
- **Biggest risk:** the opener can be false. Own-list mode can pitch a 3-day-old post as "up for over two months". The liveness check also misses closed Greenhouse posts.
- **Biggest cheap win:** drop cleared roles using the description already paid for. 4 of 12 live companies required clearance, which the ICP turns down.

Checks: 40 tests pass and the dry run prints a $1.83 worst case. "Reproduced" means run with fake calls. No treg calls, no edits. Line numbers are from commit 028d5b8; shared files were being edited while I worked.

| # | Sev | Type | Finding | Evidence | Smallest fix |
|---|---|---|---|---|---|
| 1 | high | defect | **Own list pitches fresh posts as stale.** `qualifies` returns `size` or `industry` before it checks age, and `check` accepts those reasons. Off-ICP companies therefore skip the date and description checks. With no date it crashes. Play 6 inherits this. | p4:50-64, p4:124. Reproduced: 1001-5000 company, 3-day-old post → "over two months"; null date → TypeError | Move the industry and size checks below date, fresh and description |
| 2 | high | defect | **Closed Greenhouse posts count as live.** A nonexistent job ID redirects to `/<board>?error=true` with status 200. `apply.workable.com` redirects to `/oops`, also 200. The docstring says Greenhouse answers 404. Ashby, Lever and `jobs.workable.com` did. | companies.py:26-33; plain GETs on made-up IDs. 2 of 12 live rows are Greenhouse (Click, Tebra; neither redirects today) | In `post_gone`, also return True when the final URL contains `error=true` or ends in `/oops` |
| 3 | high | proposal | **Cleared work gets through.** The subindustry exclusion misses it. | Descriptions of ClearEdge, Wyetech, PGTEK and Caribou Thunder ask for TS/SCI or Secret. icp.yaml `turn_down` says "defense and cleared work". CDO is also defense per DECISIONS, but its text has no such keyword | Free client-side drop on `clearance\|TS/SCI\|polygraph` in the description. Unlike the open `-clearance` idea, it needs no unverified hirebase syntax |
| 4 | high | proposal | **Common engineering-leader titles never match.** "VP of Software Engineering", "SVP Engineering", "Director, Software Engineering" and "Head of Software Engineering" match nothing. The ladder then falls to Head of Talent or the CEO. | companies.py:64-69, reproduced. Tebra's contact, VP of Software Engineering, was found by the older matcher and would be missed now | Add those four titles to `contact_titles` |
| 5 | med | proposal | **Head of Talent is rung 5**, ahead of VP Technology, Head of IT and IT Director. That person runs in-house recruiting, not the department. No live row landed there. | campaign.json `contact_titles`; play4.md says "head of the department that owns the role" | Remove it for play 4, or move it last |
| 6 | med | proposal | **Off-function roles pass, and the ladder ignores the role.** hirebase matches titles loosely and nothing re-checks them. | 2026-12-27: Baseten "IT Support/Operations Engineer" pitched to the VP of Engineering; CDO "Senior Penetration Testing…". 2026-12-23: Atlas "Jr. Systems Engineer" | Drop "IT engineer", or put Head of IT first for IT roles (the runner already reads `t["contact_titles"]`) |
| 7 | med | defect | **Unverified emails carry no flag.** Only `off_domain` and `invalid` are flagged. An address with verdict `unknown`, `provider` or blank looks ready to send. Affects every play that finds an email. | runner.py:149, reproduced. README says only `valid` addresses reach the CSV | Flag any email whose verdict is not `valid` |
| 8 | med | defect | **One failure discards paid discovery.** `find` and `check` run outside the runner's try, and targets are saved only at the end. A page-2 budget stop loses page 1. One provider error in an own list loses every earlier hit. In `week wed`, a play 4 TregError also stops plays 5 and 6. | runner.py:111-128, cli.py:45-49 and 147; first two reproduced (no files written) | Catch per domain in the own-list loop; in `find`, return page 1's picks on BudgetExceeded |
| 9 | med | defect | **Failed rows are never retried.** `error` and `budget` rows go into plays.csv, so later runs treat the domain as pitched. A same-day rerun skips them too. | runner.py:20-26, 130-133. Wyetech is an `error` row | Skip rows flagged `error` or `budget` in `pitched_domains` and `done` |
| 10 | med | proposal | **The opener undersells the signal.** Oldest-first puts most rows near day 90, but the copy says "over two months". Raw titles also read badly (CDO's is 10 words). | openers.4; p4:37 | "Your {role} post has been up for {days_live} days." `{days_live}` already resolves |
| 11 | low | defect | **Worst case is understated.** An own list is priced as two discovery pages whatever its length: 200 domains reserve $1.75, not $0.175. The second email lookup ($0.05 a row) is also missing. | p4:25, p4:119; cli.py:19-22; spine.py:88 | Price own lists at domains × 5 × ROW_USD; count EMAIL_CAP twice |
| 12 | low | defect | **Docs drift.** README's $0.35 uses the old row price. play4.md's flag list omits `error`. "Leave out job boards" excludes only LinkedIn: EvenUp's evidence link is Welcome to the Jungle. | README:60; play4.md step 4; p4:36 | Correct the text; re-measure cost on the next live run |

**Checked, no change needed**
- **Weekly repeats:** the request body is identical each week, but treg idempotency keys last 24 hours, so Wednesday gets fresh data. Pitched domains are skipped, and a company with two stale posts gets one row.
- **Page size:** 50 rows gave 8 companies, about $0.0175 per company at 5 pitched. Keep it. Re-check after the first 90-day run.
- **Size match:** live rows match the yaml strings. 1001-5000 is dropped correctly. A missing size is dropped silently; a count of drop reasons would show that.
- **Oldest-first:** reasonable at a 90-day ceiling, since it picks the longest searches in the window.

**Signal limits**
- Nothing detects evergreen posts, reposts or filled-but-not-removed posts. No live description matched my evergreen phrases, but 12 is a small sample.
- Multi-location duplicates collapse to one row per domain, so they do no harm.
- I could not establish whether hirebase's `date_posted` means first seen or last reposted. If a repost resets it, the play misses genuinely stale searches.

### Missing test
Own-list `check()` with a company outside the ICP size band and a 3-day-old post must return None. The same company with an 80-day-old post must return a target. The only own-list test uses an in-band company with an old post, so it cannot catch #1, the one path that sends a false claim about the prospect's own job post. Add a null-date case too.

### Open questions for the owner
- Should cleared roles be dropped by description text (#3)? It would have removed 4 of the 12 live companies.
- Should own lists respect the 90-day ceiling? `check` sends no `days_ago`, and a 900-day-old post was accepted in my test.
- Is Head of Talent ever the right contact for this play?
- Are IT support and junior roles ones you place? The ICP says "software, platform and infrastructure engineers".
- Approve one small live run at the 90-day ceiling, to measure yield and cost before relying on Wednesdays?

## Play 5: missing recruiter

**Verdict**
- **Works as intended?** Partly. Discovery reaches the right contact (4 of 4 live rows are CEOs, 3 with valid emails). `--companies` cannot run as coded.
- **Biggest risk:** the opener tells a CEO "nobody in talent acquisition" when all we know is that two title searches returned nothing usable.
- **Biggest cheap win:** re-check only the final survivors on wider HR/talent titles, for cents per run. Fix the own-list limit at the same time.

Basis: offline probes with the repo's own fakes, one free dry run, 40 tests passing, no `treg` calls. `runner.py`, `treg.py`, `check.py` and `llm.py` had uncommitted edits by someone else during the review, so runner lines refer to commit 028d5b8.

| # | Sev | Type | Finding | Evidence | Smallest fix |
|---|---|---|---|---|---|
| 1 | high | defect | Own-list mode asks for 50 jobs under a $0.045 cap. At hirebase's $0.00175 a row that needs $0.0875. It is the same pattern that got play 3 a 402. | `p5:118`, `companies.py:15,83-89`. `p5.check("poster.com")` against the test fake raises "limit 50 cannot fit under $0.045". Not confirmed live. | `limit=25` ($0.04375) |
| 2 | high | defect | Assistant, interim and fractional recruiters count as "no recruiter", because `person()` applies the contact exclusion words to the staff check. | `spine.py:62`, `companies.py:55`. Probed: "Talent Acquisition Assistant", "Interim Recruiter" and "Fractional Talent Acquisition Lead" are all rejected. | Skip `title_excluded` in `has_recruiter`; keep "former" and "retired" |
| 3 | high | proposal | Recruiting Manager, Head of Recruiting, Talent Partner, Head of Talent, Head of People, People Ops and Sourcer all pass as "nobody". The "6 of 6, wider titles not needed" decision covers only companies where a recruiter *was* found. It says nothing about false "none" results. | DECISIONS:25; titles probed against `campaign.json` `recruiter_titles` | Run a second title list on survivors of `live_roles` only (about $0.002 a call) |
| 4 | high | defect | A `TregError` from the recruiter check or the jobs list escapes `find`. Targets already found are not cached. `cli.run_one` catches only `BudgetExceeded`, so in `week wed` play 6 never runs. | `p5:103-108`, `cli.py:45-49,147`. A simulated 503 on one company raised out of `find`. | Catch `TregError` per company, log, continue |
| 5 | med | defect | Every HarvestAPI error is read as "posting gone", including 429, 5xx and no balance. An outage looks like a clean run with zero rows. | `p5:72`. A simulated 429 on every job returned `[]`. | Treat only 404/"not found" as gone; otherwise skip the company and log it |
| 6 | med | defect | A budget stop loses leads. The row is saved as `budget`, a same-day rerun with more money treats it as done, and later days skip the domain as "pitched". `error`, `no_email` and `no_contact` rows are also skipped on later days. If the cap hits inside `find`, the short list is cached with no "stopped" message. | `runner.py:130-133,156-161`, `pitched_domains`; `p5:107`. Rerun probed: the row stayed `budget`. VYNYL (`no_email`, 12-23) is now blocked. Affects all plays. | Exclude `budget`/`error` rows from `done` and `pitched_domains` |
| 7 | med | defect | Own-list counts are not the same signal. Jobs are not filtered by function and titles are not deduplicated, so sales and ops roles count. Liveness is a plain GET where a block counts as live. | `p5:118-121`; `companies.jobs` never uses `cfg` | Filter with `title_matches(job_titles)` and count distinct titles |
| 8 | med | defect | The three 12-23 rows predate the liveness check, so their "4/4/9 open roles" are unverified, and their evidence is a company page. | `p5-2026-12-23/plays.csv` | Don't send; re-check first |
| 9 | med | proposal | One fixed page of 50, with no exclusion of seen or rejected domains, no cursor and no sort. If BlitzAPI's order is stable, each Wednesday pays again to screen the same rejects. | `body()`, `p5:41-45`. The review note records 1 pitchable company from a 50-row page for $0.36. | Cache rejects for about 30 days; page if BlitzAPI supports it; or go monthly like play 3 |
| 10 | med | defect | Cost figures disagree: dry run $5.70, DECISIONS $3.70, README about $0.25 per 5, measured $0.36 for **one**. $0.80 of the $5.70 is a contact ladder play 5 never uses. | `cli.py:20`, `p5:34`, README:61 | Respect `FALLBACK` in `_estimate`; correct the README |
| 11 | med | proposal | The BlitzAPI block has no defense filter, though the ICP turns down defense and cleared work. The only 12-27 row, LaunchTech (13 staff, 7 roles), lists a CAGE code and "enemy forces" cyber work on its site. This suggests government work but doesn't prove it. | `icp.yaml` blitzapi block; welaunchtech.com | Owner reads the row; consider a clearance keyword drop on job titles or descriptions |
| 12 | med | proposal | The opener says "the first one" but never names it, although `live_roles` has the title and discards it. | `p5:75-78`, `_target` sets `role: ""` | Return the first live title; put it in `role` and the opener |
| 13 | low | defect | Blank `role` matches every agreed candidate, so `candidates_ready` and `candidates` can show people from another function. This opener has no `{offer}`, so only the CSV is affected. | `runner.py:88-89` | Fixed by #12 |
| 14 | low | defect | A job URL with a query string fails the ID regex and is silently dropped. | `p5:65`; probed with `?trk=x`, returned `[]`. Not seen in live data. | Strip the query first |

**Checked, lower concern**
- `n > 3 * emp` only catches extreme job boards; LaunchTech (7 roles, 13 staff) passes.
- The 20-row page can undercount distinct titles but not inflate them. City variants of one title do count separately.
- A bad industry label (422) stops the run before anything is found.
- treg's idempotency keys last 24 hours, so weekly runs get fresh data.
- No `off_domain` rows in either CSV.

**Docs vs build**
- `play5.md` promises LinkedIn confirmation; own-list mode doesn't do it.
- README row 5 omits HarvestAPI.

### Missing test
Call `p5.check("poster.com", cfg(5), fake, Budget(1), TODAY)`. The existing fake already enforces the price cap, so this fails today and exposes #1. Give the fake mixed functions and duplicate titles, then assert the count is distinct engineering titles, which covers #7. No current test calls `p5.check`. Next most valuable: one company raising `TregError` mid-page must not lose the others (#4).

### Open questions for the owner
- Does a Head of People or HR Manager disqualify a company, or only someone who recruits? RPOs and part-time recruiters can't be seen in this data, so should the opener soften to "I couldn't see anyone in talent acquisition"?
- At 1 pitchable company per page, stay weekly or go monthly?
- Should "President", "Owner" and "Managing Partner" join `executive_titles` for 10-100 person firms?
- The statement says 50 to 1000 people; play 5 targets 10 to 100. Intended?
- Is LaunchTech in or out under the defense rule?

## Play 6: real requirement

**Verdict**
- **Works as intended?** Partly. On 2026-12-27 it returned 2 rows, both with `valid` emails. One skill was good ("Django in production"); the other restated the title. That run may predate the tightened prompt, and I ran no LLM call to retest it.
- **Biggest risk:** a Sonnet failure is silent. It ships "Reading your Software Engineer post, Software Engineer looks like the core of the job", unflagged. Once candidates are agreed, it also claims nearly the whole bench.
- **Biggest cheap win:** send Sonnet the role. The prompt forbids restating the job title but never receives it.

Checks: 40 tests pass. The bench has 20 rows, 0 `agreed`, so every opener today uses the "within a week" offer. "Probe" means offline, using fakes or the real bench.

| # | Severity | Type | Finding | Evidence | Smallest fix |
|---|---|---|---|---|---|
| 1 | high | defect | Any LLM failure (`claude` missing, 180s timeout, bad JSON) returns `{}` with no message, and skill becomes the role. A batch is 5, so one failure spoils a default run. The fallback is cached, so same-day reruns keep it. | llm.py:36; p6:31; probe with `FileNotFoundError` | Print the error. Drop targets with no skill, or flag `no_skill`, and don't cache them. |
| 2 | high | defect | The fallback role is also used for matching. "Software Engineer" matches 19 of 20 bench rows on "software"/"engineer". If agreed, the opener says "I have 19 backend engineer profiles", breaking the never-claim rule. | runner.py:84-86, 169; probe | Fixed by #1. With no real skill, candidates = 0. |
| 3 | high | defect | Sonnet gets only `{"description"}`, so it cannot see the title it must not restate. | llm.py:48; skill.md:4; Andromeda row, "production data engineering solutions" | Pass `role` in each item. |
| 4 | high | defect | Any one shared word counts as a fit. "Go-to-market systems" matches 17 of 20 on "go"; "backend API platform" matches 14. | runner.py:73, 85-86 | Have Sonnet pick fits from agreed rows, or require all distinctive words. Interim: a human reads `candidates` before sending. |
| 5 | med | defect | Matching also misses real fits. "Golang" ≠ "Go", "k8s" ≠ "Kubernetes", "kubernetes." (trailing dot) ≠ "kubernetes", "R" is discarded. | runner.py:73; probe: "Kubernetes" 15 rows, "Kubernetes." 2 | Strip trailing dots; add a small alias map. |
| 6 | med | defect | Own-list mode ignores play 6's rules: it sorts oldest first with no age cap. The probe pitched a 359-day-old post. | p4:119-120 | Use `cfg["sort_order"]` and `days_ago` in `check`. |
| 7 | med | defect | `qualifies` returns "size"/"industry" before testing date and description, and `check` accepts those reasons. An out-of-band company passes with no description. In play 4, a 1-day-old post passes as stale. A null date crashes the run. | p4:50-64, 124; three probes | Test date, age and description before size and industry. |
| 8 | med | defect | `anonymised` prints the free-text reason, which names employers: "Senior Backend Engineer at Apple in Austin… since Oct 2026". Teleport and HPE also leak. | runner.py:98-101; bench | Redact the row's company and name; change score.md to omit employer. |
| 9 | med | defect | Every row in plays.csv counts as pitched, including `no_contact`, `no_email`, `error` and `budget`. Those companies are never retried; a same-day rerun also skips them. | runner.py:22-24, 130-133; AITAN, Advanced Acoustic | Exclude `error` and `budget` rows from both sets. Retrying misses is the owner's call. |
| 10 | med | defect | Sonnet reads 4,000 of the 6,000 stored characters, so requirements late in a post are cut. The description is then deleted, so the skill can't be audited. | llm.py:48; p4:82; p6:33 | Send all 6,000; keep the description in targets.json. |
| 11 | med | proposal | The offer names `talent_role`, not the skill: a Django opener followed by "1 backend engineer profiles". The grammar also breaks at n=1. | campaign.json `offer_with_candidates`; probe | Play 6 offer: "I know {n} engineers with that background." |
| 12 | med | proposal | Newest-first over at most 100 rows means the 45-day limit rarely matters; both live posts were 1 day old. The manager may not feel pain yet. Raising `stale_days` alone could return nothing, since the first pages are all fresh. | p4:18-19, 107-114; rows of 12-27 | Test oldest-first with `max_stale_days` 21 against today's setting; compare replies. |
| 13 | low | proposal | Raw titles and list-style skills read as automated: "Software Automation & Platform Engineer — Federal Health IT"; "robotics, drones, or embedded platforms looks like". | CSV of 12-23 | Cut title suffixes; ask for one singular noun phrase. |
| 14 | low | defect | Imported tiers ("Good Fit") sort as 0, below every play 7 score, so vetted people miss the top 3. | runner.py:57, 90 | Map tiers to numbers on import. |
| 15 | low | defect | `claude -p` runs in the repo with its CLAUDE.md, hooks and tools, while reading untrusted post text. | llm.py:15 | Add `--safe-mode --tools ""`; test once. |
| 16 | low | defect | Docs drift: README omits the `candidates` column and says only `valid` addresses reach the CSV (`off_domain` ones do). play6.md omits the `error` flag. | README "What a run produces", "Routes"; play6.md step 4 | Edit three lines. |

**Checked, no change needed**
- **Overlap with play 4:** no double pitch. Play 4 runs first on Wednesday and its domains are skipped. The cost is that a company pitched here can never get play 4's stale pitch later.
- **Cost:** worst case is $1.83 for 5 companies; the live run cost about $0.05 each. Leaving Sonnet out is fine at one call per 5 posts, but the dry run should say so.
- **Same-day rerun:** Sonnet does not run again. A later `agreed` mark or larger `--max` has no effect that day.
- **Same-day post:** "Reading your post" is credible; the weakness is timing (#12).
- **Contact:** same ladder as play 4. The opener makes no claim about the contact, but a VP at a 501-1000 person company is often not the hiring manager the README promises.

### Missing test
Run play 6 through `runner.run` with an `ask` that raises, plus a bench of agreed "Software Engineer" rows. Assert that no opener repeats the role as the skill, `candidates_ready` is 0, the row is dropped or flagged, and a rerun asks Sonnet again. The current test replaces `llm.skills` entirely, so `_batched`, `extract_json`, the fallback and the payload have no coverage. This one test covers #1 and #2.

### Open questions for the owner
- If Sonnet finds no skill, drop the company or keep it flagged? I recommend dropping: without a skill there is no play 6.
- Approve a play 6 offer line (#11)?
- Is day-one outreach intended, or would 2 to 3 weeks suit better (#12)?
- Should `no_contact` and `no_email` companies become eligible again after, say, 30 days?
- Must candidates fit the job's location? The bench is Austin-based, posts are US-wide, and location is not checked.
- Andromeda and Rackner ("Federal Health IT") look like government-contract work. I did not verify this. Does play 4's open `-clearance` proposal apply here too?

## Play 7: talent map

**Verdict**
- **Works as intended?** The first run does: 20 plausible Austin engineers for about $0.10, and the bench equals the top 20 by score. Reruns, monthly refreshes and scoring failures do not.
- **Biggest risk:** agreed people of one role are claimed as another. Play 2 counted an agreed GRC architect as a "backend engineer profile".
- **Biggest cheap win:** slice the shortlist before excluding known people (one line). Today a "free" same-day rerun appends ranks 21-40.

**Method:** read-only, no paid calls. "Reproduced" means the real code ran on copied data with stubbed treg and Sonnet. Line numbers are commit 028d5b8; `llm.py`, `runner.py`, `treg.py` and `check.py` were being edited during the review.

**Live data (2026-12-27)**

| Check | Result |
|---|---|
| In the Austin metro | 90 of 100 by my count (DECISIONS says 86); 4 say only "United States", 6 are clearly elsewhere |
| In the metro, top 20 | 20 of 20 |
| Scores | 10×1, 9×9, 8×14, 7×23, 6×11, 5×15, 4×16, 3×2, 2×1, 1×8 |
| Duplicates / empty URLs | 0 / 0 |
| `title_since` present | 99 of 100 |
| Agreed | 0 of 20 |

| # | Sev | Type | Finding | Evidence | Smallest fix |
|---|---|---|---|---|---|
| 1 | high | defect | A blank pitch role matches every agreed row, but the offer line names `talent_role`. Play 2 always sets `role: ""`. Reproduced: one GRC architect plus one backend engineer gave "I have 2 backend engineer profiles". Breaks the never-claim rule. | runner.py:88-89, 169; p2:98,122 | In `_finish`, pass `row.get("role") or cfg.get("talent_role")` |
| 2 | high | defect | A same-day rerun is not idempotent. The first 20 are now "known", so the next 20 are appended. Reproduced: file 20 → 40, new scores 7-8. | p7:96 | `[r for r in scored[:cfg["shortlist"]] if … not in known]` |
| 3 | high | defect | A Sonnet failure still fills the bench. With `claude` missing, 20 rows were appended at score 0 with blank reasons (reproduced). They are then "known", so never rescored. Zeros are also cached for the day. | llm.py:36-37, 58; p7:90-96 | Never append score 0; do not cache `scored` if any item failed; print the failed count |
| 4 | high | defect | Excel edits can destroy the bench. UTF-8 BOM: every existing `name` was blanked on the next run. Semicolon CSV: all fields blanked, 20 agreed marks → 0. Agency-added columns are dropped. All reproduced. `import_shortlist` uses the same read and rewrite pattern. | p7:57, 97-100; runner.py:47, 61-64 | Read `utf-8-sig`; stop if expected headers are missing; append new rows instead of rewriting |
| 5 | high | proposal | No score floor, so the bench decays. If exa returns the same 100, monthly batches score 8-10, 7-8, 5-7, 4-5, then 1-4 (simulated). DECISIONS line 33's "re-scores known rows" is wrong: listed people are skipped, the 80 rejects are rescored and appended. | p7:83, 96 | Add `plays.7.min_score`, suggest 7: 47 of 100 qualify |
| 6 | med | proposal | Reasons state what is missing, and play 6 matches skill words in reasons. "Go is not shown" would match a Go pitch. None of the current 20 has this for a keyword; ranks 23 and 25 do, and #2 or a refresh adds them. | score.md:8; runner.py:86; scored rows 22, 24 | Prompt: put gaps in a separate `gaps` field, not in `reason` |
| 7 | med | defect | The caches are keyed by date only. Changing function, query or `--max` the same day silently reuses the old people and scores. | p7:66, 88 | Add a short hash of query, location, keywords and limit to the filename |
| 8 | med | defect | `/play7 sales` is documented, but the CLI has no function flag; only campaign.json's `function` is read. | play7.md step 1 | Add `--function`, or delete the sentence |
| 9 | med | defect | A treg failure is an uncaught traceback: `run_one` catches only `BudgetExceeded`. A budget under about $0.10 still asks for 100 rows under a cap below the measured price, so a refusal is likely (not tested live). | cli.py:45-49; p7:70-74 | Catch `TregError`; shrink `limit` to what the cap affords |
| 10 | med | proposal | Text is cut to 600 characters before scoring; 52 of 100 hit the cut. 25 of 100 show none of the three keywords in the title or stored text, so a low score can mean "not visible". | p7:38 | Raise to about 2,000 and rescore once; no extra treg cost |
| 11 | med | proposal | Keywords go in a separate body field, not in `q`, though the code comment says exa reads them from `q`. Whether treg forwards them is unverified. | p7:73-78 | Check the catalog, then add keywords to `q` |
| 12 | low | defect | URL matching only lowercases. A `www.` or trailing-slash variant was added twice (reproduced). | p7:65, 83; runner.py:48-52 | One shared URL normaliser |
| 13 | low | defect | Imported tiers ("Strong Fit") sort below any numeric score, so deep-map people miss the top-3 column. | runner.py:90 | Map tiers to numbers |
| 14 | low | defect | `years_in_role` runs to today even when the job ended. Two rows show ended jobs (Mar 2025, Jul 2026); neither is on the bench. | p7:93 | Leave blank when the current entry has an end date |

**Checklist items with no defect**
- **Score prompt:** keywords are not the only criterion, but they dominate. Three of the top 20 have under a year in role and still score 8, despite the 2-6 year target.
- **`years_in_role`:** this is time in the current title, not experience. "0.2y" in the anonymised column will undersell a senior person.
- **Shared file:** another function writes to the same bench with its own `role`. That is safe once #1 is fixed.
- **`agreed`:** accepts y/yes/true/1, any case. "x" or "agreed" silently counts as no.
- **Cost:** the $0.20 worst case is a sound reservation against $0.097. The cursor loop is dead code for exa.
- **`candidates_file`:** campaign.json is correct. The config.py:65 default (`runs/talent-map/…`) is a path play 7 never writes; derive it from the slug.

**Bench reach:** none of the 12 play 4 rows in `runs/` has a title containing "backend engineer", so role matching would offer this bench to none of them.

### Missing test
Run play 7 twice on the same day with more people than `shortlist`, and assert that the second run appends nothing and leaves the file byte-identical. The current test has only two people, so the shortlist cut never applies and #2 passes unseen. Next: the scorer returns `{}` for a batch, and no score-0 row reaches the bench.

### Open questions for the owner
- Is a floor of 7 right, even if a month adds nobody?
- Should the monthly run rotate the query (adjacent titles, second keyword set) instead of repeating it? I recommend rotating; a repeat mostly buys known people.
- Should titles such as "Senior Software Engineer" count as fitting `backend engineer`? Without that, play 4 rarely uses the bench.
- Does treg replay an identical call a month later? The idempotency key is built from the inputs only, so a "refresh" might return the stored answer. Check the key lifetime.
- Should `years_in_role` be shown to hiring managers, or total experience?

## Play 8: unposted role

**Verdict**
- **Works as intended?** Partly. The code path and gate run, but "no posting" is unproven, and the current two-index check has no recorded live run.
- **Biggest risk:** the list runs dry after about 4 weekly runs. Separately, the existing CSV claims a candidate that nobody has agreed to.
- **Biggest cheap win:** drop already-pitched domains *before* the 20-company slice (one line).

Basis: code at 028d5b8 (`runner.py`, `treg.py` and `cli.py` were being edited by someone else while I reviewed). "Simulated" means fake calls in a scratch folder. No treg calls, no spend; 40 tests pass.

| # | Severity | Type | Finding | Evidence | Smallest fix |
|---|---|---|---|---|---|
| 1 | high | defect | **Pool starves.** `find` slices the first 20 growth rows, then skips pitched ones. Simulated with a stable list order: 5 rows a week for 4 weeks, then 0 rows and 0 screened, with the $0.038 list bought each time. Order does look stable: the live three are the first three eligible rows of the 23 Dec watchlist. That watchlist holds 297 eligible companies; play 8 only ever sees the first 100 rows. Play 3 has the same slice. | `p8:39-43`, `p3:56-60`; `runs/watch/companies.csv` | Filter `skip` before slicing, in both plays. Later, page by token as `watch.build` does. |
| 2 | high | defect | **Live CSV makes a false claim.** All 3 rows say "I'm working with a backend engineer" with `candidates_ready` 0; the bench has 0 agreed of 20. The rows predate the gate. The gate also sits only in `find`/`check`, so a same-day rerun with cached targets bypasses it (simulated: 5 rows, 0 ready). | p8 `plays.csv`; `runner.py:111-112`; `p8:37,51` | Do not load this CSV. Run the gate before the cache read. Owner decides whether to release the 3 domains, now marked as pitched. |
| 3 | high | proposal | **"No posting" is one title string.** Only `backend engineer` is sent, and the returned title is never inspected. How the providers match "Software Engineer, Backend" or "Senior Backend Developer" is not established in the repo. An untracked company also reads as "no posting"; play 3 found 3 companies PredictLeads did not track. | `companies.py:95-102`; DECISIONS:20 | Approve the PredictLeads confirm, and compare its titles with a backend synonym list. Its current play 3 form tests for *any* opening, which is too strict here. |
| 4 | high | proposal | **Growth may be in the wrong country.** InfoStride's careers page today lists 5 roles, all in Noida or Mohali, including Senior Data Engineer. The bench is Austin. 115 of the 297 eligible companies are IT Services, against an ICP of software companies. | plays.csv row 2; infostride.com/careers; `icp.example.yaml` icypeas industry | Play 8 override in the ICP: drop "IT Services and IT Consulting" (leaves 182). |
| 5 | med | defect | **One bad call loses the run.** A `TregError` on one domain escapes `find` with nothing cached (simulated). `BudgetExceeded` mid-screen does the same. Under `week fri` it is a traceback. | `p8:44`; `runner.py:127-128`; `cli.py:45-49` | On `TregError`, skip the company (unknown is not "no posting"). On `BudgetExceeded`, return what was found, like `p5:107`. |
| 6 | med | proposal | **Leader pitch falls to executives.** 2 of 3 rows reached a CEO or Founder, one with an off-domain email. The ladder also passes through Head of Talent and IT Director. Only Warmly matches the intended contact. | plays.csv rows 1-2; `runner.py:137-139` | `FALLBACK = False` for play 8, or allow CEO/Founder only under a size limit. Costs volume. |
| 7 | med | proposal | **Opener wastes the candidate.** It gives no years, stack or location, though the command promises "one strong, anonymized candidate". | `openers.8`; `play8.md` | Add `{years}` and one skill from the top agreed row (small code change too). |
| 8 | med | defect | **"Anonymised" text can name the employer.** `anonymised()` copies `reason` verbatim; 3 of 20 bench rows name the current employer there or in the title (e.g. "at Teleport since Sep 2024"). | `runner.py:98-101`; candidates.csv lines 3, 11, 12 | Strip `company` from the text. |
| 9 | med | defect | **Worst case is understated.** Own-list cost ignores list length: 200 domains reserve up to $6.96 for screening alone, but `--max 5` prints $2.19. The second email lookup ($0.05 a row) is also missing. README says "about $0.30". | `p8:14-15`; `cli.py:19-22`; `spine.py:88-89`; README:64 | Add domains × ($0.0098 + $0.025) for own lists and a second `EMAIL_CAP`. |
| 10 | low | defect | **Invented growth.** With no growth figure, the signal prints the threshold as fact ("+10%", simulated). All 3 live rows had real figures. | `p8:46` | Skip rows without a figure. |
| 11 | low | defect | **Wrong LinkedIn link.** `no_contact` rows put the *company* page in the contact's `linkedin_url` column (simulated). | `p8:31`; `runner.py:140-144` | Blank it in `_target`; `evidence_url` already holds it. |

**Checked, no change needed:** `{role}` fills correctly, pitched and suppressed domains are excluded, and the dry run shows the agreed count.

**Not recorded in DECISIONS**
- The commit message says the live run's limit-5 check only ever asked hirebase. So "3 of 3 passed", which justifies `SCREEN_PER_TARGET = 4`, was not measured on the current check.
- The executive fallback and the candidate-free opener both depart from the command's wording.

**Plays 3 and 8 compete.** 171 of the 297 companies also fit play 3's growth and size filters, including 14 of the first 20. Whichever runs first takes them. I would run play 3 first each month: "zero posts" is the rarer signal (about 14% pass). Play 8 then takes the rest.

### Missing test
Run play 8 on consecutive dates with a 100-row growth list and `max_companies=1`, with the first 4 domains already in an old `plays.csv`. Assert that the fifth company is returned. This fails today and covers finding 1. The existing `test_play8_skips_pitched_in_find` cannot catch it: it has two companies and asserts only `!= ["cirasync.com"]`, which an empty result satisfies. Next in value: a `TregError` on the first domain should not lose the second.

### Open questions for the owner
- Approve PredictLeads at $0.04 a kept company, matching role titles rather than any opening?
- Should IT Services firms be excluded from play 8?
- If no engineering leader is found, skip the company or pitch the CEO?
- Release CiraSync, InfoStride and Warmly for a later pitch? I could not confirm Warmly's openings: its Dover job board did not render.
- Should play 3 get first pick each month?
- How long does treg keep idempotency keys? The key has no date (`treg.py:19-21`), so a weekly rerun sends the same one. Long retention would replay old "no posting" answers. Needs a treg docs check.
- Who will mark agreed candidates? Play 8 cannot run until one row is marked.

