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
