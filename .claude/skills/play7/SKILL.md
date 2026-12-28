---
name: play7
description: Play 7, the talent map (also /talent-map). The bench plays 1 to 6 send from: pull and score candidates for the function's role and place, append the shortlist to candidates.csv. Monthly.
argument-hint: "[profile count] [function]"
---

# Play 7: the talent map

The bench plays 1 to 6 send from. Pull people for one role in one place, score them, shortlist, then the
agency contacts the shortlist and marks who agreed.

The play, in the words you would give Claude Code:

```
Find up to {limit} {talent_role} in {talent_location} matching the talent query and keywords.
Show the cost estimate before running.
Score each one 1 to 10 on time in role and the listed skills.
Append the top {shortlist} to candidates.csv with an empty `agreed` column for the agency to fill after speaking to each person.
```

**Source.** `treg.people.search:flash` with the free-text query (exa answers it: one call, at most 100
profiles, about $0.10), then Sonnet scores through `claude -p` (`prompts/score.md`).

**Two maps.** This play is the cheap map: 100 headlines, 20 names, about $0.10, no job description. The deep
map is recruiter-pipeline (github.com/automatewithuday/recruiter-pipeline): a job description in, every profile
read in full, dated years and stack gated, tiers and a screening question per person, about $5 a role. When a
play 4, 6 or 8 row carries a real post, point the user there; its shortlist.csv joins this bench through
`uv run hiring-signals import-shortlist shortlist.csv --role "..." --into runs/<slug>-p7/candidates.csv`,
`agreed` empty, deduped by LinkedIn URL.

**CLI.** `uv run hiring-signals play7 campaign.json --budget 1` (`--max N` is the profile count). No country
or company list: this play has no ICP. A function name in the arguments picks that function's talent role,
query, location and keywords in campaign.json; the CLI reads campaign.json's `function`, so a different
function means proposing that change first.

**Read in the CSV.** `runs/<slug>-p7/candidates.csv`: show this run's rows as a table (name, title, company,
location, years_in_role, score, reason). Rows already in the file are kept as they were, `agreed` included; a
person already listed is never pulled or scored again. Say how many rows the file holds and how many are
agreed. Never mark `agreed`: the agency does, after speaking to each person.

**Read in the run's output.** It prints the rows it added, the near misses under the cutoff, how the pull became the
shortlist, the bench count and the spend. Write the table from that; don't open the CSV, the JSON or the code. Say who to
call first and what to ask each person (a skill the extract doesn't show, a title only months old).

**Cadence.** Monthly, by hand: the same query returns mostly the same 100 people each week.

Run procedure: follow `.claude/skills/_run/RUN.md` (steps 2, 3, 5 and 6 apply; the table is the one above).
