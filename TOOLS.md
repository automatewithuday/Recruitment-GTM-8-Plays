# Tools: what each play calls, what it costs, what the provider can and cannot do

One row per tool per play. `reserve` is the amount `budget.add` sets aside before the call (the code constant);
`measured` is what treg's ledger charged, with the date. Every call settles to the charge treg reports.
When a dry run and `treg balance` disagree, fix the constant from the ledger and update this file.
Live usage: `uv run hiring-signals tools [--since DATE]` reads `runs/log.jsonl` and prints calls, errors and spend
per tool, then names any tool the log saw that this file does not list. `tools --errors` lists the failures.

Route suffixes: `treg.<capability>` runs Treg Router Pro; `:flash` picks the cheaper route. Headers used:
`X-Treg-Route-Max-Cost` (treg refuses with 402 `route_max_cost` when no provider fits under it),
`X-Treg-Route-Verify: true` (email verification on every find), `X-Treg-Route-Domain-Match: strict`,
`X-Treg-Route-Strict-Filters: 1` (422 `no_route_candidate` when no provider can apply every filter),
`X-Treg-Route-Exclude: <provider>`. Every call carries an `Idempotency-Key` from its inputs and today's date: a
timeout retry or a same-day rerun replays free, a new day gets fresh data. treg's docs give keys a 24-hour life; a play 4
search did replay after 22 hours (same call id, 2026-12-28), which is why the date is in the key.

## Shared spine (steps 2 to 4 of plays 1 to 6 and 8)

| step | tool | code | reserve | measured | limits | quirks | verified |
|---|---|---|---|---|---|---|---|
| person | `treg.people.search:flash` | `spine.PEOPLE`, `PERSON_CAP` | $0.02 a call, one call per title on the ladder | about $0.002 a call (play 5 probe) | `limit 3`, strict filters | Free tiers usually answer first. Returns a bare LinkedIn handle (baseten.co) or a company web page (wyetechllc.com/about) as the profile URL; `spine.linkedin_url` normalises the handle and drops the page. Finders hold the previous employer for someone months into a job. | 2026-12-27 |
| email | `treg.people.email.find:flash` (free tier first) | `spine.EMAIL`, `EMAIL_CAP` | $0.05 a find, up to 2 finds a row | $0 on the free tier; paid about $0.003 a find (routes benchmark: $0.0114 per valid email with verify inside) | domain match strict; no verify header since 2026-12-28 (the verify is its own call below) | 422 on a bare handle or a web page as `linkedin_url`. `domain_match: false` or `outcome: weak` means the address sits on another company's domain → `off_domain`, never verified; the code retries by name + domain. The finder's own `verified: true` is not a verdict. | 2026-12-28 |
| email verify | `treg.people.email.verify` (free tier first) | `spine.verify`, `VERIFY_CAP` | $0.01 a call | $0 on the free tier; paid about $0.0008 (millionphones answered the probe) | one address a call, only after a find on the right domain | `status` is the verdict (valid, invalid, catch_all, unknown); a failed verify reads `unknown`, so the row is flagged, not sent to. Only `valid` is sent to. | 2026-12-28 |
| phone | `treg.people.phone.find:flash` | `spine.PHONE`, `PHONE_CAP` | $0.06 | about $0.02 (waterfall, FullEnrich-like) | only rows with a `valid` email and `phones_on_best` true | empty on a miss | 2026-12-23 |
| headcount | `treg.companies.enrich:flash` | `companies.headcount`, `HEADCOUNT_CAP` | $0.01 | free tiers usually answer | one domain a call | `employees` may be a range string ("51-200"): the code takes the low end | 2026-12-23 |
| free tier | `treg.people.search:free`, `treg.people.email.find:free`, `treg.people.email.verify:free`, `treg.companies.enrich:free` (30 a day each), `harvestapi.linkedin.job.get:free` (200 a day) | `treg.FREE`, `treg.FREE_ROWS`, `treg.FREE_FIRST` | $0 (the caller's cap still reserved, settled to $0) | $0; 30 calls a day on each id (900 a month), 350 a day and 50 an hour a team (treg.to/free) | `:free` replaces `:flash`; takes max-cost, strict-filter and domain-match headers; refuses `X-Treg-Route-Verify` (422, not counted); covers $0.01 of provider cost, so bodies over `limit 10` skip it | `treg.call` runs it first on every id above and falls back to the paid route on 429 `sponsored_refused` ($0), logged as `free_out`, not an error. `tools` prints spend a day: paid calls, free calls, quota-outs. A 404 on the free job detail is re-raised, not retried paid: the posting is gone either way. | 2026-12-28 |
| benchmark | `treg.people.search`, `treg.people.email.find` (Pro) | `routes.py` | as above | Pro $0.0166 per valid email vs Flash $0.0114 | `hiring-signals routes` only | the one place Pro still runs, to re-measure | 2026-12-23 |

## Play 1: empty seat (`watch.py`, `p1_empty_seat.py`)

| step | tool | code | reserve | measured | limits | quirks | verified |
|---|---|---|---|---|---|---|---|
| watchlist (monthly) | `icypeas.companies.search` | `watch.build`, `companies.GROWTH_ROW_USD` | $0.00038 a row | $0.38 for 1,000 rows | 200 rows a page, paged by token; growth windows 6, 12 or 24 months only; `headcountGrowth {min, timespan}`; `type.exclude` | Asked for 1,000, the current ICP returned 585. Some rows carry a link host as website (calendly.com, linktr.ee, bit.ly, jotform): reviewers 2026-12-27, not yet blocked. | 2026-12-23 |
| snapshot (weekly, $0) | `apollo.people.search` | `watch.APOLLO_SEARCH`, `CHUNK`, `PAGE` | $0 | $0: no contact data comes back | 1,000 domains a call, 100 a page, page cap 500; `person_titles`, `person_seniorities`, `organization_num_employees_ranges` ("min,max"), `organization_locations` | Returns no domain: rows map back through companies.csv by normalised name (14 of 249 unmapped). Matches titles loosely ("Head of Legal Engineering"), the code re-checks. Repeats a person across pages. `last_refreshed_at` is when Apollo looked, not when anyone moved. A snapshot with zero rows, or under half the previous one, is refused (2026-12-27). `week mon --budget 0` takes none. | 2026-12-27 |
| confirm | `apollo.people.enrich` | `watch.APOLLO_ENRICH`, `CONFIRM_USD` | $0.026, at most `CANDIDATES_PER_TARGET × max_companies` a run | $0.026 a success | POST with `id` as a query param (`method="POST"`) | Also yields the full name, LinkedIn URL, `employment_history` with `organization_name`, start and end dates: the old job's `end_date` is the departure date (`left_date`), and play 1 drops departures older than `plays.1.max_departure_days` (60). An empty `person` is not a departure; the same domain or the same normalised employer name means still employed (alias domains). | 2026-12-27 |
| own list | `predictleads.companies.news_events` | `p1.check` | $0.04 a domain | $0.04, a miss included | `categories=leaves`, `found_at_from`, limit 20 | Year-level dates; 1 usable row in 5 in the 2026-12-23 probe, so discovery dropped it. Not in the estimate. | 2026-12-23 |
| dropped | contactout, PredictLeads leaves feed for discovery | — | — | — | — | year-level dates, side roles | 2026-12-23 |

## Play 2: new boss (`p2_new_boss.py`)

| step | tool | code | reserve | measured | limits | quirks | verified |
|---|---|---|---|---|---|---|---|
| search | `aiark.people.search` | `p2.TOOL`, `ROW_USD`, `PAGE` | $0.001825 a row, 50 a page | 0.5 AI Ark credit a row; $0.009 for 5 clean rows | `contact.experience.current.title {mode: SMART}` loose, `duration.currentJob {min, max}` in years and months, `contact.location`, `account.employeeSize {type: RANGE}`, `account.industries {mode: SMART}` (values from ai-ark.com/static/industries.csv), `account.domain` for own list | Dates every position to the month. Size band leaks (11-50 came through): `_size_ok` re-checks. The company search endpoint returns one row with no paging (play 8 spec check). Only page 0 is read. | 2026-12-23 |
| arrivals | `apollo.people.enrich` | `watch.arrival_detail` | $0.026 | $0.026 | needs two snapshots | start month from `employment_history`; takes the first current job, which may not be at that company (reviewers 2026-12-27) | 2026-12-23 |
| dropped | contactout.people.recently_changed_jobs | — | — | $0.10 for 2 usable in 5 | — | year-level dates, side roles | 2026-12-23 |

## Play 3: quiet hiring (`p3_quiet_hiring.py`)

| step | tool | code | reserve | measured | limits | quirks | verified |
|---|---|---|---|---|---|---|---|
| growth list | `icypeas.companies.search` | `companies.growth_list` | $0.038 for 100 rows | $0.038 | one page of 100, no paging in this path; pitched domains and rows without a growth figure are dropped before the caller's slice (2026-12-27) | pool at the current ICP: 182 companies (335 at growth 10% and up to 1,000 people). The yaml's `Technology, Information and Internet` is unquoted in a flow list, so icypeas receives two labels: proposal to Uday 2026-12-27. | 2026-12-27 |
| cheap jobs gate | `treg.companies.jobs` | `p3._no_jobs_cheap`, `CHEAP_JOBS` | $0.005 a company | hirebase $0.00175 a row | `limit 1`; `X-Treg-Route-Exclude: predictleads` | At limit 3 the reserve ($0.00525) did not fit the cap and treg refused every call with 402 `route_max_cost`: the run returned zero rows with no error. | 2026-12-27 |
| confirm | `predictleads.companies.job_openings` | `p3._no_jobs_confirmed`, `CONFIRM` | $0.04 a company | $0.04, misses and 400s included | `active_only=true`, limit 1; `meta.no_active_openings_confirmed` | A 400 on an odd domain still bills. 3 of 6 probed companies were untracked by PredictLeads (an untracked company also comes back empty). 14% of screened companies pass both gates, $0.018 a screened company. | 2026-12-27 |
| own list | `companyenrich.companies.workforce` | `companies.workforce` | $0.0098 | $0.0098 | `history[]` of `observedEmployeeCount` by date | None on a miss; fewer than 6 months of history still reads as "6 months" (reviewers) | 2026-12-23 |

## Play 4: stale opening (`p4_stale_opening.py`; play 6 reuses it)

| step | tool | code | reserve | measured | limits | quirks | verified |
|---|---|---|---|---|---|---|---|
| search | `hirebase.jobs.search` | `p4.TOOL`, `ROW_USD`, `PAGE`, `PAGES` | $0.00175 a row, 50 a page, 2 pages | 1 credit a row = $0.00175 (was $0.00396 on 2026-12-23) | `job_titles`, `geo_locations [{country}]`, `exclude_job_board`, `days_ago`, `sort_by date_posted`, `sort_order`, `limit`, `page`; own list `company_domain` | No server-side company filter: `size_range`, `industries`, `subindustries`, `is_recruiting_agency`, `is_3rd_party_agency` come back in `company_data` and are applied after the call. No minimum age filter, so oldest-first always pitches the window edge. Rows carry the full description at no extra cost (play 6). `company_link` is sometimes the ATS domain. Whether `date_posted` resets on a repost is unknown. 50 rows gave 8 in-band companies. | 2026-12-27 |
| liveness | plain GET on the post URL | `companies.post_gone` | $0 | $0 | 10 s timeout | gone on 404 or 410 (Lever, Ashby, jobs.workable.com), and on a 200 whose final URL carries `error=true` or ends in `/oops` (Greenhouse, apply.workable.com; fixed 2026-12-27). Blocks and timeouts count as live. | 2026-12-27 |

## Play 5: missing recruiter (`p5_missing_recruiter.py`)

| step | tool | code | reserve | measured | limits | quirks | verified |
|---|---|---|---|---|---|---|---|
| companies by jobs | `blitzapi.companies.tam-by-jobs` | `p5.TOOL`, `ROW_USD`, `PAGE` | $0.001 a company, 50 a page | $0.001 | `job {title.include, date_posted.last_days, min_per_company}`, `company {employee_count, hq.country_code, industry.include/exclude, size.include, is_agency}`, `max_results` | `industry` takes exact LinkedIn labels, 422 otherwise. `employees_on_linkedin` is wrong for large chains (Marriott read 26), hence the `size.include` buckets. One fixed page, no cursor or sort. | 2026-12-27 |
| recruiter check | `treg.people.search:flash` | `p5.has_recruiter` via `spine.person(exclude_titles=False)` | $0.02 a title | about $0.002 | `recruiter_titles` (Recruiter, Talent Acquisition) | a miss reads as "no recruiter"; an assistant, interim or fractional recruiter counts as a recruiter (2026-12-27) | 2026-12-27 |
| matched jobs | `blitzapi.jobs.company` | `p5.JOBS`, `LIVE_ROWS` | $0.001 a row, 20 rows | $0.001 | `company_linkedin_url`, same `job` filter | one title posted in several countries counts once | 2026-12-27 |
| liveness | `harvestapi.linkedin.job.get` (free tier first, 200 a day) | `p5.JOB`, `JOB_USD` | $0.001 a job | $0 on the free tier; paid $0.001; 404 free | `jobId` from the LinkedIn URL (query string stripped) | `element.jobState` LISTED or CLOSED. Only a 404 counts as gone; any other error skips the company (2026-12-27). Thunderbird 0 of 16 live, Cerbo 0 of 4. HarvestAPI job search by `companyId` returns 0 for every company (reported to treg). A free GET on LinkedIn job URLs answers 429 after a few requests. | 2026-12-27 |
| own list | `treg.companies.jobs` | `companies.jobs`, `JOBS_CAP`, `p5.OWN_JOBS` | $0.045 | — | `limit 25` (50 × $0.00175 did not fit the cap: treg would have refused with 402, fixed 2026-12-27) | rows filtered to the function's titles and counted as distinct titles, like discovery; liveness is play 4's free GET; never run live | 2026-12-27 |

## Play 6: real requirement (`p6_real_requirement.py`)

Play 4's tools with `sort_order desc`, `require_description`, `max_stale_days 45`, plus:

| step | tool | code | reserve | measured | limits | quirks | verified |
|---|---|---|---|---|---|---|---|
| skill | `claude -p --model sonnet --tools ""` | `llm.skills`, `prompts/skill.md` | not in the budget | Claude Code subscription | batches of 5, 4 workers, 180 s timeout, 6,000 chars of description plus the posted title | a failure drops the target (`no_skill` in the log) instead of letting the title stand in for the skill (2026-12-27) | 2026-12-27 |

## Play 7: talent map (`p7_talent_map.py`)

| step | tool | code | reserve | measured | limits | quirks | verified |
|---|---|---|---|---|---|---|---|
| profiles | `treg.people.search:flash` (exa answers a free-text `q`) | `p7.run`, `ROW_CAP`, `PAGE` | $0.002 a row, 100 rows | $0.007 a call plus $0.001 a row past 10: $0.097 for 100 | 100 rows a call, no paging (`next_cursor` never returned) | `X-Treg-Route-Strict-Filters` is a 422 here: with a free-text `q` no provider can apply location and keywords as filters. exa reads location from `q` and returns each row's location (86 to 90 of 100 in the metro); the same `q` returns mostly the same 100 each run. `title_since` present on 99 of 100. | 2026-12-27 |
| score | `claude -p --model sonnet --tools ""` | `llm.score`, `prompts/score.md` | not in the budget | Claude Code subscription | batches of 5; 600 chars of summary a profile; caches keyed by date and a hash of query, location, keywords and limit | 0 failures live; a failed batch is left out of the bench and scored again on a rerun (2026-12-27) | 2026-12-27 |

## Play 8: unposted role (`p8_unposted_role.py`)

| step | tool | code | reserve | measured | limits | quirks | verified |
|---|---|---|---|---|---|---|---|
| growth list | `icypeas.companies.search` | `companies.growth_list` | $0.038 for 100 rows | $0.038 | as play 3; `plays.8` headcount 50-500 | same first 100 rows each run; 297 eligible companies in the 23 Dec watchlist, 115 of them IT Services (reviewers) | 2026-12-27 |
| posting check | `treg.companies.jobs.search` | `companies.has_posting_for`, `POSTING_CAP` | $0.025 a company | hirebase $0.00175 a row, then TheirStack $0.02 a row; a miss is free on both | `domain`, `title`, `limit 1` | At limit 5 under $0.045 only hirebase was ever asked: TheirStack's reserve (limit × $0.02) never fit. How either index matches "backend engineer" against "Software Engineer, Backend" is not established. | 2026-12-27 |
| own list | `companyenrich.companies.workforce` | `companies.workforce` | $0.0098 | $0.0098 | as play 3 | | 2026-12-23 |
| confirm | `predictleads.companies.job_openings` | `p8._no_role_opening`, `CONFIRM` | $0.04 a company the title search cleared | $0.04, a miss included | `active_only=true`, limit 50; titles matched against `talent_role` + `talent_role_synonyms` (campaign.json) with `title_matches` | the spec's careers-page truth, approved 2026-12-27: "Software Engineer, Backend" counts as a backend post; an error skips the company | 2026-12-27 |

## Setup and reporting, free

| tool | code | notes |
|---|---|---|
| `treg --version`, `treg --json whoami`, `treg --json balance` | `check.py` | CLI 1.3+ for `--json call`; balance warns under $5 |
| `treg audit --calls` | by hand | treg's own ledger: who called what, when, result; the source of truth when `runs/log.jsonl` and `treg balance` disagree |
| `treg catalog get <id>` | by hand | verify a provider's filter vocabulary before writing it into `config/icp.yaml`; date the comment |

## Not on treg, fallbacks (2026-12-23)

Signalbase is on none of treg, Monid or Deepline. Deepline has Crunchbase / Intellizence executive-change search
(own key only) and FullEnrich (0.35 to 4.9 credits a result); treg people.phone.find does the same waterfall for
about $0.02. treg stays primary; Deepline is the fallback when a provider is missing on treg.
