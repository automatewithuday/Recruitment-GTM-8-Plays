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
