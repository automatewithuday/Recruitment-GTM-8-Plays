---
name: play6
description: Play 6, the real requirement. A live post with its full description; Sonnet names the one skill the hire depends on and the opener names it. Wednesday.
argument-hint: "[count] [country] [function] [FILE.csv]"
---

# Play 6: the real requirement

A live post with its full description. Sonnet names the one skill the hire depends on; the opener names it,
which shows the manager you read the post.

The play, in the words you would give Claude Code:

```
Find live {function} posts that include the full description.
For each, name the single skill that decides whether the hire succeeds.
Find the hiring manager and get their verified work email.
Pick candidates only from candidates.csv rows marked agreed that match that skill.
```

**Source.** Play 4's hirebase finder, newest first inside `{max_stale_days}`, description required (hirebase
rows carry it at no extra cost), then Sonnet through `claude -p` in batches of 5 (`prompts/skill.md`).

**CLI.** `uv run hiring-signals play6 campaign.json --budget 1 --max 5`

**Read in the CSV.** `signal` names the skill Sonnet picked: if it restates the job title, Sonnet failed or
the post was thin; do not send that row as is (`tools --errors` shows a `claude -p` failure).
`candidates_ready` counts agreed bench rows whose title or reason shares words with the skill;
`candidates` shows the top 3 anonymised (years · title · why). Read those three before trusting the number.

**Cadence.** Wednesday (`/week wed`), after play 4.

Run procedure: follow `.claude/skills/_run/RUN.md`.
