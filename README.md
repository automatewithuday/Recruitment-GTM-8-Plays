# Recruitment GTM: 8 Plays

Eight hiring-signal plays for recruiting and staffing agencies. The command-line tool inside is
called `hiring-signals`.

Full walkthrough: [martechs.io/playbooks/hiring-signals](https://martechs.io/playbooks/hiring-signals?utm_source=github&utm_medium=referral&utm_campaign=readme&utm_content=hiring-signals)

Outbound for recruiting and staffing agencies. Eight plays, each built on one moment when
a company needs help filling a seat: a leader just left, a new VP started, headcount grew
with no posts, a post went stale, there is no recruiter on staff, a post names a hard
requirement, your bench is ready, the role is not posted yet.

Every play runs the same four steps: spot the signal, find the person who feels the gap,
get a verified work email, write an opener that names the signal. Data comes through your
own [treg](https://treg.to) account (one login, many providers, priced per call). Nothing
is sent: the output is a CSV you read, then load into your sending tool.

This repo is a template: every agency runs its own copy on its own treg account and its own
`config/icp.yaml` and `campaign.json`. Nothing here is specific to one agency.

The play structure follows Michel Lieben's article "How to Get Recruiting Clients With
Claude Code (8 Plays You Can Copy)".

## Setup, about 10 minutes

1. Install [uv](https://docs.astral.sh/uv/) and [Claude Code](https://claude.com/claude-code)
   (Claude Code runs the Sonnet steps in plays 6 and 7 and the `/play` commands).
2. Install and sign in to treg: `curl -fsSL https://treg.to/install.sh | sh`, then `treg login`
   and `treg topup`. $10 covers a 5-company test of every play.
3. Click "Use this template" on
   [github.com/automatewithuday/Recruitment-GTM-8-Plays](https://github.com/automatewithuday/Recruitment-GTM-8-Plays)
   (or `git clone https://github.com/automatewithuday/Recruitment-GTM-8-Plays.git`), then
   `uv sync` in your copy.
4. In Claude Code, `/setup`: an interview (who you place, for whom, sizes, geos, exclusions,
   titles, proof points, offer lines) that writes two files. `config/icp.yaml` is who you
   target, with every filter in the vocabulary of the provider that applies it (hirebase size
   buckets, icypeas headcount ranges, BlitzAPI employee counts, AI Ark `employeeSize` ranges), so
   the search is what the provider can actually run. `campaign.json` is the copy and the
   thresholds: title sets, openers, offer lines, stale days, growth. Or copy
   `config/icp.example.yaml` and `campaign.example.json` and edit by hand. Nothing in the code
   carries a threshold; no play runs without the yaml. When the values are right, set
   `status: approved` in the yaml: from then on Claude proposes changes and never edits `config/`.
5. `uv run hiring-signals check`: confirms the treg CLI, your sign-in and balance, Claude Code,
   both config files and any open ICP decisions. Free.
6. Dry run: `uv run hiring-signals play4 campaign.json --budget 0`. It prints the search and
   the worst-case cost and spends nothing.
7. First real run: `uv run hiring-signals play4 campaign.json --budget 1 --max 5`, then read
   `runs/<slug>-p4-<date>/plays.csv`.

Or, inside Claude Code: `/play4 5`, `/play1`, `/week mon`. Each command dry-runs, shows the
estimate, asks before spending over $1, runs, and shows the rows.

## The plays

| Play | Signal | Who you reach | Source on treg | Measured, 5 companies | Worst case the dry run prints, 5 companies |
|---|---|---|---|---|---|
| 1 Empty seat | A leader of your function left a watched company this week | The senior leader still there, or the CEO under 50 people | Our own detector: weekly $0 Apollo snapshot of leaders at 1,000 growing ICP companies, diffed; each departure confirmed for $0.026 | about $0.30 (10 Dec, before the detector) | $2.74 |
| 2 New boss | A leader of your function started in the last 2 months | The new leader | AI Ark people search on months in the current job (dates to the month), plus new leader ids between two weekly watch snapshots, confirmed for $0.026 | about $0.50 (10 Dec, before AI Ark) | $0.89 |
| 3 Quiet hiring | Headcount up, zero posts | CEO or COO | icypeas growth list, hirebase jobs gate, PredictLeads confirms zero openings | about $0.75 (10 Dec, before the hirebase price change); monthly, ~180-company pool | $2.71 |
| 4 Stale opening | Post live past 60 days | Department head | hirebase career-page index, free GET on the post | $0.10 for 2, 1 with a valid email (27 Dec, 90-day ceiling) | $2.48 |
| 5 Missing recruiter | 4+ roles, nobody in talent | Founder | BlitzAPI companies by jobs, people search for recruiter titles, HarvestAPI job liveness | $0.36 for 1 pitchable company (27 Dec) | $5.15 |
| 6 Real requirement | Post with full description | Hiring manager | hirebase, Sonnet names the core skill | about $0.10 for 2 (27 Dec) | $2.48 |
| 7 Talent map | none, the bench | Candidates | treg people search (Flash route, exa), Sonnet scores | $0.097 per 100 profiles (27 Dec) | $0.20 |
| 8 Unposted role | Growing, no post for your candidate's role | Team lead | icypeas growth list, jobs search (hirebase, then TheirStack) | $0.06 for 3 (27 Dec) | $2.64 |

Measured costs are what live tests spent on the date shown; the worst case is every reservation at its cap (the
contact ladder, two email finds, the phone when configured), which live runs settle far below. Every treg call
carries a price ceiling and every run a budget cap; a run stops at the cap and keeps what it has. [TOOLS.md](TOOLS.md) lists every tool
each play calls with its reserve, measured price, provider limits and known quirks. Every call, failure and run is
one line in `runs/log.jsonl`; `uv run hiring-signals tools` sums it per tool and `tools --errors` lists the failures.

Routes: every people and email step runs treg's Flash route (cheaper providers first) with
verification on each email find; every address reaches the CSV with its verdict, and only `valid` ones carry no flag. A benchmark on
23 Dec 2026 (`uv run hiring-signals routes`) found the same people as the Pro route at about a
third of the cost per valid email; run it again on your own domains before trusting that for
your market. Every call carries an idempotency key, so a retry after a timeout replays the
stored answer instead of paying twice.

## Your own list

Any play runs on companies you already have:

```
uv run hiring-signals play4 campaign.json --budget 1 --companies my-accounts.csv
```

One domain per line, or a CSV with a `domain` column. The play checks its signal on each
domain instead of discovering companies, then finds the person and the email.

## What a run produces

`runs/<slug>-p<N>-<date>/plays.csv`: play, company, domain, size, industries, signal, signal_date,
role, evidence_url, contact_name, contact_title, linkedin_url, email, email_verified, phone, opener,
candidates_ready, candidates (the top 3 agreed fits, anonymised: years · title · why), flags. `phone` is filled only when `phones_on_best` is true in campaign.json
and the email came back `valid` (treg's phone waterfall, about $0.02 a hit).

Read the flags before anything goes out: `off_domain` means the email found sits on another
company's domain; `invalid`, `catch_all`, `unknown`, `provider` and `unverified` did not verify as `valid`; `phone_error` means the phone lookup failed and the row is otherwise complete; `no_contact`
and `no_email` are misses; `error` means a provider call failed for that row and `budget` that the run stopped
at the cap (both are tried again on the next run); `unconfirmed` (play 1 own list) means nobody checked the
person's employer today. Only rows with `email_verified` = `valid` and no flag are ready to load. A company with a
`no_contact` or `no_email` row becomes eligible again after `retry_after_days` (30); one a screen rejected
(plays 3, 5, 8) is skipped for `reject_days` (60) through `runs/rejects.csv`.

Play 7 appends its shortlist to `candidates.csv` with an empty `agreed` column; rows already
there are never rewritten. Fill `agreed` in after you speak to each person. Only agreed rows count toward "I have N profiles ready this week"; zero agreed
rows change the offer line to "a shortlist within a week". The email never claims more.

Play 7 is the cheap map: a role, a place and three keywords, 100 headlines read by Sonnet, 20
names for about $0.10, no job description needed. The deep map is
[recruiter-pipeline](https://github.com/automatewithuday/recruiter-pipeline): give it the job
description a play 4, 6 or 8 row points at and it reads every profile in full, gates on dated
years and stack, tiers the pool and writes a screening question per person, about $5 a role.
Its shortlist.csv joins the same bench with
`uv run hiring-signals import-shortlist shortlist.csv --role "..." --into runs/<slug>-p7/candidates.csv`,
`agreed` empty, deduped by LinkedIn URL; play 6 then matches on its fit reasoning. Play 7 never
rewrites those rows.

## Weekly routine

- Monday: plays 1 and 2 (`week mon`). It first takes the week's leader snapshot
  (`watch snapshot`, $0); play 1 diffs it against last Monday's. Before the first Monday, build
  the watchlist once: `uv run hiring-signals watch build campaign.json --budget 1` (1,000 growing
  ICP companies from icypeas, about $0.38; refresh monthly). The first Monday is a baseline only.
- Wednesday: plays 4 to 6 (`week wed`).
- Friday: play 8 (`week fri`).
- Monthly: play 3 (`/play3 10`), about 180 companies match its ICP in total, so a weekly run only re-screens rejects; and play 7 (`/play7`), the same query each week returns mostly the same 100 people. Import a recruiter-pipeline shortlist whenever a real opening comes up.

Companies already in any run's `plays.csv`, or in `runs/suppression.csv` (domain,reason),
are never pitched twice.

## Compliance

In the US, CAN-SPAM applies to business email: a working opt-out honored within 10 business
days. In the EU, GDPR Article 21 gives every person the right to opt out, and some countries
(Germany among them) require consent before marketing email. Check each market before you
send. Only offer profiles you hold, from people who agreed to be put forward.

## Development

`uv run pytest -q`. Tests run against fakes shaped like the real provider rows; no network.
Layout and rules for Claude Code are in `CLAUDE.md`.
