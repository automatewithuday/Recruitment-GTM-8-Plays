---
name: play3
description: Play 3, the quiet hiring. Headcount up, zero job posts; the company hires through referrals and that pool runs out. Monthly sweep, pitch the CEO or COO.
argument-hint: "[count] [country] [function] [FILE.csv]"
---

# Play 3: the quiet hiring

Headcount is up, but the company posts no roles: they hire through referrals, and that pool runs out. Reach
the CEO or COO.

The play, in the words you would give Claude Code:

```
Find companies in the size band that grew headcount by {growth_pct}% in the last {growth_months} months.
Check each one's active job openings; keep only the companies with zero confirmed openings.
Find the CEO or COO and get their verified work email.
```

**Source.** icypeas growth list ($0.00038 a row), a cheap hirebase jobs gate per company ($0.005 cap), then a
PredictLeads active-openings confirm ($0.04) for the companies hirebase shows nothing for. About 1 in 7
screened companies qualifies, $0.02 a screened company. Own list: CompanyEnrich workforce history for growth.

**CLI.** `uv run hiring-signals play3 campaign.json --budget 2 --max 10`

**Read in the CSV.** `signal` carries the growth percentage from icypeas (rows above `growth_max_pct` are skipped);
`evidence_url` is the company's LinkedIn page. Contacts are `executive_titles` or nobody. The opener says "I can't
find a single open role": what the two checks prove. The opener has no `{offer}`. Rejected companies sit in
`runs/rejects.csv` and are skipped for `reject_days`, so a monthly run screens 7 new companies per target.

**Look outside.** Per row, one web search for the company's current CEO (a new CEO in the last months beats the CSV's
contact, and a `no_contact` row gets its name this way) and one GET of its careers page: the opener says there is no open role.

**Cadence.** Monthly, by hand: about 180 companies match the ICP in total, so a weekly run re-screens the same
rejects. Run it before play 8 in the month: both draw on the same growth list.

Run procedure: follow `.claude/skills/_run/RUN.md`.
