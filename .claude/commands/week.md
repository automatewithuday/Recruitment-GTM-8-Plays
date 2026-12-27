---
description: Run the week's plays. mon = plays 1 and 2 (before the post exists; play 3 runs monthly on its own), wed = 4 to 6 (the post is live), fri = 8 (the bench goes out; play 7 refreshes it monthly).
---

# The weekly routine

Spread the plays across the week so each signal gets fresh attention.

- Monday: plays 1 and 2, the signals that fire before a job post exists. Play 3 is a monthly sweep (`/play3 10`): about 180 companies match it in total.
- Wednesday: plays 4 to 6, live and stale posts.
- Friday: play 8 for the strongest agreed candidates. Play 7 refreshes the bench monthly by hand (`/play7`).

`$ARGUMENTS` is the day: mon, wed or fri. Optional: a company count.

## How to run it

Follow `.claude/skills/_run/RUN.md` with `uv run hiring-signals week <day> campaign.json` as the command:
dry run first, ask over $1, run with `--yes`, then one table per play from each `runs/<slug>-pN-<date>/plays.csv`,
flagged rows called out, the total spent, and `uv run hiring-signals tools --errors --since <today>`.
