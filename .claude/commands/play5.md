---
description: Play 5, the missing recruiter. Several open roles and nobody on staff whose job is to fill them: the founder is screening candidates personally.
---

# Play 5: the missing recruiter

Several open roles and nobody on staff whose job is to fill them: the founder is screening candidates personally.

The play, in the words you would give Claude Code (values in braces come from campaign.json):

```
Find companies of 10 to 100 people with 4 or more active {function} openings.
Check each one for anyone with recruiter or talent acquisition in their title.
Keep only the companies with nobody in that role.
Confirm each opening is still listed on LinkedIn; count only those.
Find the founder and get their verified work email.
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
   `uv run hiring-signals play5 campaign.json --budget 0 [--max N] [--companies FILE]`
3. If the worst case is over $1, ask before spending. Then run with `--budget <cap> --yes`.
4. Read `runs/<slug>-p5-<date>/plays.csv` and show the rows as a table: company, signal, contact,
   title, email, verdict, flags, opener. Call out every row with a flag (`off_domain`,
   `invalid`, `no_contact`, `no_email`, `budget`): those are read-before-use.
5. Never send anything. Never claim candidates that are not agreed rows in candidates.csv.
