# Handoff: Recruitment GTM: 8 Plays (`hiring-signals`)

Updated 2026-12-23. This repo is a template for recruiting and staffing agencies, not a
single-client campaign: an agency signs in to its own treg account, fills in campaign.json, and
runs the eight plays. Read README.md (setup and the plays) and
CLAUDE.md (commands, rules, layout) first.

## State on 2026-12-23

- All eight plays are built, tested with fakes (`uv run pytest -q`) and run live on 5 companies
  each with a $1 cap. Every play returns rows after the dedup fixes; play 3 (quiet hiring) is
  the thinnest, expect 1 hit per 20 to 40 screened at about $0.05 each.
- treg calls go through `treg --json call` (exact charge and call id per call, idempotency key
  on every call so a timeout retry replays free). Person and email steps run the Pro route;
  play 7 runs Flash. `hiring-signals check` verifies the setup without spending.
- Data quality guards learned from the live rows: strict title match on the contact (synonyms
  for VP, CTO, CRO), employer check on people-search rows, job-system domains dropped,
  `off_domain` flag when the email sits on another domain, agencies and boards dropped by
  size-to-postings ratio, industry include/exclude lists.
- Design doc: docs/2026-12-09-eight-play-system.md.
- Nothing is sent. Sending, monitors and a scheduler are out of scope on purpose.

## Open for the first agency

1. Function first: engineering (config default) or sales.
2. ICP bands per play, HQ countries, industries out.
3. One or two real proof-point lines.
4. Run play 7 for the first talent map, speak to the shortlist, mark `agreed`.
