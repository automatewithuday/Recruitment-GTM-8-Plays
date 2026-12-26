---
description: Play 2, the new boss, new team. A new VP or head of your function started in the last few months.
---

# Play 2: the new boss, new team

A new VP or head of your function started in the last few months. They have seats to fill and may not have picked a recruiter yet. They are the contact.

Sources: AI Ark people search filtered on months in the current job (dates to the month), and once two weekly leader snapshots exist under runs/watch/, every leader id new to a watched company, confirmed through Apollo for $0.026. The article's sequence: follow them on LinkedIn and engage in week 1, send profiles in their first month; the CSV's `linkedin_url` column is for that first step.

The play, in the words you would give Claude Code (values in braces come from campaign.json):

```
Find {leader titles} who started their current role in the last {started_within_months} months at companies in the size band.
Get their LinkedIn URL and verified work email.
Draft a short note that congratulates them and offers 3 profiles for their team, only if 3 agreed profiles exist.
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
   `uv run hiring-signals play2 campaign.json --budget 0 [--max N] [--companies FILE]`
3. If the worst case is over $1, ask before spending. Then run with `--budget <cap> --yes`.
4. Read `runs/<slug>-p2-<date>/plays.csv` and show the rows as a table: company, signal, contact,
   title, email, verdict, flags, opener. Call out every row with a flag (`off_domain`,
   `invalid`, `no_contact`, `no_email`, `budget`): those are read-before-use.
5. Never send anything. Never claim candidates that are not agreed rows in candidates.csv.
