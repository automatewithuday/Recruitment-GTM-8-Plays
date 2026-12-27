---
name: play8
description: Play 8, the unposted role. A growing company with no post yet for the role your best agreed candidate fits; pitch the leader that role would report to. Friday. Refuses to run without an agreed candidate.
argument-hint: "[count] [country] [function] [FILE.csv]"
---

# Play 8: the unposted role

A growing company with no post yet for the role your best agreed candidate fits. Reach the leader that role
would report to before anyone else applies.

The play, in the words you would give Claude Code:

```
Find companies in the niche and size band that grew headcount in the last {growth_months} months.
Keep only the ones with no active opening for {talent_role}.
Find the leader of the team that role would join and get their verified work email.
Send one strong, anonymized candidate who has agreed to be put forward.
```

**Source.** icypeas growth list ($0.00038 a row), then one jobs search for `{talent_role}` at each company
(hirebase, then TheirStack on a miss; a miss is free, $0.025 cap). Own list: CompanyEnrich workforce history
for growth.

**CLI.** `uv run hiring-signals play8 campaign.json --budget 1 --max 5`

**Gate.** The dry-run line ends with the agreed count for `{talent_role}`. At 0 the play refuses to run
(`SystemExit`): its opener says "I'm working with a {role}". The agency marks `agreed` in candidates.csv or
runs `import-shortlist` first.

**Read in the CSV.** `signal` carries the growth percentage and the role no post was found for; `candidates`
shows the top 3 agreed rows anonymised, the people the opener refers to. Contacts come from `leader_titles`
first, then the executives.

**Cadence.** Friday (`/week fri`). Run play 3 earlier in the month: both draw on the same growth list.

Run procedure: follow `.claude/skills/_run/RUN.md`.
