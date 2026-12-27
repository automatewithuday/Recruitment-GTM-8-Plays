# Decisions

One line per decision, dated. CLAUDE.md keeps only what is still true; the history lives here.

- 2026-12-23 All eight plays built, tested with fakes (`uv run pytest -q`), run live on 5 companies each. Play 3 (quiet hiring) is the thinnest: 1 hit per 20 to 40 screened.
- 2026-12-23 treg calls go through `treg --json call` with an Idempotency-Key per call, so a timeout retry replays free.
- 2026-12-23 Route benchmark (`hiring-signals routes`, 10 US tech domains, engineering titles): both routes found the same 5 companies, 4 of 5 the same person, every email `valid`. Pro $0.0166 per valid email, Flash+verify $0.0114 (on 5 never-seen domains Pro $0.037 vs Flash $0.011). Person, email and play 7 moved to Flash+verify.
- 2026-12-23 Play 4 live: 5 companies, $0.351, 4 valid emails, 1 `off_domain`.
- 2026-12-23 Play 1 rebuilt as our own departure detector (`watch.py`): icypeas watchlist of 1,000 growing ICP companies ($0.38), `apollo.people.search` weekly leader snapshot ($0), diff of two snapshots, `apollo.people.enrich` ($0.026) confirms each departure. Executives first under `ceo_under_employees`; phone on valid rows when `phones_on_best`.
- 2026-12-23 ContactOut and the PredictLeads `leaves` feed dropped from play 1 discovery after a live probe: year-level dates, 1 usable row in 5.
- 2026-12-23 Play 2 moved to AI Ark (Uday, after two probes). ContactOut `recently_changed_jobs` dated roles by year and fired on side roles (2 usable in 5, $0.10). `aiark.people.search` filters on months in the current job, dates every position to the month, carries the size band (2 clean CTOs, 1 Field CTO in 5, $0.009; 598 US leaders within 3 months). Window: `plays.2.started_within_months` = 2. contactout.py deleted.
- 2026-12-23 Play 2 second source: `watch.arrivals()`, a leader id new to a watched company between two snapshots, confirmed with `apollo.people.enrich` ($0.026). PredictLeads `hires` feed not added: no title filter, same weakness as `leaves`.
- 2026-12-23 Offer line names the role: "I have {n} {talent_role} profiles who know your market."
- 2026-12-23 Fallback catalogs: Signalbase is on none of treg, Monid or Deepline. Deepline has Crunchbase / Intellizence executive-change search (own key only) and FullEnrich (0.35-4.9 credits a result); treg `people.phone.find` does the same waterfall for about $0.02. treg stays primary, Deepline is the fallback when a provider is missing on treg.
- 2026-12-23 ICP (Uday): defense out, "systems engineer" dropped from `job_titles`, play 6 newest first.
- 2026-12-26 `checks:` and `exclusions:` removed from the ICP yaml: no code read them, and the same rule sat in four places. Agency and job-system drops stay in code; defense stays in the hirebase `subindustries.exclude` block.
- 2026-12-26 `/setup` step 4 writes AI Ark `employeeSize` (the key play 2 reads), not `company_size`; steps 3 and 4 cover the PredictLeads and Apollo blocks too. Country is a `filters.country` proposal in the yaml; campaign.json has no country keys.
- 2026-12-26 `check` warns when `icp_file` points at `.example.yaml`. `config-lock.sh` also screens Bash commands that look like a write under `config/`.
- 2026-12-27 Email step retries by name + domain when the LinkedIn lookup lands off-domain (`spine.email`): the finders still hold the previous employer for someone months into a job. Play 2's three `off_domain` rows from 2026-12-23 all recovered to `valid` on the new domain for $0.06; the run's CSV was patched. Play 2 closed: 5 of 5 rows usable.
