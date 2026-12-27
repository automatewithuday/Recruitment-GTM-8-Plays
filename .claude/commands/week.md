---
description: Run the week's plays. mon = plays 1 and 2 (before the post exists; play 3 runs monthly on its own), wed = 4 to 6 (the post is live), fri = 8 (the bench goes out; play 7 refreshes it monthly).
---

# The weekly routine

Spread the plays across the week so each signal gets fresh attention.

- Monday: plays 1 and 2, the signals that fire before a job post exists. Play 3 is a monthly sweep (`/play3 10`): about 180 companies match it in total.
- Wednesday: plays 4 to 6, live and stale posts.
- Friday: play 8 for the strongest agreed candidates. Play 7 refreshes the bench monthly by hand (`/play7`).

`$ARGUMENTS` is the day: mon, wed or fri. Optional: a company count.

## How to run it

First run of the day: `uv run hiring-signals check` (free) confirms the treg CLI, sign-in, balance and campaign.json.

1. Parse `$ARGUMENTS`: a number is the company count (`--max`), a two-letter or full country
   name is a proposed change to `filters.country` in `config/icp.yaml` (every provider block;
   campaign.json has no country): show the diff, apply it only if the user asks,
   a function name (engineering, sales, ...) must exist under `functions` in campaign.json, and a
   path ending in .txt or .csv is the agency's own list (`--companies FILE`). Empty arguments
   mean the defaults in campaign.json.
2. Dry run first and show the line it prints (the search body and the worst-case cost):
   `uv run hiring-signals week <day> campaign.json --budget 0 [--max N] [--companies FILE]`
3. If the worst case is over $1, ask before spending. Then run with `--budget <cap> --yes`.
4. Read `runs/<slug>-pN-<date>/plays.csv` and show the rows as a table: company, signal, contact,
   title, email, verdict, flags, opener. Call out every row with a flag (`off_domain`,
   `invalid`, `no_contact`, `no_email`, `budget`): those are read-before-use.
5. Never send anything. Never claim candidates that are not agreed rows in candidates.csv.

After the run, show one table per play and the total spent.
