---
name: play1
description: Play 1, the empty seat. A leader of your function just left a watched company; pitch the senior leader still there before the backfill search starts. Monday, after the weekly leader snapshot.
argument-hint: "[count] [country] [function] [FILE.csv]"
---

# Play 1: the empty seat

A leader of your function just left a company. Reach the most senior leader still there (or the CEO at a
small company) before the backfill search starts.

The play, in the words you would give Claude Code:

```
Find {leader titles} who left their company recently.
For each company they left, find the most senior leader still there (or the CEO under 50 employees).
Get their verified work email.
Save a table: company, role that opened, person to contact, email, date of the departure, opener.
```

**Source.** Our own detector (`watch.py`): a monthly icypeas watchlist of growing ICP companies
(`uv run hiring-signals watch build`), a weekly $0 Apollo snapshot of their leaders (`watch snapshot`, which
`week mon` takes first), the diff of the two newest snapshots under `runs/watch/leaders-*.csv`, and an Apollo
enrich ($0.026) that confirms each departure and gives the departed person's name. The play needs two
snapshots; with one it says so and returns nothing. Own list: PredictLeads `leaves` events ($0.04 a domain).

**CLI.** `uv run hiring-signals play1 campaign.json --budget 1 --max 5`

**Read in the CSV.** `signal` names who left, when (the old job's end date from Apollo when it has one, else
"between" the two snapshot dates) and where they went; `role` and `left_title` are the seat that opened, as
`leader_titles` spells it. Departures older than `max_departure_days` (60) are dropped. When a C-level left, or
the company is under `ceo_under_employees` (100), the executives come first on the ladder. The opener has no `{offer}`.

**Read in the run's output.** It names every leader it looked up who has not left, with what Apollo says today, and how many
it did not look up. That is the whole story of an empty run: give each person a line with the result and the action,
then offer to check more, first as many as fit in what is left of the cap. Don't open the code or repeat the lookups.

**Cadence.** Monday (`/week mon`). Watchlist monthly.

Run procedure: follow `.claude/skills/_run/RUN.md`.
