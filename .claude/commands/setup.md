---
description: First-run interview. Asks the agency who they place and for whom, writes campaign.json with its icp block, then runs the free check. Never runs a play.
---

# Setup: the agency's ICP into campaign.json

Every play reads campaign.json. This command fills it in from a short interview so no play ever
runs on a guess. Ask one question at a time, offer the default in brackets, accept a bare Enter
as the default. Do not run any play from here.

If campaign.json already exists, read it first and offer each current value as the default.
Otherwise start from `campaign.example.json`.

## The interview, in order

1. **Slug** for run folders, lowercase with dashes, e.g. `acme-us-eng` [from agency name + country + function].
2. **Function you place**: engineering, sales, or another word. engineering and sales have a
   ready block under `functions`; another word copies the closest block and asks for its
   `job_titles` (the roles you fill) in step 7.
3. **HQ country** of the companies you sell to [United States] and its two-letter code [US].
4. **Company size** band, employees [50 to 1000]. Then ask whether any play should differ:
   play 3 quiet hiring [50-300], play 5 missing recruiter [10-100], play 8 unposted role [50-500].
5. **Industries out**, companies you never pitch [Staffing, Recruiting, Human Resources Services].
6. **Who buys**: the titles that own the hire, best first [the function block's `contact_titles`].
7. **Roles you fill** (`job_titles`) and the one role for the talent map (`talent_role`), its
   location (`talent_location`) and three keywords (`talent_keywords`).
8. **One or two proof points**, a placement or a number you can say in an email. Empty is fine.
9. **Offer lines**: with candidates ["I have {n} profiles ready this week."] and without
   ["We can have a shortlist to you within a week."].
10. **In one sentence each**: who you place, for whom, and what you turn down. These become the
    `icp` block, the human-readable version Claude reads before every run.

## Write campaign.json

Merge the answers into the example's shape. Add, at the top level:

```json
"icp": {
  "who_we_place": "senior backend and platform engineers",
  "for_whom": "US B2B software companies, 50 to 1000 people, engineering-led",
  "sizes": "50-1000 (play 3: 50-300, play 5: 10-100, play 8: 50-500)",
  "geos": "United States",
  "excluded": "staffing agencies, recruiting firms, HR services, security-cleared roles",
  "captured": "YYYY-MM-DD"
}
```

`captured` is today's date. Keep `candidates_file` as `runs/<slug>-p7/candidates.csv` and
`suppression_file` as `runs/suppression.csv`. Show the diff against the previous file (or the
example) before writing, then write it.

## Finish

Run `uv run hiring-signals check campaign.json` and show its output. If it fails on treg,
point at `treg login` or `treg topup`. If it passes, say the next step is
`/play7` (the talent map) or `/play4 5` (the cheapest signal play), and stop.
