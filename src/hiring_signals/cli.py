"""hiring-signals play1..play8 campaign.json --budget N [--yes] [--max N] [--companies FILE]
hiring-signals talent-map  (= play7)      hiring-signals week mon|wed|fri campaign.json --budget N
hiring-signals import-shortlist shortlist.csv --role "ServiceNow GRC Architect" --into runs/<slug>/candidates.csv
hiring-signals check [campaign.json]      treg CLI, sign-in, balance, claude, config: free

--budget 0 is a dry run: prints what the play would search and the worst-case cost,
spends nothing. Each stage is cached under runs/<slug>-p<N>/ so a rerun is free.
"""
import argparse
import sys
from datetime import date

from . import check, config, env, plays, runner, spine, treg
from .budget import Budget, BudgetExceeded


def _estimate(play, cfg: dict) -> float:
    return play.estimate(cfg) + cfg["max_companies"] * (spine.PERSON_CAP * len(cfg["contact_titles"]) + spine.EMAIL_CAP)


def run_one(n: int, a, cfg_all: dict, call=treg.call, today: date | None = None) -> int:
    cfg = config.for_play(cfg_all, n)
    if a.max:
        cfg["max_companies"] = a.max
    play = plays.get(n)
    companies = runner.read_companies(a.companies) if a.companies else None
    est = _estimate(play, cfg)
    print(f"play {n} · {play.NAME} · {cfg['slug']} · {cfg['function']} · up to {cfg['max_companies']} companies"
          f"{' from ' + a.companies if a.companies else ''} · worst case ${est:.2f}")
    if a.budget <= 0:
        print("dry run ·", play.describe(cfg) if hasattr(play, "describe") else "no spend")
        return 0
    if not a.yes and input(f"spend up to ${a.budget:.2f}? [y/N] ").strip().lower() != "y":
        return 1
    budget = Budget(a.budget)
    try:
        rows = runner.run(play, cfg, budget, call, today, companies)
    except BudgetExceeded as e:
        print(f"stopped: {e}", file=sys.stderr)
        return 2
    out = f"runs/{cfg['slug']}-p{n}/" + ("candidates.csv" if n == 7 else "plays.csv")
    print(f"{len(rows)} rows · spent ${budget.spent:.4f} · {out}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="hiring-signals", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("config")
        p.add_argument("--budget", type=float, required=True, help="USD cap for this run; 0 = dry run")
        p.add_argument("--yes", action="store_true", help="skip the spend confirmation")
        p.add_argument("--max", type=int, help="companies to pitch (overrides max_companies)")
        p.add_argument("--companies", help="your own list: one domain per line, or a CSV with a domain column")

    for n, mod in plays.MODULES.items():
        common(sub.add_parser(f"play{n}", help=plays.get(n).HELP))
    common(sub.add_parser("talent-map", help="alias of play7"))
    i = sub.add_parser("import-shortlist", help="add a recruiter-pipeline shortlist.csv to a candidates.csv, agreed left empty")
    i.add_argument("shortlist")
    i.add_argument("--role", required=True, help="the role these candidates fit, as the openers name it")
    i.add_argument("--into", required=True, help="candidates.csv to append to (campaign.json candidates_file)")
    w = sub.add_parser("week", help="mon: plays 1-3 · wed: 4-6 · fri: 7-8")
    w.add_argument("day", choices=list(plays.WEEK))
    common(w)
    c = sub.add_parser("check", help="treg CLI, sign-in, balance, claude on PATH, campaign.json; spends nothing")
    c.add_argument("config", nargs="?", default="campaign.json")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        return check.run(a.config)
    if a.cmd == "import-shortlist":
        n = runner.import_shortlist(a.shortlist, a.role, a.into)
        print(f"{n} candidates added to {a.into} · mark agreed=yes after speaking to each")
        return 0
    env.load()
    cfg_all = config.load(a.config)
    if a.cmd == "week":
        return max(run_one(n, a, cfg_all) for n in plays.WEEK[a.day])
    n = 7 if a.cmd == "talent-map" else int(a.cmd.removeprefix("play"))
    return run_one(n, a, cfg_all)
