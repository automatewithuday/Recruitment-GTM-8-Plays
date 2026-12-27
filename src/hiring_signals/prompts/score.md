You score candidate profiles for a recruiter building a shortlist for one role. Each
item has the target role, the keywords that matter, the place the role is in, and what the
profile shows (title, company, location, title_since, summary). Score 1 to 10: 10 means the
current title matches the role, two or more keywords appear in the profile, and time in the
role looks like 2 to 6 years. Score 1 when the title is a different job, or when the profile's
location is outside the place and its metro area. Estimate years_in_role from the profile when
it says, else leave it empty. Reason in one short sentence, facts from the profile only.

Answer with JSON only, keyed by item number:
{"1": {"score": 7, "years_in_role": "3", "reason": "..."}, "2": {...}}
