---
name: play4
description: Play 4, the stale opening. A career-page post still live after 60 days is a search taking longer than planned; pitch the department head. Wednesday, the cheapest play.
argument-hint: "[count] [country] [function] [FILE.csv]"
---

# Play 4: the stale opening

A career-page post still live after `{stale_days}` days is a search taking longer than planned. Reach the
department head with profiles ready.

The play, in the words you would give Claude Code:

```
Find companies with a {function} job post that has been live for more than {stale_days} days.
Leave out recruiting agencies and job boards.
For each one, find the head of the department that owns the role and get their verified work email.
```

**Source.** hirebase career-page index through treg ($0.00175 a row, 50 rows a page, oldest first inside
`{max_stale_days}`), the ICP's size and industry applied to each row, agencies and job-system domains dropped,
and a free GET on the post's own URL that drops posts answering 404 or 410. Own list: hirebase scoped to the
domain, oldest posting.

**CLI.** `uv run hiring-signals play4 campaign.json --budget 1 --max 5`

**Read in the CSV.** `signal` says how many days the post has been live; `evidence_url` is the post itself:
open it before sending. `role` is the posted title as hirebase has it.
**Read in the run's output.** A `page shows` line means the reader sees a newer date than the opener's day count.
Say how many days they see, and call it a likely repost, not a fact. When that count is under `{stale_days}`, the row
is on hold until the owner checks the opening is old. Otherwise suggest a reworded opener for that row; the CSV stays
as it is. The run read the page already: don't look the dates up again.

**Cadence.** Wednesday (`/week wed`), before plays 5 and 6.

Run procedure: follow `.claude/skills/_run/RUN.md`.
