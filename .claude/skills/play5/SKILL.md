---
name: play5
description: Play 5, the missing recruiter. Several open roles and nobody on staff whose job is to fill them; the founder is screening candidates personally. Wednesday.
argument-hint: "[count] [country] [function] [FILE.csv]"
---

# Play 5: the missing recruiter

Several open roles and nobody on staff whose job is to fill them: the founder is screening candidates
personally.

The play, in the words you would give Claude Code:

```
Find companies of 10 to 100 people with {min_open_roles} or more active {function} openings.
Check each one for anyone with recruiter or talent acquisition in their title.
Keep only the companies with nobody in that role.
Confirm each opening is still listed on LinkedIn; count only those.
Find the founder and get their verified work email.
```

**Source.** BlitzAPI companies-by-jobs ($0.001 a company, the whole blitzapi ICP block server-side), a
people search for `recruiter_titles` at each, then BlitzAPI's matched jobs ($0.001 a row) checked one by one
with HarvestAPI's job detail ($0.001 a job, LISTED or CLOSED). Own list: the routed jobs endpoint plus a free
GET on each post.

**CLI.** `uv run hiring-signals play5 campaign.json --budget 1 --max 5`

**Read in the CSV.** `open_roles` in the signal is the count of distinct titles LinkedIn still lists; `role` is the
first live one and the opener names it. Contacts are `executive_titles` only (founder, CEO, COO): no fallback down
the general ladder, so `no_contact` rows are expected. The opener has no `{offer}`. Rejected companies land in
`runs/rejects.csv` and are skipped for `reject_days`.

**Look outside.** Per row, one web search for the pitched role at the company: does the post pay a salary (equity-only
roles carry no fee), and does anyone recruit there? LinkedIn blocks a direct read, so use a public copy of the post.
Read the opener aloud: a pasted-in long job title gets a shorter one in your suggested wording.

**Cadence.** Wednesday (`/week wed`).

Run procedure: follow `.claude/skills/_run/RUN.md`.
