# Running a play: the shared procedure

Every `/playN` skill follows these steps. The skill file names the play's signal, its CLI line and what to
read in its CSV; this file is how a run goes. Values in braces come from campaign.json.

First run of the day: `uv run hiring-signals check` (free) confirms the treg CLI, sign-in, balance,
campaign.json, the ICP and the count of logged errors in the last 7 days.

1. Parse `$ARGUMENTS`: a number is the company count (`--max`; for play 7 the profile count), a two-letter
   or full country name is a proposed change to `filters.country` in `config/icp.yaml` (every provider block;
   campaign.json has no country): show the diff, apply it only if the user asks (never when the yaml says
   `status: approved`: then propose and the owner edits), a function name (engineering, sales, ...) must exist
   under `functions` in campaign.json, and a path ending in .txt or .csv is the agency's own list
   (`--companies FILE`). Empty arguments mean the defaults in campaign.json.
2. Dry run first and show the line it prints (the search body and the worst-case cost):
   `uv run hiring-signals playN campaign.json --budget 0 [--max N] [--companies FILE]`
3. If the worst case is over $1, ask before spending. Then run with `--budget <cap> --yes`.
   The run prints every row with its flags, any line in the post that limits who can be hired (`post says`), the
   spend per tool, the calls treg replayed and the errors. Steps 4 and 5 are done from that output, so
   nothing needs a second lookup: `spent` is what treg charged, not an estimate. Don't print the CSV, run `tools`, or open the play's code,
   `campaign.json`, the log, `rows.json` or `targets.json` unless a printed line needs explaining.
   The free check and the dry run go in one command.
   **One look outside** (plays 2, 3, 5 and 8, free): the data providers lag, so before calling a row load, fix or hold,
   check what its skill file lists under "Look outside". Do all of it for all rows side by side in one turn, then write
   the reply. If something can't be confirmed, say so in the reply; don't chase it for a second turn.
   Open the reply with how many rows are ready to load as written, and give each row one action: load, fix then load,
   or hold. A `READ FIRST` row is never ready as written, but it is not a flag: the flags column shows what the CSV has.
   Say so when a role is a stretch for what the agency places. When a row is on hold, end by offering to look for a
   replacement with what is left under the cap.
4. Read `runs/<slug>-pN-<date>/plays.csv` and show the rows as a table: company, signal, contact, title, email,
   verdict, flags, opener. Call out every row with a flag: `off_domain`, `invalid`, `catch_all`, `unknown`,
   `provider`, `unverified` (the email did not verify as `valid`), `no_contact`, `no_email`, `phone_error`,
   `unconfirmed` (play 1 own list), `error` and `budget` (tried again next run). Those are read-before-use; only a
   `valid` email with no flag is ready to load.
5. After the run, `uv run hiring-signals tools --errors --since <today>` (free). Show any line it prints: a
   provider error, a row that failed, a budget stop. `uv run hiring-signals tools --since <today>` shows what
   the run spent per tool; TOOLS.md says what each tool is for and its limits.
6. Each play's ladder is the function's `contact_titles` (or the play's own `plays.N.contact_titles` in
   campaign.json, which overrides it for that play only); plays 3 and 5 pitch executives or nobody, play 8 falls
   back to the executives only. A title the agency wants added goes in campaign.json, never in code.
7. Never send anything. Never claim candidates that are not agreed rows in candidates.csv. Never edit
   `config/` once the ICP is approved: propose, with the rows the change would move.
