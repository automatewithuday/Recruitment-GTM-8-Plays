---
description: Play 7, the talent map. The bench plays 1 to 6 send from.
---

# Play 7: the talent map

The bench plays 1 to 6 send from. Pull people for one role in one place, score them, shortlist, then the agency contacts the shortlist and marks who agreed.

The play, in the words you would give Claude Code (values in braces come from campaign.json):

```
Find up to {limit} {talent role} in {talent location} matching the talent query and keywords.
Show the cost estimate before running.
Score each one 1 to 10 on time in role and the listed skills.
Write the top {shortlist} to candidates.csv with an empty `agreed` column for the agency to fill after speaking to each person.
```

## How to run it

First run of the day: `uv run hiring-signals check` (free) confirms the treg CLI, sign-in, balance and campaign.json.

1. Parse `$ARGUMENTS`: a number is the company count (`--max`), a two-letter or full country
   name is a proposed change to `filters.country` in `config/icp.yaml` (every provider block;
   campaign.json has no country): show the diff, apply it only if the user asks,
   a function name (engineering, sales, ...) must exist under `functions` in campaign.json, and a
   path ending in .txt or .csv is the agency's own list (`--companies FILE`). Empty arguments
   mean the defaults in campaign.json.
2. Dry run first and show the line it prints (the search body and the worst-case cost):
   `uv run hiring-signals talent-map campaign.json --budget 0 [--max N] [--companies FILE]`
3. If the worst case is over $1, ask before spending. Then run with `--budget <cap> --yes`.
4. Read `runs/<slug>-p7/candidates.csv` and show the rows as a table: company, signal, contact,
   title, email, verdict, flags, opener. Call out every row with a flag (`off_domain`,
   `invalid`, `no_contact`, `no_email`, `budget`): those are read-before-use.
5. Never send anything. Never claim candidates that are not agreed rows in candidates.csv.
