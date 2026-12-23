# Recruitment GTM: 8 Plays (`hiring-signals`)

Outbound for recruiting and staffing agencies: eight hiring-signal plays that find companies
at the moment they need help filling a seat, the person who owns the hire, a verified email,
and an opener that names the signal. Data comes through the agency's own treg account; nothing
is sent. Output is a reviewed CSV. This repo is a template: every agency runs its own copy on
its own treg account and its own campaign.json.

## Status (2026-12-23)

- All eight plays built, tested with fakes (`uv run pytest -q`), run live on 5 companies each.
  Play 3 (quiet hiring) is the thinnest: expect 1 hit per 20 to 40 screened.
- treg calls go through `treg --json call` with an Idempotency-Key per call (a timeout retry
  replays free). Person, email and play 7 run Flash; email finds carry verification.
- Route benchmark 2026-12-23 (`hiring-signals routes`, 10 US tech domains, engineering titles):
  both routes found the same 5 companies, 4 of 5 the same person, every email `valid`.
  Pro $0.0166 per valid email, Flash+verify $0.0114 (Pro's rerun partly hit treg's archive
  discount; on 5 never-seen domains the first pass was Pro $0.037 vs Flash $0.011). Plays moved
  to Flash+verify the same day.
- Play 4 live 2026-12-23: 5 companies, $0.351, 4 valid emails, 1 `off_domain`.
- Play 1 rebuilt 2026-12-23 as our own departure detector (`watch.py`): icypeas builds a
  watchlist of 1,000 growing ICP companies ($0.38), `apollo.people.search` snapshots their
  leaders weekly at $0, the diff of two snapshots names where a leader disappeared, and
  `apollo.people.enrich` ($0.026) confirms each one and gives the name. ContactOut and the
  PredictLeads feed were dropped from discovery after a live probe (year-level dates, 1 usable
  row in 5). Executives first under `ceo_under_employees`; phone on valid rows when `phones_on_best`.
- Play 2 moved to AI Ark 2026-12-23 (Uday's decision after two probes). ContactOut's `recently_changed_jobs`
  dated roles by year and fired on side roles (2 usable in 5, $0.10); `aiark.people.search` filters on months in
  the current job, dates every position to the month and carries the size band (2 clean CTOs, 1 Field CTO in 5,
  $0.009, 598 US leaders within 3 months). Window is `plays.2.started_within_months` (2, the article's 60 days).
  Second source: `watch.arrivals()`, a leader id new to a watched company between two snapshots, confirmed with
  `apollo.people.enrich` ($0.026, gives name, LinkedIn, start month); live from the second snapshot. The article's
  PredictLeads `hires` feed has the `leaves` feed's weakness (no title filter) and was not added. contactout.py deleted.
  Offer line now names the role: "I have {n} {talent_role} profiles who know your market." 
- Fallback catalogs checked 2026-12-23: Signalbase is on none of treg, Monid or Deepline.
  Deepline has Crunchbase / Intellizence executive-change search (own key only) and FullEnrich
  (0.35-4.9 credits a result); treg's `people.phone.find` does the same waterfall for ~$0.02.
  treg stays primary; Deepline is the fallback when a provider is missing on treg.

## Before the first run

`/setup` interviews the agency (who they place, for whom, sizes, geos, exclusions, titles,
proof points, offer lines) and writes two files. `config/icp.yaml`: who to target, every filter
in the vocabulary of the provider that applies it (hirebase `size_range` strings, icypeas
`headcount {">", "<"}`, BlitzAPI `employee_count`, AI Ark `employeeSize` ranges), plus per-play
overrides, checks, exclusions and open decisions. `campaign.json`: the copy and thresholds
(title sets, openers, offer lines, stale days, growth). `check` fails without the yaml; no play
runs on an empty ICP. When the owner sets `status: approved` in the yaml, a hook
(`.claude/hooks/config-lock.sh`) refuses every edit under `config/`: propose, with the rows a
change would move, and the owner edits. Then run play 7 for the first talent map, speak to the
shortlist, mark `agreed`.

## Commands

```
uv run hiring-signals check [campaign.json]                             # treg CLI, sign-in, balance, claude, config, icp; free
uv run hiring-signals watch build campaign.json --budget 1             # play 1 watchlist: 1,000 growing ICP companies, about $0.38, monthly
uv run hiring-signals watch snapshot campaign.json --budget 0          # this week's leaders at those companies, Apollo, $0 (week mon does it)
uv run hiring-signals play1 campaign.json --budget 1 --max 5            # empty seat: diff of the two newest snapshots
uv run hiring-signals play2 campaign.json --budget 1 --max 5            # new boss, new team
uv run hiring-signals play3 campaign.json --budget 2 --max 5            # quiet hiring
uv run hiring-signals play4 campaign.json --budget 1 --max 5            # stale opening
uv run hiring-signals play5 campaign.json --budget 1 --max 5            # missing recruiter
uv run hiring-signals play6 campaign.json --budget 1 --max 5            # real requirement
uv run hiring-signals play7 campaign.json --budget 2                    # talent map (candidates.csv)
uv run hiring-signals play8 campaign.json --budget 1 --max 5            # unposted role
uv run hiring-signals week mon|wed|fri campaign.json --budget 3         # 1-3 · 4-6 · 7-8
uv run hiring-signals routes campaign.json --budget 3 --companies FILE  # Pro vs Flash+verify on the same domains
uv run hiring-signals import-shortlist shortlist.csv --role "..." --into runs/<slug>/candidates.csv
```

Flags on every play: `--budget USD` (0 = dry run, prints the search and the worst-case cost,
spends nothing), `--yes` (skip the confirmation), `--max N` (companies to pitch),
`--companies FILE` (your own list: one domain per line or a CSV with a `domain` column; the
play checks its signal on each instead of discovering companies).

Results: `runs/<slug>-p<N>-<date>/plays.csv` (play 7: `runs/<slug>-p7/candidates.csv`). A rerun
the same day is free: every stage is cached in that folder. A new day discovers again. Domains
already in any `runs/*/plays.csv` or in `runs/suppression.csv` are never pitched twice.

## Rules for Claude Code in this repo

- Always dry-run first (`--budget 0`), then ask before any run whose worst case is over $1.
- Never run a play before `/setup` has written `config/icp.yaml` and campaign.json.
- A filter is written once, in the provider's own vocabulary, in `config/icp.yaml`. Code reads
  `config.provider(cfg, "<provider>")` and spreads it into the call; it never converts an
  abstract band into a provider's spelling. New provider: add its block to the yaml and the
  example, verify with `treg catalog get <id>`, date the comment.
- Never claim candidates. `candidates_ready` is the count of rows in candidates.csv with
  `agreed` set to yes for that role. Zero changes the offer line to "a shortlist within a week".
- Never send. Hand the CSV to the agency to load into their sending tool after reading it.
- ICP filters live in `config/icp.yaml`; thresholds, titles and openers in campaign.json.
  Propose a change there; do not hard-code one.
- Flags in the CSV mean read before use: `off_domain` (email on another company's domain),
  `invalid`, `no_contact`, `no_email`, `error` (a treg call failed for that row), `budget` (run stopped at the cap).
- Python only through `uv run`. Secrets never printed. Tests: `uv run pytest -q`.
- LLM steps (plays 6 and 7) run Sonnet through `claude -p`, `llm.MODEL`. No Haiku.
- treg routes: person and email steps run `:flash` with `X-Treg-Route-Verify: true`
  (`spine.PEOPLE`, `spine.EMAIL`), decided 2026-12-23 from the routes benchmark; play 7 runs
  `:flash` too. Only `valid` verdicts are sent to. `routes` is the one place Pro runs, to
  re-measure. `treg.py` sends an Idempotency-Key on every call; never add a retry that bypasses it.
- Price constants (`ROW_USD`, `*_CAP`) are reservations; every call settles to the charge treg
  reports. When a dry run and `treg balance` disagree, fix the constant from the ledger.

## Layout

```
src/hiring_signals/
  cli.py        subcommands built from plays.MODULES, plus check, routes and import-shortlist
  check.py      setup check: treg CLI version, sign-in, balance, claude on PATH, campaign.json, icp
  treg.py       `treg --json call` wrapper: exact charge, call id, idempotency key, route notes
  runner.py     targets -> person -> email -> opener -> csv, dated cache, dedup, suppression
  spine.py      person(), email(), opener(), write_csv()  (steps 2 to 4 of every play)
  routes.py     the Pro vs Flash benchmark on a list of domains
  watch.py      the leader watch: watchlist (icypeas), weekly snapshot (Apollo, $0), departures()+confirm() for play 1, arrivals()+arrival_detail() for play 2
  companies.py  domain hygiene, title matching, jobs per domain, growth list, workforce
  llm.py        Sonnet through `claude -p`, batches of 5 (plays 6 and 7)
  config.py     campaign.json + config/icp.yaml loader; for_play() flattens for one play; provider() one provider's filters
  plays/        p1_empty_seat ... p8_unposted_role: NAME, HELP, estimate, describe, find, check
config/         icp.example.yaml (tracked), icp.yaml (the agency's, ignored)
.claude/commands/ setup, play1 ... play8, week, talent-map: the prompts that drive the commands
.claude/hooks/  config-lock.sh: refuses edits under config/ once the ICP is approved
```
