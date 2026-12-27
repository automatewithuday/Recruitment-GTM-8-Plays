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
