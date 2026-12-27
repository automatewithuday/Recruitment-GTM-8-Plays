---
description: Alias of play7: the talent map, the bench plays 1 to 6 send from.
---

# Play 7: the talent map

The bench plays 1 to 6 send from. Pull people for one role in one place, score them, shortlist, then the agency contacts the shortlist and marks who agreed.

The play, in the words you would give Claude Code (values in braces come from campaign.json):

```
Find up to {limit} {talent role} in {talent location} matching the talent query and keywords.
Show the cost estimate before running.
Score each one 1 to 10 on time in role and the listed skills.
Append the top {shortlist} to candidates.csv with an empty `agreed` column for the agency to fill after speaking to each person.
```

## How to run it

First run of the day: `uv run hiring-signals check` (free) confirms the treg CLI, sign-in, balance and campaign.json.

1. Parse `$ARGUMENTS`: a number is the profile count to pull (`--max`, default `plays.7.limit`),
   a function name (engineering, sales, ...) must exist under `functions` in campaign.json and
   picks that function's talent role, query, location and keywords. Empty arguments mean the
   defaults in campaign.json. No country or company list: this play has no ICP.
2. Dry run first and show the line it prints (the search body and the worst-case cost):
   `uv run hiring-signals talent-map campaign.json --budget 0 [--max N]`
3. If the worst case is over $1, ask before spending. Then run with `--budget <cap> --yes`.
   A free-text query goes to exa through Flash: one call, at most 100 profiles, about $0.10;
   Sonnet then scores them through `claude -p`.
4. Read `runs/<slug>-p7/candidates.csv` and show this run's rows as a table: name, title,
   company, location, years_in_role, score, reason. Rows already in the file are kept as they
   were, `agreed` included; a person already listed is never pulled or scored again. Say how
   many rows the file holds and how many are agreed.
5. Never send anything. Never mark `agreed`: the agency does, after speaking to each person.
   Never claim candidates that are not agreed rows in candidates.csv.
