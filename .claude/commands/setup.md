---
description: First-run interview. Asks the agency who they place and for whom, writes config/icp.yaml (filters in each provider's vocabulary) and campaign.json, then runs the free check. Never runs a play.
---

# Setup: the agency's ICP into config/icp.yaml and campaign.json

Every play reads two files. `config/icp.yaml` says who to target, with each filter written in
the vocabulary of the provider that applies it (hirebase, icypeas, BlitzAPI, AI Ark).
`campaign.json` holds the copy and thresholds: title sets, openers, offer lines, stale days,
growth. This command fills both from a short interview so no play ever runs on a guess. Ask one
question at a time, offer the default in brackets, accept a bare Enter as the default. Do not
run any play from here.

If `config/icp.yaml` has `status: approved`, a hook refuses edits under `config/`: this is a
health check, not a setup. Run `uv run hiring-signals check` and stop. If the files exist and
are not approved, read them first and offer each current value as the default. Otherwise start
from `config/icp.example.yaml` and `campaign.example.json`.

## The interview, in order

1. **Slug** for run folders, lowercase with dashes, e.g. `acme-us-eng` [agency + country + function].
2. **Function you place**: engineering, sales, or another word. engineering and sales have a
   ready block under `functions` in campaign.json; another word copies the closest block and
   asks for its `job_titles` in step 7.
3. **HQ country** of the companies you sell to [United States]. Write it once per provider block
   in the example, in that provider's spelling: hirebase `geo_locations[{country}]`, icypeas
   `location.include`, BlitzAPI `hq.country_code.include` (two-letter), AI Ark
   `location {any: {include: [...]}}`, PredictLeads `company_location`, Apollo `organization_locations`.
4. **Company size**, employees [50 to 1000]. Snap to the providers' buckets and write every
   provider block in the example, with the key the code reads: hirebase `size_range` strings
   (`51-200`, `201-500`, `501-1000`), icypeas `headcount {">": lo-1, "<": hi+1}`, BlitzAPI
   `employee_count {min, max}`, AI Ark `employeeSize {type: RANGE, range: [{start, end}]}`,
   PredictLeads `company_sizes` LinkedIn buckets, Apollo `organization_num_employees_ranges`
   (`"min,max"` strings). A key the code does not read is silently ignored, so copy the example's
   spelling exactly. Then per play: play 3 quiet hiring [50-300],
   play 5 missing recruiter [10-100], play 8 unposted role [50-500], under `plays:`.
5. **Industries in**, and **industries out** [staffing, recruiting, HR services, defense; ask about IT services
   and consultancies too: they hire offshore and resell, and a per-play exclude under `plays:` keeps them out of
   plays 3 and 8 while the rest of the ICP keeps them]. hirebase uses `industries` ("Tech, Software & IT Services")
   plus `subindustries` (the exclude list is where defense goes); icypeas uses LinkedIn industry names (quote any
   label with a comma, or the yaml splits it in two), AI Ark its own lower-case list (ai-ark.com/static/industries.csv);
   BlitzAPI's `industry.include` takes exact LinkedIn labels server-side. Then **words in a post that mean turn
   down** [clearance, TS/SCI, top secret, polygraph]: `filters.description.code.exclude_regex`, applied to titles and
   descriptions in plays 4, 5 and 6. Verify an unfamiliar value with `treg catalog get <id>` before writing it, and
   note the date in the `filters:` comment.
6. **Who buys**: the titles that own the hire, best first [the function block's `contact_titles`]. For every title the
   agency names, generate and write the variants a profile may carry ("VP Engineering", "VP of Software
   Engineering", "SVP Engineering", "Vice President, Engineering", "CTO", "Chief Technical Officer"): the code
   normalises abbreviations (VP, SVP, EVP, C-level) but not a different noun. Never list in-house recruiting
   titles (Head of Talent, Talent Acquisition) as buyers: they are the competitor. Then ask: **same ladder for every
   play?** A play that needs its own (play 5 pitches the founder, play 3 the CEO) gets `contact_titles` under
   `plays.N` in campaign.json; that key overrides the function's list for that play only, so each play runs alone.
7. **Roles you fill** (`job_titles`) and the talent-map role (`talent_role`), its location and
   three keywords.
8. **One or two proof points**. Empty is fine.
9. **Offer lines**: with candidates ["I have {n} profiles ready this week."] and without
   ["We can have a shortlist to you within a week."].
10. **In one sentence each**: who you place, for whom, what you turn down, and why those bands
    and exclusions → `statement:` (`who_we_place`, `for_whom`, `turn_down`, `why`). The `why` is
    what Claude reads when it proposes a change to the ICP.
11. **Open decisions**: anything they could not answer goes under `open_decisions:` as
    `DECIDE_n: "..."`. `check` prints them until they are resolved.

## Write the files

- `config/icp.yaml` in the shape of `config/icp.example.yaml`: `status: proposed`,
  `approved_by: null`, `statement`, `filters` (dimension → provider → the provider's own keys),
  `plays` overrides, `open_decisions`. Nothing else: a rule the code does not read does not go
  in the yaml (agency and job-system drops live in code, see CLAUDE.md). Comment each provider block with
  the date its vocabulary was verified.
- `campaign.json` in the shape of `campaign.example.json`, `icp_file: config/icp.yaml`.
- Show the diff against the previous files (or the examples) before writing, then write.

## Finish

Run `uv run hiring-signals check campaign.json` and show its output. If it fails on treg, point
at `treg login` or `treg topup`. Tell the owner: when the values are right, set
`status: approved`, `approved_by` and `approved_at` in `config/icp.yaml` by hand; from then on
Claude proposes changes and never edits `config/`. Then say the next step is `/play7` (the
talent map) or `/play4 5` (the cheapest signal play), and stop.
