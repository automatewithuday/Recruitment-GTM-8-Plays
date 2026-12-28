# Recruitment GTM: 8 Plays (`hiring-signals`)

Outbound for recruiting and staffing agencies: eight hiring-signal plays that find companies
at the moment they need help filling a seat, the person who owns the hire, a verified email,
and an opener that names the signal. Data comes through the agency's own treg account; nothing
is sent. Output is a reviewed CSV. This repo is a template: every agency runs its own copy on
its own treg account and its own campaign.json.

Dated decisions and live-run numbers: `DECISIONS.md`, one line each.

## Before the first run

`/setup` interviews the agency (who they place, for whom, sizes, geos, exclusions, titles,
proof points, offer lines) and writes two files. `config/icp.yaml`: who to target, every filter
in the vocabulary of the provider that applies it (hirebase `size_range` strings, icypeas
`headcount {">", "<"}`, BlitzAPI `employee_count`, AI Ark `employeeSize` ranges), plus per-play
overrides and open decisions. `campaign.json`: the copy and thresholds
(title sets, openers, offer lines, stale days, growth). `check` fails without the yaml; no play
runs on an empty ICP. When the owner sets `status: approved` in the yaml, a hook
(`.claude/hooks/config-lock.sh`) refuses every edit under `config/`: propose, with the rows a
change would move, and the owner edits. Then run play 7 for the first talent map, speak to the
shortlist, mark `agreed`.

## Commands

```
uv run hiring-signals check [campaign.json]                             # treg CLI, sign-in, balance, claude, config, icp, logged errors; free
uv run hiring-signals tools [--since DATE] [--errors]                   # calls, spend, errors per treg tool from runs/log.jsonl, drift vs TOOLS.md; free
uv run hiring-signals watch build campaign.json --budget 1             # play 1 watchlist: 1,000 growing ICP companies, about $0.38, monthly
uv run hiring-signals watch snapshot campaign.json --budget 0          # this week's leaders at those companies, Apollo, $0 (week mon does it)
uv run hiring-signals play1 campaign.json --budget 1 --max 5            # empty seat: diff of the two newest snapshots
uv run hiring-signals play2 campaign.json --budget 1 --max 5            # new boss, new team
uv run hiring-signals play3 campaign.json --budget 2 --max 10           # quiet hiring, monthly: the pool is ~180 companies
uv run hiring-signals play4 campaign.json --budget 1 --max 5            # stale opening
uv run hiring-signals play5 campaign.json --budget 1 --max 5            # missing recruiter
uv run hiring-signals play6 campaign.json --budget 1 --max 5            # real requirement
uv run hiring-signals play7 campaign.json --budget 1                    # talent map, monthly: 100 profiles, about $0.10, appends to candidates.csv
uv run hiring-signals play8 campaign.json --budget 1 --max 5            # unposted role
uv run hiring-signals week mon|wed|fri campaign.json --budget 3         # 1-2 · 4-6 · 8 (plays 3 and 7 monthly)
uv run hiring-signals routes campaign.json --budget 3 --companies FILE  # Pro vs Flash+verify on the same domains
uv run hiring-signals import-shortlist shortlist.csv --role "..." --into runs/<slug>/candidates.csv
```

Flags on every play: `--budget USD` (0 = dry run, prints the search and the worst-case cost,
spends nothing), `--yes` (skip the confirmation), `--max N` (companies to pitch),
`--companies FILE` (your own list: one domain per line or a CSV with a `domain` column; the
play checks its signal on each instead of discovering companies).

Results: `runs/<slug>-p<N>-<date>/plays.csv` (play 7: `runs/<slug>-p7/candidates.csv`, the bench: a run
appends its shortlist and never rewrites a row already there, `agreed` included). A rerun
the same day is free: every stage is cached in that folder (unless discovery was incomplete: then a rerun discovers
again). A new day discovers again. Domains already in any `runs/*/plays.csv` or in `runs/suppression.csv` are never
pitched twice, except rows flagged `error` or `budget` (retried next run) and `no_contact`/`no_email` rows older than
campaign.json `retry_after_days` (30). Companies a screen rejected (plays 3, 5, 8) sit in `runs/rejects.csv` and are
skipped for `reject_days` (60), so a run moves on to new companies.

## Rules for Claude Code in this repo

- Always dry-run first (`--budget 0`), then ask before any run whose worst case is over $1.
- Never run a play before `/setup` has written `config/icp.yaml` and campaign.json.
- A filter is written once, in the provider's own vocabulary, in `config/icp.yaml`. Code reads
  `config.provider(cfg, "<provider>")` and spreads it into the call; it never converts an
  abstract band into a provider's spelling. New provider: add its block to the yaml and the
  example, verify with `treg catalog get <id>`, date the comment.
- Never claim candidates. `candidates_ready` is the count of rows in candidates.csv with
  `agreed` set to yes that fit the pitch: by the named skill's words against title and reason when
  the play found one (play 6), else by role (`runner.candidates`). The `candidates` column shows the
  top 3 anonymised (years, title, why). Zero changes the offer line to "a shortlist within a week".
  Play 8 refuses to run with zero agreed rows for `talent_role` (`p8._needs_candidate`): its opener says
  "I'm working with a {role}".
- Never send. Hand the CSV to the agency to load into their sending tool after reading it.
- ICP filters live in `config/icp.yaml`; thresholds, titles and openers in campaign.json.
  Propose a change there; do not hard-code one. The yaml holds only what code reads: filters,
  plays, statement, open_decisions. Row drops that are not filters live in code: agencies
  (hirebase `is_recruiting_agency`/`is_3rd_party_agency`, BlitzAPI `is_agency: false`) and
  job-system domains (`companies.is_ats`), and in play 4 posts whose own URL answers 404 or 410
  (`companies.post_gone`, free), and in play 5 roles HarvestAPI's job detail no longer lists
  (`p5.live_roles`, $0.001 a job). Defense is the hirebase `subindustries.exclude` block.
- `.claude/hooks/config-lock.sh` refuses Edit/Write under `config/` and Bash commands that look
  like a write there (`>`, `sed -i`, `tee`, `cp`, `mv`, `rm`). A heredoc or a Python write slips
  past: never edit `config/` from the shell once the ICP is approved.
- Flags in the CSV mean read before use: `off_domain` (email on another company's domain),
  `invalid`, `no_contact`, `no_email`, `error` (a treg call failed for that row), `budget` (run stopped at the cap).
- Python only through `uv run`. Secrets never printed. Tests: `uv run pytest -q`.
- LLM steps (plays 6 and 7) run Sonnet through `claude -p`, `llm.MODEL`. No Haiku.
- treg routes: person and email steps run `:flash` (`spine.PEOPLE`, `spine.EMAIL`), decided 2026-12-23 from the
  routes benchmark; the email verify is its own call (`spine.verify`, `spine.VERIFY`) since 2026-12-28; play 7 runs
  `:flash` too. Only `valid` verdicts are sent to. `routes` is the one place Pro runs, to
  re-measure. `treg.py` sends an Idempotency-Key on every call; never add a retry that bypasses it.
  Free tier (2026-12-28): ids in `treg.FREE` (people search, email find, email verify, company enrich, 30 a day each;
  HarvestAPI job detail, 200 a day) run `:free` first ($0) and fall back to the paid route when the quota is out (`free_out` in the log).
  `tools` prints spend a day. Run it after every play.
- Price constants (`ROW_USD`, `*_CAP`) are reservations; every call settles to the charge treg
  reports. When a dry run and `treg balance` disagree, fix the constant from the ledger, and the row in `TOOLS.md`.
- `TOOLS.md` is the directory: one row per tool per play (reserve, measured price, limits, quirks, verified date).
  A new tool or a changed price gets its row the same commit. Every treg call, `claude -p` failure, row error, budget
  stop and run is one line in `runs/log.jsonl` (`log.py`); `tools` reads it and names any tool the log saw that
  `TOOLS.md` does not list. Run `tools --errors --since <today>` after every play.
- Independent review of all eight plays, 2026-12-27: `docs/reviews/2026-12-27-play-review.md`. Fix a finding only
  after Uday picks it; code defects get a test each; proposals (thresholds, titles, copy, ICP) he edits.

## Layout

```
src/hiring_signals/
  cli.py        subcommands built from plays.MODULES, plus check, routes and import-shortlist
  check.py      setup check: treg CLI version, sign-in, balance, claude on PATH, campaign.json, icp
  treg.py       `treg --json call` wrapper: exact charge, call id, idempotency key, route notes; logs every call
  log.py        runs/log.jsonl: context(play, slug), event(kind, ...), read(since, kinds)
  tools.py      the `tools` report: spend and errors per tool, drift check against TOOLS.md
  runner.py     targets -> person -> email -> opener -> csv, dated cache, dedup, suppression
  spine.py      person(), email(), opener(), write_csv()  (steps 2 to 4 of every play)
  routes.py     the Pro vs Flash benchmark on a list of domains
  watch.py      the leader watch: watchlist (icypeas), weekly snapshot (Apollo, $0), departures()+confirm() for play 1, arrivals()+arrival_detail() for play 2
  companies.py  domain hygiene, title matching, jobs per domain, growth list, workforce
  llm.py        Sonnet through `claude -p`, batches of 5 (plays 6 and 7)
  config.py     campaign.json + config/icp.yaml loader; for_play() flattens for one play; provider() one provider's filters
  plays/        p1_empty_seat ... p8_unposted_role: NAME, HELP, estimate, describe, find, check
config/         icp.example.yaml (tracked), icp.yaml (the agency's, ignored)
TOOLS.md        every treg tool each play calls: reserve, measured price, limits, quirks, verified date
docs/reviews/   dated review reports (2026-12-27: eight independent play reviews, one file per play under parts/)
.claude/skills/ play1 ... play8 (SKILL.md each: signal, CLI line, what to read in the CSV, cadence); _run/RUN.md is the shared run procedure
.claude/commands/ setup, week: the two prompts that are not a play
.claude/skills/skill-loop  /skill-loop <play>: benchmarks a play skill on a real job, fixes a copy, blind-judges it, installs the winner; runs through .claude/agents/skill-runner.md
.claude/hooks/  config-lock.sh: refuses edits under config/ once the ICP is approved
DECISIONS.md    dated decisions, one line each; CLAUDE.md keeps only what is still true
```
