# Recruitment GTM: 8 Plays (`hiring-signals`)

Outbound for recruiting and staffing agencies: eight hiring-signal plays that find companies
at the moment they need help filling a seat, the person who owns the hire, a verified email,
and an opener that names the signal. Data comes through the agency's own treg account; nothing
is sent. Output is a reviewed CSV.

## Commands

```
uv run hiring-signals play1 campaign.json --budget 1 --max 5            # empty seat
uv run hiring-signals play2 campaign.json --budget 1 --max 5            # new boss, new team
uv run hiring-signals play3 campaign.json --budget 2 --max 5            # quiet hiring
uv run hiring-signals play4 campaign.json --budget 1 --max 5            # stale opening
uv run hiring-signals play5 campaign.json --budget 1 --max 5            # missing recruiter
uv run hiring-signals play6 campaign.json --budget 1 --max 5            # real requirement
uv run hiring-signals play7 campaign.json --budget 2                    # talent map (candidates.csv)
uv run hiring-signals play8 campaign.json --budget 1 --max 5            # unposted role
uv run hiring-signals week mon|wed|fri campaign.json --budget 3         # 1-3 · 4-6 · 7-8
uv run hiring-signals import-shortlist shortlist.csv --role "..." --into runs/<slug>/candidates.csv  # recruiter-pipeline shortlist in
uv run hiring-signals check [campaign.json]                             # treg CLI, sign-in, balance, claude, config; free
```

Flags on every play: `--budget USD` (0 = dry run, prints the search and the worst-case cost,
spends nothing), `--yes` (skip the confirmation), `--max N` (companies to pitch),
`--companies FILE` (your own list: one domain per line or a CSV with a `domain` column; the
play checks its signal on each instead of discovering companies).

Results: `runs/<slug>-p<N>/plays.csv` (play 7: `candidates.csv`). Reruns are free: every
stage is cached in that folder. Domains already in any `runs/*/plays.csv` or in
`runs/suppression.csv` are never pitched twice.

## Rules for Claude Code in this repo

- Always dry-run first (`--budget 0`), then ask before any run whose worst case is over $1.
- Never claim candidates. `candidates_ready` is the count of rows in candidates.csv with
  `agreed` set to yes for that role. Zero changes the offer line to "a shortlist within a week".
- Never send. Hand the CSV to the agency to load into their sending tool after reading it.
- Thresholds, ICP bands, titles and openers live in campaign.json. Propose a change there;
  do not hard-code one.
- Flags in the CSV mean read before use: `off_domain` (email on another company's domain),
  `invalid`, `no_contact`, `no_email`, `error` (a treg call failed for that row), `budget` (run stopped at the cap).
- Python only through `uv run`. Secrets never printed. Tests: `uv run pytest -q`.
- treg routes: bare `treg.<capability>` ids run Pro and stay that way wherever the person found gets
  emailed. Play 7 (`treg.people.search:flash`) is the only Flash route. `treg.py` sends an
  Idempotency-Key on every call; never add a retry that bypasses it.

## Layout

```
src/hiring_signals/
  cli.py        subcommands built from plays.MODULES, plus check and import-shortlist
  check.py      setup check: treg CLI version, sign-in, balance, claude on PATH, campaign.json
  treg.py       `treg --json call` wrapper: exact charge, call id, idempotency key, route notes
  runner.py     targets -> person -> email -> opener -> csv, cache, dedup, suppression
  spine.py      person(), email(), opener(), write_csv()  (steps 2 to 4 of every play)
  companies.py  domain hygiene, title matching, jobs per domain, growth list, workforce
  contactout.py ContactOut rows (plays 1 and 2)
  llm.py        Sonnet through `claude -p`, batches of 5 (plays 6 and 7)
  config.py     campaign.json loader; for_play() flattens it for one play
  plays/        p1_empty_seat ... p8_unposted_role: NAME, HELP, estimate, describe, find, check
.claude/commands/ play1 ... play8, week, talent-map: the prompts that drive the commands
```
