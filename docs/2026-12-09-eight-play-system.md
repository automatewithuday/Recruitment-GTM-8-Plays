# Eight hiring-signal plays on treg (+ Deepline later)

**Decision 2026-12-09:** v1 runs on treg only. Every Deepline tool below has a treg
twin (`crustdata.companies.search` takes the same growth filters, `icypeas.companies.search`
is cheaper still). Deepline comes in for monitors and scheduled Plays once a play runs weekly.

**Play 4 shipped and tested live 2026-12-09:** `hiring-signals play4 campaign.example.json --budget 1 --yes`,
5 companies, $0.19, 5 verified emails. One hirebase row mapped the employer to its job system's
domain (icims.com); `play4.ATS_DOMAINS` now drops those. Hirebase size bands can be wrong
(OpenAI came back as 201-500), so size is a soft filter until a second source confirms it.

Written 2026-12-09. Supersedes an earlier single-signal flow (open roles only, GetLeads).
play structure: Michel Lieben's X article "How to Get Recruiting Clients With
Claude Code (8 Plays You Can Copy)" (x.com/MichLieben/status/2130332794299744637),
which runs on ColdIQ. This doc re-plumbs every play onto treg and Deepline.

## What changed from v1

| v1 (Nov 21 plan) | This doc |
|---|---|
| One signal: open posting in the last 30 days | Eight signals across three phases: before the post, the live post, the bench |
| GetLeads for jobs, firmographics, contacts (6 credits left) | treg routed endpoints + Deepline tools and monitors |
| One pitch template | One opener per play, same four-step spine |
| Candidate teaser from the recruiter repo | Same, plus a standing talent map (play 7) that feeds plays 1 to 6 |

## The spine every play shares

1. Spot the signal (one source per play, below).
2. Find the person who feels the gap (`treg.people.search`, free tiers first; Deepline `search_contact` on its free allowance).
3. Verified email, mobile only on best accounts (`treg.people.email.find` with `X-Treg-Route-Verify: true`; `treg.people.phone.find`).
4. Opener that names the signal. Offer: 3 anonymized profiles, ready this week. Only profiles we hold and who agreed to be put forward.

## Stack map

| Capability | treg | Deepline | Price (measured, Dec 2026) |
|---|---|---|---|
| Company list by size, country, growth %, open-job count | `treg.companies.search` (26 providers) | `crustdata_v3_company_search` (filters: `headcount.growth_percent.6m`, employee count, `hiring`, country, industry) | treg $0 to $0.02/row; crustdata variable, cheap indexed |
| Headcount history by department | `companyenrich.companies.workforce` | `akta_headcount_trends` | $0.0098/call; 1.4 cr/call |
| A company's open jobs, first-seen date, description | `treg.companies.jobs` (free ATS boards, then hirebase $0.0015/row, PredictLeads $0.04/call up to 500 rows) | `predictleads_company_job_openings` (`first_seen_at_until`, `with_description_only`, `categories`) | $0 to $0.04/company; 0.56 cr/call |
| Job search across companies by title, country, age | `treg.companies.jobs.search` (`posted_within_days`, `country`) | `theirstack_job_search`, `leadmagic_job_search` | $0.0015 to $0.04/row; 0.15 to 0.56 cr/result |
| People who recently changed role (new hire or departure) | `contactout.people.search` (`recently_changed_jobs`, `past_job_title`, `company_size`) | `search_contact` (`experience_start_date_new_hire`, free allowance); monitors `deepline_native.company_new_hires` 1.75 cr/finding, `contact_job_changes` 6.5 cr/finding | $0.02/row |
| Company news events (hires, leaves) | `treg.companies.news` (akta $0.01, PredictLeads $0.04) | `predictleads_company_news_events` | per domain; use on a watchlist only |
| People at a company by title | `treg.people.search` (quickenrich, dropleads free; then $0.0004 to $0.02/row) | `search_contact` (free, 4,987 results left), `prebuilt/company-to-contact` ~0.08 cr/run | mostly free |
| Work email | `treg.people.email.find` (35 providers, misses free, `Verify`, `Domain-Match`) | `prebuilt/person-to-email` ~0.15 cr | $0.001 to $0.02/hit |
| Mobile | `treg.people.phone.find` | `prebuilt/person-to-phone` ~2.2 cr | $0.001 to $0.25/hit |
| Candidate search for the talent map | `treg.people.search` (`q`, `keywords`, `location`, `limit`) | `prebuilt/people-search` ~0.04 cr/result | $0.001 to $0.02/row |
| Scoring, opener drafting | Sonnet via `claude` CLI, batches of 5 (reference/notes_sonnet_batching_example.py) | | ~$0.001/row |

Balances on 2026-12-09: treg $2.00, Deepline 2.5 credits. Both need a top-up before
any play runs past a dry run.

## The eight plays

Each play: Signal → Source → Who → Opener → est. cost per company (measured prices,
labelled estimates). Companies already in any `runs/plays-*/plays.csv` are skipped
(dedup by domain). "Not interested" replies go on a suppression list.

### Part 1: before the job post exists

**Play 1, the empty seat.** A sales (or engineering) leader just left.
- Source: `contactout.people.search` with `past_job_title: ["VP Sales","Head of Sales","Sales Director"]`, `recently_changed_jobs: true`, `company_size` bands for the ICP. The *past* company is the target. $0.02/row.
  Fallback for a watchlist: `treg.companies.news` per domain, keep "leaves" events.
- Who: most senior sales leader still there (CRO, VP Sales); CEO under 50 people. `treg.people.search {company_domain, title}`.
- Opener: "Saw your Head of Sales moved on. Backfilling the role?"
- Est. $0.05 to $0.10 per company.

**Play 2, new boss, new team.** A new VP started in the last 60 days.
- Source: `contactout.people.search {job_title: ["VP Sales","VP Engineering"], recently_changed_jobs: true, company_size}` $0.02/row; or Deepline `search_contact` with `experience_start_date_new_hire`, `seniorities`, `company_employee_ranges` on the free allowance.
- Who: the new VP. Week 1 follow and engage on LinkedIn, profiles in month 1.
- Opener: "Congrats on the new role at [company]. Building out the team? I have 3 [role] profiles who know [their market]."
- Est. $0.02 to $0.05 per company.

**Play 3, quiet hiring.** Headcount up, zero posts.
- Source: `crustdata_v3_company_search` filter `headcount.growth_percent.6m >= 15`, employees 50 to 300, country; then `treg.companies.jobs` per domain (free boards, then hirebase). Keep companies with zero rows. Confirm the shortlist with PredictLeads ($0.04) because an untracked company also returns empty.
- Who: CEO or COO.
- Opener: "You've grown the team fast without posting a single role. Growing through referrals?"
- Est. $0.05 to $0.10 per company.

### Part 2: the job post is live

**Play 4, the stale opening.** Live after 60 days.
- Source: `predictleads.companies.job_openings` via treg with `active_only: true`, `first_seen_at_until: today-60d`, `categories` for the function; or `treg.companies.jobs.search {title, country}` then filter by first-seen. Drop staffing agencies by industry from the crustdata row.
- Who: department head at the right seniority. `treg.people.search {company_domain, title}`.
- Opener: "Your [role] post has been up for over two months. I have 3 profiles ready this week."
- Est. $0.05 to $0.08 per company.

**Play 5, the missing recruiter.** 4+ open roles, nobody in talent.
- Source: `crustdata_v3_company_search` with the `hiring` field group (open-job count >= 4), employees 10 to 100. Then `treg.people.search {company_domain, title: "recruiter"}` and Deepline `search_contact {departments: ["Human Resources"]}`; keep companies with none.
- Who: the founder.
- Opener: "[Number] open roles and nobody in talent acquisition. Want me to take the first one off your plate?"
- Est. $0.03 to $0.06 per company.

**Play 6, the real requirement.** A live post with full description.
- Source: `predictleads.companies.job_openings` with `with_description_only: true` ($0.04/call, up to 500 rows). Sonnet names the single skill the hire depends on, then picks 3 from the talent map.
- Who: hiring manager, as play 4.
- Opener: "Reading your [role] post, [skill] looks like the core of the job. I have 3 people with it."
- Est. $0.05 per company plus Sonnet.

### Part 3: build the bench

**Play 7, the talent map.** One role, one city.
- Source: `treg.people.search {q: "SDRs in Paris at B2B software companies", location, keywords, limit: 200}`. Routed cheapest first; expect $0.20 to $4 for 200 rows depending on provider. Sonnet scores 1 to 10 on time in role and listed skills; shortlist top 20. Outreach to the 20; keep who agrees to be put forward.
- This shortlist is what plays 1 to 6 send.
- Est. $1 to $5 per map plus Sonnet.

**Play 8, the unposted role.** Growing company, no post for the role your best candidate fits.
- Source: crustdata growth filter as play 3, then `treg.companies.jobs` and keep companies with no posting for [role].
- Who: the manager that role reports to.
- Opener: "Your team is growing and I'm working with a [role] who'd fit it. Worth a 15-minute call before you post the role?"
- Est. $0.05 to $0.10 per company.

## Weekly routine

- Monday: plays 1 to 3.
- Wednesday: plays 4 to 6.
- Friday: refresh the talent map, run play 8 for the strongest candidates.

## Guardrails

- Candidate claims: only N we hold and who agreed. Zero becomes "we can have a shortlist to you within a week".
- Proof point only from `proof_points` in config, closest by function, else dropped.
- Dedup by domain across all play runs; suppression list for "not interested".
- Every call capped: `max_cost_usd` on treg, `--dry-run` then sample of 10 on Deepline.
- CAN-SPAM: working opt-out honored within 10 business days. GDPR Art. 21 opt-out; Germany needs consent before marketing email.

## Repo structure (built 2026-12-10)

```
.claude/commands/   play1 ... play8, week, talent-map (the article's prompts, one per play)
src/hiring_signals/ cli.py runner.py spine.py companies.py contactout.py llm.py config.py
                    plays/p1_empty_seat ... p8_unposted_role, prompts/skill.md, prompts/score.md
tests/              test_play4.py, test_plays.py (fakes shaped like the real rows)
campaign.example.json  README.md  CLAUDE.md
```

Live test results, 5 companies each, $1 cap: play 1 $0.34 (3 rows), play 2 $0.21 (5), play 3
$0.52 (0), play 4 $0.19 (4), play 5 $0.25 (5), play 6 $0.23 (3), play 7 $0.03 (30 rows scored,
10 shortlisted), play 8 $0.29 (5, two no_contact). Sources that changed from the plan: play 5
uses BlitzAPI companies-by-jobs (min_per_company, size, HQ, is_agency server-side) instead of
jobspipe; play 3's cheap hirebase check adds nothing, PredictLeads is the real confirm.

## Code plan (as planned on 2026-12-09)

- `hiring-signals play <1..8> campaign.json --budget N [--yes]`. Each play is one module under `src/hiring_signals/plays/`, sharing `signal → people → contact → opener → export`.
- treg calls through the existing `treg.py` wrapper. Deepline through `subprocess` to the CLI (`deepline run ... --json-out`), or a Play file per batch step once a play is stable.
- Output: `runs/plays-<play>-<date>/plays.csv` with columns: play, company, domain, size, hq, signal, signal_date, evidence_url, role, contact_name, contact_title, email, email_verified, phone, opener, candidates_ready, flags.
- Build order: play 4 (cheapest, no watchlist), then 2, then 1, then 7, then 3, 5, 8, 6.

## Open questions

1. Which function first (engineering is the config default; the article's examples are sales).
2. ICP bands: size, HQ countries, industries out (drop staffing agencies by default).
3. Top up treg (suggest $25) and Deepline (suggest 100 credits) before the first 10-company run of play 4.
4. One or two real proof-point lines from the agency.
5. Confirm the talent map (play 7) uses the recruiter-pipeline repo rather than raw treg people search, once that repo exposes `pipeline.run(stop_after=3)`.
