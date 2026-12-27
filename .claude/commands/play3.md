---
description: Play 3, the quiet hiring. Headcount is up, but the company posts no roles: they hire through referrals, and that pool runs out.
---

# Play 3: the quiet hiring

Headcount is up, but the company posts no roles: they hire through referrals, and that pool runs out. Reach the CEO or COO. Run it monthly, not weekly: about 180 companies match the ICP in total and about 1 in 7 screened qualifies, so a weekly run re-screens the same rejects. A screened company costs about $0.02 (the $0.04 PredictLeads confirm only for companies hirebase shows no post for).

The play, in the words you would give Claude Code (values in braces come from campaign.json):

```
Find companies in the size band that grew headcount by the configured percent in the last 6 months.
Check each one's active job openings; keep only the companies with zero confirmed openings.
Find the CEO or COO and get their verified work email.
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
   `uv run hiring-signals play3 campaign.json --budget 0 [--max N] [--companies FILE]`
3. If the worst case is over $1, ask before spending. Then run with `--budget <cap> --yes`.
4. Read `runs/<slug>-p3-<date>/plays.csv` and show the rows as a table: company, signal, contact,
   title, email, verdict, flags, opener. Call out every row with a flag (`off_domain`,
   `invalid`, `no_contact`, `no_email`, `budget`): those are read-before-use.
5. Never send anything. Never claim candidates that are not agreed rows in candidates.csv.
