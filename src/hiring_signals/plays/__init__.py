"""The eight plays. Each module exposes NAME, HELP, estimate(cfg) -> usd,
find(cfg, call, budget, today) -> targets, check(domain, cfg, call, budget, today) -> target|None.
A target has: company, domain, size, industries, signal, signal_date, evidence_url, role."""
from importlib import import_module

MODULES = {1: "p1_empty_seat", 2: "p2_new_boss", 3: "p3_quiet_hiring", 4: "p4_stale_opening",
           5: "p5_missing_recruiter", 6: "p6_real_requirement", 7: "p7_talent_map", 8: "p8_unposted_role"}

WEEK = {"mon": [1, 2], "wed": [4, 5, 6], "fri": [8]}  # plays 3 and 7 run monthly by hand: play 3's pool is ~180 companies, play 7's query returns the same 100 people each week (2026-12-27)


def get(n: int):
    return import_module(f"{__name__}.{MODULES[n]}")
