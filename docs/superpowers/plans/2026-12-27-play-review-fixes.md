# Play review fixes: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the code defects the eight independent reviewers found, so no play ships a false claim, loses paid work, or starves its own pool; and stage every owner proposal as a gated task with the exact edit.

**Architecture:** Fixes land in the shared spine first (runner, cli, spine, companies: Tasks 1 to 4), because most findings were raised against several plays at once; then per play (Tasks 5 to 7); docs last (Task 8). Proposals (Task 9) touch only `campaign.json`, `config/icp.yaml` and prompt copy, and run only after Uday's written yes per item. Every defect gets a test that fails before and passes after.

**Tech Stack:** Python 3.12 through `uv`, pytest, the `treg` CLI (never called in tests: `call` is a fake), `claude -p` (never called in tests: `fn` is a fake).

**Spec:** `docs/reviews/2026-12-27-play-review.md` (cross-play table X1..X15, owner decisions 1..7, and one report per play under `parts/`, cited below as P<play> #<n>).

## Global Constraints

- Python only through `uv run`; tests `uv run pytest -q`; 45 pass today and must keep passing after every task.
- Never edit `config/` or `campaign.json` in Tasks 1 to 8. Those edits are Task 9, each gated on Uday's yes (CLAUDE.md: propose before changing thresholds, titles, copy, ICP).
- No treg spend in any task. A live re-measure (Task 8) is one `--budget 0` dry run per play plus at most one $0.30 run of play 4, asked first.
- Every fix a reviewer traced to a `runs/` CSV is fixed in code, not by editing the CSV. Hand-patching a live CSV is a separate owner decision (decision 7).
- A new or changed treg call, cap or price gets its row in `TOOLS.md` in the same commit (CLAUDE.md).
- Every task ends with a one-line DECISIONS.md entry, dated 2026-12-27 (or the day it lands), and a commit.
- Fakes shaped like the real rows in `tests/test_plays.py` (`fake`, `aiark`), `tests/test_watch.py`, `tests/test_play4.py`; new tests follow those patterns and the `conftest.py` log redirect.

## Review Focus

1. A provider outage during `week wed`: plays 5 and 6 must still run and the user must see one line per failed play (Task 1 test `test_week_continues_after_treg_error`).
2. A same-day rerun with a larger budget after a `budget` stop: the stopped company is retried, not skipped, and appears once in plays.csv (Task 1 test `test_budget_row_is_retried_once`).
3. The bench saved from Excel with a BOM and semicolons: the run refuses rather than blanking 20 names (Task 2 test `test_bench_rejects_changed_headers`).
4. A hirebase row with `date_posted: null` on an own-list run: `None`, not a traceback (Task 3 test `test_check_null_date_returns_none`).
5. Apollo enrich returning `person: {}` for a departure: not a pitch (Task 5 test `test_confirm_table`).

---

### Task 1: Discovery never loses paid work; failed rows are retried (X1, X2)

**Files:**
- Modify: `src/hiring_signals/runner.py` (`pitched_domains`, `run`), `src/hiring_signals/cli.py` (`run_one`), each play's `find`: `plays/p1_empty_seat.py:55`, `p2_new_boss.py:114`, `p3_quiet_hiring.py:56`, `p4_stale_opening.py:109`, `p8_unposted_role.py:39` (p5 already breaks on `BudgetExceeded` at :107)
- Test: `tests/test_runner.py` (new), `tests/test_plays.py`

**Interfaces:**
- Produces: `runner.RETRY_FLAGS = {"error", "budget"}`; `runner.retryable(row: dict) -> bool` (flags string or list contains one of RETRY_FLAGS); `runner.pitched_domains` excludes retryable rows; `runner.run` drops retryable cached rows before the loop so they run again and are written once. `cli.run_one` returns 2 on `TregError` and logs `run` with `stopped="error"`. Every play's `find` returns the targets found so far on `BudgetExceeded`, and on `TregError` for one company logs `log.event("discovery_error", domain=..., error=...)` and continues.

- [ ] **Step 1: Write the failing tests** in `tests/test_runner.py`

```python
def test_pitched_domains_skips_retryable_rows(tmp_path):      # plays.csv with flags "error", "budget;no_email", "" → only the third domain is pitched
def test_budget_row_is_retried_once(tmp_path, monkeypatch):    # rows.json holds a "budget" row; rerun with budget 1 → plays.csv has that domain once, flags without "budget"
def test_own_list_continues_after_treg_error(tmp_path, monkeypatch):  # check() raises TregError on domain 1 of 3 → targets has 2, log has one discovery_error
def test_week_continues_after_treg_error(monkeypatch, capsys): # cli.run_one with a call that raises TregError on the first call → returns 2, prints one "stopped:" line, no traceback
```
and in `tests/test_plays.py`, one per play (`test_play{3,4,8}_find_keeps_targets_on_budget_stop`): a fake whose Nth call raises `BudgetExceeded` via a `Budget(cap)` sized to stop after the first keeper → `find` returns 1 target, not an exception. For p1 and p2 the same with `watch.confirm` / `arrival_detail` raising `TregError` on the second candidate → the first survives.

- [ ] **Step 2: Run** `uv run pytest -q tests/test_runner.py tests/test_plays.py -k "retry or retryable or budget_stop or continues"` → FAIL (attribute errors, exceptions escape).

- [ ] **Step 3: Implement** `retryable(row)` and `RETRY_FLAGS` in `runner.py`; filter them out of `pitched_domains` (the flags column is `;`-joined) and out of `rows` at the top of `run` (the cached dicts have the joined string too). In `run`'s own-list loop wrap `play.check` in `try/except TregError` → `log.event("discovery_error", domain=d, error=str(e)[:300])`, continue. In each `find` listed above, wrap the per-company body: `except TregError` → log and `continue`; `except BudgetExceeded` → `break` (return `out`). In `cli.run_one` add `except TregError as e: print(f"stopped: {e}", file=sys.stderr); log.event("run", ..., stopped="error"); return 2`.

- [ ] **Step 4: Run** `uv run pytest -q` → all pass.

- [ ] **Step 5: Commit** `fix: discovery keeps paid targets on a provider error or budget stop; error and budget rows are retried`, plus the DECISIONS line.

---

### Task 2: No false candidate claims (X3, X8, X10; P6 #1 #3 #10; P7 #2 #3 #4)

**Files:**
- Modify: `runner.py` (`_finish`, `anonymised`, `import_shortlist`), `llm.py` (`skills`, `_batched` cut), `prompts/skill.md`, `plays/p6_real_requirement.py` (`_with_skill`), `plays/p7_talent_map.py` (`read_bench`, `run`)
- Test: `tests/test_plays.py`, `tests/test_runner.py`

**Interfaces:**
- Produces: `runner.candidates(cfg, role, skill)` unchanged, but `_finish` calls it with `row.get("role") or cfg.get("talent_role")`; `runner.anonymised(r)` never contains `r["company"]` or `r["name"]` (case-insensitive removal, collapsed spaces); `llm.skills(descriptions: list[str], roles: list[str] | None = None, fn=ask)` sends `{"description", "role"}` items, description cut at 6000; `p6._with_skill` drops a target whose skill is empty and logs `event("row_error", domain=, error="no_skill")`; `p7.read_bench(path) -> list[dict]` reads `utf-8-sig` and raises `SystemExit` when the file exists but `set(COLUMNS) - set(fieldnames)` is non-empty; `p7.run` appends only `scored[:shortlist]` rows not already known and never a row with `score == 0`; the `scored-<date>` cache is written only when no batch failed.

- [ ] **Step 1: Write the failing tests**

```python
def test_finish_blank_role_counts_only_talent_role(tmp_path):   # bench: agreed GRC architect + agreed backend engineer; row role "" → candidates_ready == 1
def test_anonymised_redacts_company_and_name():                  # reason "Senior Backend Engineer at Teleport since 2024", company "Teleport" → "Teleport" not in result
def test_play6_drops_target_when_sonnet_fails(tmp_path, monkeypatch):  # llm.ask raises → find returns [] and log has row_error no_skill; skills() payload carries role
def test_play7_same_day_rerun_appends_nothing(tmp_path, monkeypatch):  # 30 fake people, shortlist 20; run twice → bench has 20 rows, file bytes identical
def test_play7_failed_batch_not_appended_not_cached(tmp_path, monkeypatch):  # score fn raises for one batch → no score-0 row in bench; scored-<date>.json absent
def test_bench_rejects_changed_headers(tmp_path):               # candidates.csv written with BOM and "name;title;..." → read_bench raises SystemExit; with BOM and real commas → names intact
```

- [ ] **Step 2: Run** them → FAIL.

- [ ] **Step 3: Implement** as the Interfaces block says. `skill.md` gains one sentence after "Never a restatement of the job title": `Each item carries "role", the posted title: never answer with it or a rewording of it.` In `p6._with_skill`, pass `[t["role"] for t in targets]` as `roles`. In `p7.run`, compute `failed = sum(1 for s in scores if not s["score"] and not s["reason"])`, print it when non-zero, skip the cache write when non-zero.

- [ ] **Step 4: Run** `uv run pytest -q` → pass.

- [ ] **Step 5: Commit** `fix: candidate counts use the pitch role, anonymised text names no employer, play 6 drops rows Sonnet could not read, play 7 reruns are idempotent and refuse a damaged bench`.

---

### Task 3: Signal truth in the shared helpers (X5, X7, X9; P4 #2; P6 #6)

**Files:**
- Modify: `companies.py` (`post_gone`, `growth_list`), `plays/p4_stale_opening.py` (`qualifies`, `check`), `plays/p3_quiet_hiring.py` and `p8_unposted_role.py` (`find`)
- Test: `tests/test_play4.py`, `tests/test_plays.py`

**Interfaces:**
- Produces: `companies.growth_list(cfg, call, budget, size=100, skip: set[str] = frozenset()) -> list[dict]` drops `skip` domains and rows whose `growth` is `None` before returning, so callers slice an already-filtered list; `p3.find` / `p8.find` call it with `skip=cfg.get("skip", set())` and no longer fall back to `cfg["growth_pct"]`; `p4.qualifies` order: agency, no_date, fresh, no_description, industry, size, no_domain, ats_domain; `p4.check` body includes `"sort_order": cfg.get("sort_order", "asc"), "days_ago": cfg["max_stale_days"]`; `companies.post_gone(url)` is also `True` when the response's final URL (`resp.geturl()`) contains `error=true` or ends with `/oops`.

- [ ] **Step 1: Write the failing tests**

```python
def test_growth_list_skips_pitched_before_slice(monkeypatch):   # 100 fake rows, first 20 pitched, max 5 → p8.find screens rows 21.. and returns 5
def test_growth_row_without_figure_is_dropped():                # growth None → not in growth_list
def test_check_fresh_post_at_off_band_company_is_none():        # 1001-5000 company, 3-day-old post → p4.check returns None
def test_check_null_date_returns_none():                        # date_posted None → None, no TypeError
def test_play6_check_sends_desc_and_days_ago(monkeypatch):      # body captured: sort_order "desc", days_ago 45
def test_post_gone_on_greenhouse_redirect(monkeypatch):         # urlopen fake whose geturl() ends with "?error=true" → True; plain 200 → False
```

- [ ] **Step 2: Run** → FAIL.  **Step 3: Implement** per Interfaces.  **Step 4: Run** `uv run pytest -q` → pass.

- [ ] **Step 5: Commit** `fix: growth lists skip pitched domains before the slice and never invent a figure; own-list checks test age before band; closed Greenhouse posts count as gone`, and update the `post_gone` and `growth_list` rows in `TOOLS.md`.

---

### Task 4: Honest estimates and flags (X4, X6)

**Files:**
- Modify: `cli.py` (`_estimate`, `run_one`), `runner.py` (flag branch at the email step), each play module (one constant `OWN_USD`), `plays/p2_new_boss.py` (`LADDER = False`)
- Test: `tests/test_plays.py::test_cli_dry_run` extended, `tests/test_runner.py`

**Interfaces:**
- Produces: play module attributes `LADDER: bool = True` (False when the play supplies the contact: p2) and `OWN_USD: float` (worst case per own-list domain before the ladder: p1 `0.04 + HEADCOUNT_CAP`, p2 `5 * ROW_USD`, p3 `0.0098 + CHEAP_JOBS + CONFIRM`, p4 and p6 `OWN_ROWS * ROW_USD`, p5 `JOBS_CAP + len(recruiter_titles) * PERSON_CAP`, p8 `0.0098 + POSTING_CAP`); `cli._estimate(play, cfg, domains: int | None) -> float` = `(domains * play.OWN_USD if domains else play.estimate(cfg)) + cfg["max_companies"] * per`, where `per` = `PERSON_CAP × titles` with titles 0 when `not LADDER`, `len(executive_titles)` when `not FALLBACK`, else both ladders; plus `2 * EMAIL_CAP` (the retry) and the phone cap when configured. `runner.run` flags any `email_verified` other than `valid` with the verdict itself, or `unverified` when blank.

- [ ] **Step 1: Write the failing tests**: `test_estimate_play2_has_no_ladder`, `test_estimate_own_list_scales_with_domains` (100 domains on play 3 > 5 companies' estimate), `test_catch_all_email_is_flagged`.
- [ ] **Step 2: Run** → FAIL.  **Step 3: Implement.**  **Step 4: Run** `uv run pytest -q` → pass.
- [ ] **Step 5: Commit** `fix: worst case prices own lists per domain, skips the ladder plays never run, counts the email retry; every non-valid email verdict is flagged`.

---

### Task 5: Play 1 and the watch (P1 #1 #2 #3 #7 #8 #9 #10 #14 #15; P2 #2 #3)

**Files:**
- Modify: `watch.py` (`confirm`, `arrival_detail`, `departures`, `snapshot`), `plays/p1_empty_seat.py` (`find`, `_ladder` target), `spine.py` (`person`), `companies.py` (`ATS_DOMAINS`), `cli.py` (`week` branch)
- Test: `tests/test_watch.py`, `tests/test_plays.py`

**Interfaces:**
- Produces: `watch.confirm(cand, call, budget) -> dict | None` returns `None` when `person` is empty, and `None` (still employed) when the current domain equals `cand["domain"]` **or** `norm_name(org name) == norm_name(cand["company"])`; `watch.arrival_detail` picks the current job whose `organization_name` normalises to `cand["company"]` (first current job only when no entry carries `organization_name`), returns `None` when its title fails `title_matches(leader_titles)` or hits `title_excluded`, and `started` is `""` when that job has no start date; `watch.departures(prev, cur, watched: set[str] | None = None)` drops candidates whose domain is not in `watched` and returns every departed leader per company (the caller stops after the first confirmed per domain); `p1.find` buys at most `CANDIDATES_PER_TARGET * max_companies` confirms and puts `left_name` and `left_linkedin` on the target; `spine.person(domain, titles, call, budget, company=None, exclude_name: str | None = None)` skips a hit whose name equals `exclude_name` (case-insensitive) and the runner passes `t.get("left_name")`; `p1` target `role`/`left_title` is the matched title from `leader_titles` (via a `companies.matched_title(title, wanted) -> str | None` helper), not the raw Apollo string; `cli.main` skips `run_watch("snapshot")` when `a.budget <= 0`; `watch.snapshot` refuses to write (raises `SystemExit`) a snapshot with zero rows or fewer than half the previous one's; `companies.ATS_DOMAINS` gains `calendly.com, linktr.ee, bit.ly, jotform.com, lnk.bio, beacons.ai`.

- [ ] **Step 1: Write the failing tests**: `test_confirm_table` (empty person → None; alias domain same name → None; same domain new title → None; real move → dict), `test_arrival_detail_matches_company_and_title` (side job first, org match picks the right one; "Fractional CTO" → None; no start → ""), `test_departures_ignores_unwatched_and_keeps_all_per_company`, `test_play1_contact_is_not_the_leaver` (people finder returns the departed name first → the second hit is the contact), `test_play1_caps_confirms` (12 candidates, max 2 → at most 6 enrich calls), `test_week_dry_run_takes_no_snapshot`, `test_snapshot_refuses_empty_or_collapsed`, `test_link_hosts_are_not_companies`.
- [ ] **Step 2: Run** → FAIL.  **Step 3: Implement.**  **Step 4: Run** `uv run pytest -q` → pass.
- [ ] **Step 5: Commit** `fix: play 1 confirms a departure only when Apollo proves it, never pitches the leaver, caps confirms, keeps dry runs from writing snapshots`, update the Apollo rows in `TOOLS.md`.

---

### Task 6: Plays 2 and 3 (P2 #4 #9 #11 #16; P3 #4 #8 #12)

**Files:**
- Modify: `plays/p2_new_boss.py` (`parse`), `spine.py` (`email`), `plays/p3_quiet_hiring.py` (`_no_jobs_confirmed`), `companies.py` (`growth_pct`)
- Test: `tests/test_plays.py`, `tests/test_treg.py`

**Interfaces:**
- Produces: `p2.parse` scans every open position group for a matching leader position, returns `None` when the top-level company name and the position group's company name both exist and `norm_name` differs, and `None` when the company name is empty; `spine.email` also retries by name + domain when the LinkedIn lookup returns no email at all; `p3._no_jobs_confirmed(domain, call, budget) -> bool` catches only a `TregError` whose text contains `400` (unconfirmed, reservation left as charged) and re-raises anything else (Task 1's `find` guard then skips the company and logs), and treats a missing `no_active_openings_confirmed` as `False`; `companies.growth_pct(wf, months)` returns `None` when fewer than `months + 1` monthly points exist, and the value is formatted with `:g` where it reaches a signal.

- [ ] **Step 1: Tests**: `test_parse_side_role_first_still_finds_leader`, `test_parse_company_mismatch_is_dropped`, `test_email_retries_by_name_on_empty_result`, `test_confirm_reraises_non_400_and_fails_closed_on_missing_meta`, `test_growth_pct_needs_full_history`.
- [ ] **Step 2: Run** → FAIL.  **Step 3: Implement.**  **Step 4: Run** → pass.
- [ ] **Step 5: Commit** `fix: play 2 reads every open position and rejects company mismatches; email retries on an empty lookup; play 3 fails closed on PredictLeads errors`.

---

### Task 7: Plays 5, 7 and 8 small defects (P5 #1 #2 #5 #7 #14; P7 #7 #12 #13 #14; P8 #2 #11; P6 #14 #15)

**Files:**
- Modify: `plays/p5_missing_recruiter.py` (`has_recruiter`, `live_roles`, `check`), `spine.py` (`person` gains `exclude_titles: bool = True`), `companies.py` (new `linkedin_key(url) -> str`), `plays/p7_talent_map.py` (cache names, `years_since`), `runner.py` (`import_shortlist`, `candidates` sort), `plays/p8_unposted_role.py` (`_target`), `runner.run` (gate), `llm.py` (`ask`)
- Test: `tests/test_plays.py`

**Interfaces:**
- Produces: `p5.has_recruiter` calls `spine.person(..., exclude_titles=False)` so assistant, interim and fractional recruiters count as recruiters; `p5.live_roles` strips the query string before the job-id regex and raises `TregError` for anything but a 404 (Task 1 guard skips the company); `p5.check` uses `companies.jobs(..., limit=25)` and counts distinct titles that pass `title_matches(cfg["job_titles"])`; `companies.linkedin_key(url)` lowercases, strips scheme, `www.`, query and trailing slash, and is the dedup key in `p7.run`, `read_bench` and `import_shortlist`; p7 caches are named `people-<date>-<hash8>` where the hash is sha1 of `(talent_query, talent_location, talent_keywords, limit)`; `p7.years_since` returns `""` when the provider row carries an end date (`title_until` or `end_date` non-empty); `runner.import_shortlist` maps tiers to scores `{"Strong Fit": 9, "Good Fit": 7, "Possible Fit": 5}` (unknown tier → 5); `p8._target` sets `linkedin_url` to `""` (the company page stays in `evidence_url`); `runner.run` calls `play.gate(cfg)` before reading the cache when the play defines one (p8 exposes `gate = _needs_candidate`); `llm.ask` adds `--tools ""` to the `claude -p` argv (verify once by hand: `echo hi | claude -p --tools "" --output-format text`).

- [ ] **Step 1: Tests**: `test_play5_check_runs_under_cap_and_counts_engineering_titles`, `test_fractional_recruiter_counts_as_recruiter`, `test_live_roles_strips_query_and_reraises_429`, `test_linkedin_key_variants_dedupe`, `test_play7_cache_keyed_by_query`, `test_years_since_blank_for_ended_job`, `test_import_tiers_sort_above_zero`, `test_play8_gate_runs_before_cache`, `test_play8_no_contact_row_has_no_linkedin`.
- [ ] **Step 2: Run** → FAIL.  **Step 3: Implement.**  **Step 4: Run** → pass.
- [ ] **Step 5: Commit** `fix: play 5 own list fits the cap and counts the function's live titles; LinkedIn URLs dedupe by one key; play 7 caches follow the query; play 8 gate precedes the cache`, update the play 5 own-list row in `TOOLS.md`.

---

### Task 8: Docs and the re-measure (X15; P2, P4, P5, P6 docs items)

**Files:**
- Modify: `README.md` (plays table costs, "What a run produces" adds `candidates`, routes paragraph says `off_domain` rows are flagged not dropped), `.claude/skills/play2/SKILL.md` ("only from agreed rows", no "3"), `.claude/skills/play5/SKILL.md` (own-list path has no LinkedIn confirmation), `TOOLS.md`, `DECISIONS.md`

- [ ] **Step 1:** Dry-run every play (`--budget 0`), paste the worst cases into the README table as "worst case" next to the measured column; mark measured figures with their dates.
- [ ] **Step 2:** Ask Uday for one $0.30 play 4 run at the 90-day ceiling (`--max 2`); if yes, record yield and cost in DECISIONS and the table.
- [ ] **Step 3:** `uv run hiring-signals tools` after the run: every tool called must be in `TOOLS.md`; fix any drift line.
- [ ] **Step 4: Commit** `docs: costs re-measured, candidates column and flag semantics documented`.

---

### Task 9: Owner proposals (gated: one sub-task per yes from Uday)

Each sub-task is the exact edit plus the test or dry run that proves it. None runs without a written yes on that item. My recommendation is in bold.

| id | spec | edit | recommendation and reason |
|---|---|---|---|
| 9a | X13 | `config/icp.yaml` and `config/icp.example.yaml`: quote `"Technology, Information and Internet"` in the icypeas `industry.include` list | **Yes, first.** Pure spelling fix; the watchlist returned 585 of 1,000 asked and 0 rows of that label. Then `watch build` ($0.38) and re-count the play 3 pool. |
| 9b | X12, P4 #3, P5 #11, P6 open q | new code drop in `p4.qualifies` (plays 4, 6) and `p5.find`: description or title matching `clearance\|TS/SCI\|top secret\|polygraph` → `"cleared"`; the regex lives in campaign.json `exclude_description_regex` so the owner edits it | **Yes.** ICP statement says cleared work is turned down; 4 of 12 play 4 companies required it. Free. |
| 9c | X11, P1 #16, P2 #13, P4 #4 | campaign.json `contact_titles` and `leader_titles` gain `VP of Software Engineering`, `SVP Engineering`, `Director of Software Engineering`, `Head of Software Engineering`, `Chief Technical Officer`; `companies.EXCLUDE_WORDS` gains `part-time`, `deputy`, `office of the`, `acting`, `board member` | **Yes.** Tebra's real contact would be missed today. `title_matches` test extended. |
| 9d | P4 #5, P6, P8 #6, decision 2 | remove `Head of Talent` from `contact_titles` | **Yes.** That person is the in-house competitor for a recruiting pitch; no live row needed the rung. |
| 9e | P3 #6, P8 #6 | `FALLBACK = False` on p3 (executives only) and on p8 (leaders then executives, but never Head of Talent / IT Director) | **Yes for p3** (the opener is a CEO question). **p8: keep the fallback to CEO/Founder only** (`FALLBACK_TITLES = executive_titles`), since 2 of 3 live rows needed it; drop Head of Talent via 9d. |
| 9f | P1 #13 | p1 ladder: when the departed title is CTO, executives first; else leaders first | **Yes.** Matches "most senior leader still there". Code only, no config. |
| 9g | decision 1, P3 #1 | openers.3: `You've grown the team {growth_pct}% in {growth_months} months and I can't find a single open role. Growing through referrals?` | **Yes.** Says exactly what the two checks prove. |
| 9h | decision 1, P5 open q | openers.5: `{open_roles} open roles and I couldn't see anyone in talent acquisition. Want me to take the first one off your plate?`; and 9i names it | **Yes.** |
| 9i | P5 #12 | `live_roles` returns the first live title into `role`; openers.5 ends `...take {role} off your plate?` | **Yes.** Specific beats generic; the title is already fetched. |
| 9j | P4 #10 | openers.4: `Your {role} post has been up for {days_live} days. {offer}` | **Yes.** Day 89 reads as 89, not "over two months". |
| 9k | P6 #11 | `plays.6.offer_with_candidates`: `I know {n} engineers with that background.` (per-play override read by `spine.opener` when present) | **Yes.** The shared line names `talent_role` after a skill-specific opener. Small code change: `cfg.get("offer_with_candidates")` already flattens per play via `for_play`. |
| 9l | P8 #7 | openers.8 gains `{candidate}`: the top agreed row's `anonymised()` text, set in `_finish` | **Yes.** The command promised "one strong, anonymized candidate"; the data is in the row already. |
| 9m | P7 #5, decision 3 | `plays.7.min_score: 7`; `p7.run` appends only rows at or above it | **Yes.** 47 of 100 qualify today; without a floor the bench decays to 1-4 scores within four months. |
| 9n | P7 open q | monthly query rotation: `functions.<f>.talent_queries: [..]`, run picks the one not used last | **Later.** Measure first: run the second month and see how many new rows the same query adds. |
| 9o | P2 #5, decision 3 | sort play 2 targets by `signal_date` descending | **Yes** (code only). Window stays 2 months; owner may cut to 1 after one live month. |
| 9p | P2 #6 | page 1 of AI Ark when unpitched targets < max | **Later.** Check first whether AI Ark's order is stable (compare two Mondays' `targets.json`). |
| 9q | P8 #4, decision 4 | `plays."8".industry.icypeas.industry.exclude` gains `IT Services and IT Consulting` | **Yes.** 115 of 297 eligible rows are consultancies; the live InfoStride roles were in Noida. |
| 9r | P8 #3, decision 5 | PredictLeads confirm in play 8, matching titles against a `talent_role_synonyms` list from campaign.json | **Yes at $0.04 a kept company.** "No posting" from one title string is the weakest proof in the eight plays; worst case 5 targets $2.19 → $3.00. |
| 9s | P3 #11, decision 3 | `SCREEN_PER_TARGET` 4 → 7 for play 3 | **Yes.** At 14% pass, 4 screens yield 3 of 5 wanted. |
| 9t | P3 #10 | growth ceiling `plays.3.growth_max_pct: 100` and `plays.8` the same | **Yes.** 700% in six months is an acquisition or a profile fix, not referral hiring. |
| 9u | P1 #12 | `plays.1.ceo_under_employees` 50 → 100 | **Yes.** The watchlist's smallest company is 50, so 50 never fires. |
| 9v | P1 #4, decision 3 | p1 reads the old job's `end_date` from the enrich and drops departures older than `plays.1.max_departure_days: 60` | **Yes, 60.** Apollo's refresh date is not the departure date; 41 of 249 rows were last refreshed before December. |
| 9w | X2, decision 6 | `no_contact` and `no_email` rows eligible again after `retry_after_days: 30` (runner reads the run folder date) | **Yes, 30.** Finders improve month to month; a company is not pitched by being skipped. |
| 9x | decision 5 | reject cache for plays 3, 5, 8: `runs/rejects.csv` (domain, play, date), skipped for 60 days | **Yes, 60.** Reach more than cost: it moves each run to new companies. |
| 9y | decision 5 | play 5 monthly instead of Wednesday | **Not yet.** One live page is too little evidence; decide after four Wednesdays with the log's `tools --since`. |
| 9z | decision 7 | the three play 8 rows, play 5's 12-23 rows and play 2's mangled flags: do not send; release the domains by moving the rows to `runs/suppression.csv` with a reason column, or delete the folders | **Release play 8's three** (never a true pitch); keep play 5's as pitched (the signal may hold); clear play 2's flags by hand since the emails are `valid`. |

- [ ] For each approved id: write the test or the dry-run check named in its row, apply the edit (Uday edits `config/` himself once the ICP is approved; campaign.json edits are his too unless he says "you do it"), run `uv run pytest -q`, one DECISIONS line `2026-12-xx Play N (Uday): ...`, commit.

---

## Self-review notes

Spec coverage: X1..X10 → Tasks 1 to 7; X11, X12, X13 → Task 9 (owner); X14 (idempotency key lifetime) → no task: it is a check on the first Monday with two snapshots, recorded in TOOLS.md; X15 → Task 8. Every P<n> defect item is in Tasks 1 to 7 except P1 #6 (a pending-departures file: deferred until 9v fixes what "recent" means, otherwise the file fills with old departures) and P1 #11 (own-list leaves data flagged unconfirmed: folded into Task 4's `OWN_USD` plus a `flags` append of `unconfirmed` in `p1.check`, add to Task 4). Types: `retryable`, `RETRY_FLAGS`, `OWN_USD`, `LADDER`, `exclude_name`, `exclude_titles`, `linkedin_key`, `matched_title`, `gate` are each defined once and used by name in later tasks.
