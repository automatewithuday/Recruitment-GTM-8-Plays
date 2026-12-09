# Handoff: hiring-signals

Updated 2026-12-10. This repo is a product for recruiting and staffing agencies, not a
single-client campaign: an agency signs in to its own treg account, fills in campaign.json, and
runs the eight plays. Read README.md (setup and the plays) and
CLAUDE.md (commands, rules, layout) first.

## State on 2026-12-10

- All eight plays are built, tested with fakes (`uv run pytest -q`, 17 tests) and run live on
  5 companies each with a $1 cap. Plays 1, 2, 4, 5, 6, 7, 8 return rows. Play 3 (quiet hiring)
  returned zero in two runs: a growth company with confirmed zero openings is rare and each
  screened company costs about $0.05. Keep it, expect 1 hit per 20 to 40 screened.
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
