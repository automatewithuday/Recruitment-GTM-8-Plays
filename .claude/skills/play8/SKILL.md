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

**Source.** icypeas growth list ($0.00038 a row, rows above `growth_max_pct` skipped), then one jobs search for
`{talent_role}` at each company (hirebase, then TheirStack on a miss; a miss is free, $0.025 cap), then PredictLeads
active openings ($0.04) matched against `talent_role` and `talent_role_synonyms`: "Software Engineer, Backend" is a
backend post. Own list: CompanyEnrich workforce history for growth. Rejected companies sit in `runs/rejects.csv`.

**CLI.** `uv run hiring-signals play8 campaign.json --budget 1 --max 5`

**Gate.** The dry-run line ends with the agreed count for `{talent_role}`. At 0 the play refuses to run
(`SystemExit`): its opener says "I'm working with a {role}". The agency marks `agreed` in candidates.csv or
runs `import-shortlist` first.

**Read in the CSV.** `signal` carries the growth percentage and the role no post was found for; `candidate` is
the top agreed row anonymised and the opener names it; `candidates` shows the top 3. Contacts come from
`leader_titles` first, then the executives only (never Head of Talent or IT Director).

**Look outside.** Per row, one web search for the company's current CEO with this year in it (an `off_domain` CEO is often an investor
or the last one; a dated company announcement beats a profile without a date) and one GET of its careers page: the opener
says the role is not posted. The run's `candidate` line names who the opener offers: say who it is, hold the row if they
don't look like a real person who agreed, and suggest wording when the bench note is pasted in whole.

**Cadence.** Friday (`/week fri`). Run play 3 earlier in the month: both draw on the same growth list.

Run procedure: follow `.claude/skills/_run/RUN.md`.
