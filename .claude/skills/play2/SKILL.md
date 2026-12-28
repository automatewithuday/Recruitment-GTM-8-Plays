---
name: play2
description: Play 2, the new boss, new team. A VP or head of your function who started in the last few months; they are the contact. Monday.
argument-hint: "[count] [country] [function] [FILE.csv]"
---

# Play 2: the new boss, new team

A new VP or head of your function started in the last `{started_within_months}` months. They have seats to
fill and may not have picked a recruiter yet. They are the contact.

The play, in the words you would give Claude Code:

```
Find {leader titles} who started their current role in the last {started_within_months} months at companies in the size band.
Get their LinkedIn URL and verified work email.
Draft a short note that congratulates them and offers profiles for their team, only from agreed rows in candidates.csv.
```

**Sources.** AI Ark people search filtered on months in the current job (dates to the month, carries the size
band), plus, once two weekly leader snapshots exist under `runs/watch/`, every leader id new to a watched
company, confirmed through Apollo for $0.026. The article's sequence: follow them on LinkedIn and engage in
week 1, send profiles in their first month; the CSV's `linkedin_url` column is for that first step.

**CLI.** `uv run hiring-signals play2 campaign.json --budget 1 --max 5`

**Read in the CSV.** The contact is the signal person, so there is no people-search step. `signal_date` is the
start month. The email step retries by name and domain when the first lookup lands on the previous employer's
domain; an `off_domain` flag means that retry also failed. `candidates_ready` counts agreed rows for
`{talent_role}`; the offer line names that role.

**Look outside.** One web search per row, contact name + company + title: is this person really new in the seat? A
leader who already held it earlier, with only a word added to the title, is on hold: "congrats on the new role" is false.

**Cadence.** Monday (`/week mon`).

Run procedure: follow `.claude/skills/_run/RUN.md`.
