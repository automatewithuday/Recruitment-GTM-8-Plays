---
description: Play 8, the unposted role. A growing company with no post yet for the role your best agreed candidate fits.
---

# Play 8: the unposted role

A growing company with no post yet for the role your best agreed candidate fits. Reach the leader that role would report to before anyone else applies.

The play, in the words you would give Claude Code (values in braces come from campaign.json):

```
Find companies in the niche and size band that grew headcount in the last 6 months.
Keep only the ones with no active opening for {talent role}.
Find the leader of the team that role would join and get their verified work email.
Send one strong, anonymized candidate who has agreed to be put forward.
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
   `uv run hiring-signals play8 campaign.json --budget 0 [--max N] [--companies FILE]`
3. The dry-run line ends with the agreed count for the role; at 0 the play refuses to run (`SystemExit`): the agency
   marks `agreed` in candidates.csv or runs `import-shortlist` first.
4. If the worst case is over $1, ask before spending. Then run with `--budget <cap> --yes`.
5. Read `runs/<slug>-p8-<date>/plays.csv` and show the rows as a table: company, signal, contact,
   title, email, verdict, flags, opener. Call out every row with a flag (`off_domain`,
   `invalid`, `no_contact`, `no_email`, `budget`): those are read-before-use.
6. Never send anything. Never claim candidates that are not agreed rows in candidates.csv.
