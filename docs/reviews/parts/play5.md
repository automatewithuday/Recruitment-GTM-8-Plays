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
