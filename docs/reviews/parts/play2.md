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
