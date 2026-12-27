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
