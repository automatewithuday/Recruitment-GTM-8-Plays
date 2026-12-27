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
