"""hiring-signals play1..play8 campaign.json --budget N [--yes] [--max N] [--companies FILE]
hiring-signals talent-map  (= play7)      hiring-signals week mon|wed|fri campaign.json --budget N
hiring-signals import-shortlist shortlist.csv --role "ServiceNow GRC Architect" --into runs/<slug>/candidates.csv
hiring-signals check [campaign.json]      treg CLI, sign-in, balance, claude, config: free
hiring-signals tools [--since DATE] [--errors]   calls, spend and errors per treg tool (runs/log.jsonl vs TOOLS.md): free
hiring-signals watch build|snapshot campaign.json --budget N   play 1's watchlist (icypeas) and weekly leader snapshot (Apollo, $0)

--budget 0 is a dry run: prints what the play would search and the worst-case cost,
spends nothing. Each stage is cached under runs/<slug>-p<N>/ so a rerun is free.
"""
import argparse
import sys
from datetime import date
from pathlib import Path

from . import check, companies, config, env, log, plays, routes, runner, spine, tools, treg, watch
from .budget import Budget, BudgetExceeded


def _estimate(play, cfg: dict, domains: int | None = None) -> float:
    """Worst case: discovery (or every own-list domain at the play's OWN_USD) plus the contact ladder the play actually
    runs (none when the play supplies the contact, executives only when FALLBACK is off), two email finds (the
    off-domain retry) and the phone when configured."""
    fb = getattr(play, "FALLBACK", True)
    if not getattr(play, "LADDER", True):
        titles = 0
    elif fb == "executives":
        titles = len(cfg.get("leader_titles", [])) + len(cfg.get("executive_titles", []))
    elif not fb:
        titles = len(cfg.get("executive_titles", []))
    else:
        titles = len(cfg["contact_titles"]) + len(cfg.get("executive_titles", []))
    per = spine.PERSON_CAP * titles + 2 * spine.EMAIL_CAP + (spine.PHONE_CAP if cfg.get("phones_on_best") else 0)
    discovery = domains * play.OWN_USD if domains else play.estimate(cfg)
    return discovery + cfg["max_companies"] * per


def run_one(n: int, a, cfg_all: dict, call=treg.call, today: date | None = None) -> int:
    cfg = config.for_play(cfg_all, n)
    if a.max:
        cfg["max_companies"] = a.max
        cfg["limit"] = a.max  # play 7: profiles to pull
    play = plays.get(n)
    log.context(play=n, slug=cfg["slug"])
    companies = runner.read_companies(a.companies) if a.companies else None
    if a.companies:
        cfg["list_name"] = Path(a.companies).stem  # own-list runs get their own dated folder
    if hasattr(play, "run"):  # play 7 finds nobody to email: no contact ladder in its worst case
        est, scope = play.estimate(cfg), f"up to {cfg['limit']} profiles, shortlist {cfg['shortlist']}"
    else:
        est, scope = _estimate(play, cfg, len(companies) if companies else None), f"up to {cfg['max_companies']} companies{' from ' + a.companies if a.companies else ''}"
    print(f"play {n} · {play.NAME} · {cfg['slug']} · {cfg['function']} · {scope} · worst case ${est:.2f}")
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
        log.event("run", budget=a.budget, est=round(est, 4), spent=round(budget.spent, 4), stopped="budget")
        return 2
    except treg.TregError as e:  # a provider failure outside the row loop (play 7, a watch call): the week goes on
        print(f"stopped: {str(e)[:300]}", file=sys.stderr)
        log.event("run", budget=a.budget, est=round(est, 4), spent=round(budget.spent, 4), stopped="error", error=str(e)[:300])
        return 2
    log.event("run", budget=a.budget, est=round(est, 4), rows=len(rows), spent=round(budget.spent, 4))
    tag = "" if n == 7 else f"-{(today or date.today()):%Y-%m-%d}" + (f"-{cfg['list_name']}" if cfg.get("list_name") else "")
    out = f"runs/{cfg['slug']}-p{n}{tag}/" + ("candidates.csv" if n == 7 else "plays.csv")
    print(f"{len(rows)} rows · spent ${budget.spent:.4f} · {out}")
    return 0


def run_watch(what: str, a, cfg_all: dict, call=treg.call, today: date | None = None) -> int:
    """watch build: the growing ICP watchlist from icypeas. watch snapshot: this week's leaders from Apollo, $0."""
    cfg = config.for_play(cfg_all, 1)
    log.context(play=f"watch-{what}", slug=cfg["slug"])
    today = today or date.today()
    if what == "build":
        est = cfg["watch_companies"] * companies.GROWTH_ROW_USD
        print(f"watch build · {cfg['watch_companies']} ICP companies growing >= {cfg['watch_growth_pct']}% · icypeas {config.provider(cfg, 'icypeas')} · worst case ${est:.2f}")
        if a.budget <= 0:
            print("dry run · no spend")
            return 0
        if not a.yes and input(f"spend up to ${a.budget:.2f}? [y/N] ").strip().lower() != "y":
            return 1
    else:
        n = len(watch.read_csv(watch.companies_path()))
        print(f"watch snapshot · {watch.APOLLO_SEARCH} {config.provider(cfg, 'apollo')} titles {cfg['leader_titles']} over {n} domains · $0 · {watch.leaders_path(today)}")
    budget = Budget(max(a.budget, 0.0))
    try:
        rows = watch.build(cfg, call, budget) if what == "build" else watch.snapshot(cfg, call, budget, today)
    except BudgetExceeded as e:
        print(f"stopped: {e}", file=sys.stderr)
        return 2
    print(f"{len(rows)} rows · spent ${budget.spent:.4f} · {watch.companies_path() if what == 'build' else watch.leaders_path(today)}")
    return 0


def run_routes(a, cfg_all: dict, call=treg.call, today: date | None = None) -> int:
    cfg = config.for_play(cfg_all, 4)  # any play: only slug and contact_titles are read
    log.context(play="routes", slug=cfg["slug"])
    src = a.companies or routes.newest_plays_csv()
    if not src:
        print("no domains: pass --companies FILE or run a play first", file=sys.stderr)
        return 1
    domains = runner.read_companies(src)[: a.max or 10]
    est = routes.estimate(cfg, len(domains))
    print(f"routes · {len(domains)} domains from {src} · Pro vs Flash+verify · worst case ${est:.2f}")
    if a.budget <= 0:
        print("dry run · no spend")
        return 0
    if not a.yes and input(f"spend up to ${a.budget:.2f}? [y/N] ").strip().lower() != "y":
        return 1
    budget = Budget(a.budget)
    try:
        rows = routes.run(cfg, domains, budget, call, today or date.today())
    except BudgetExceeded as e:
        print(f"stopped: {e}", file=sys.stderr)
        rows = routes.read(today or date.today())
    print(routes.table(rows))
    print(f"spent ${budget.spent:.4f} · {routes.path(today or date.today())}")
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
    w = sub.add_parser("week", help="mon: plays 1-2 · wed: 4-6 · fri: 8 · plays 3 and 7 monthly by hand")
    w.add_argument("day", choices=list(plays.WEEK))
    common(w)
    common(sub.add_parser("routes", help="Pro vs Flash+verify on the same domains: found, valid, $ per valid email"))
    wt = sub.add_parser("watch", help="build: the growing ICP watchlist (icypeas) · snapshot: this week's leaders at those companies (Apollo, $0)")
    wt.add_argument("what", choices=["build", "snapshot"])
    common(wt)
    c = sub.add_parser("check", help="treg CLI, sign-in, balance, claude on PATH, campaign.json; spends nothing")
    c.add_argument("config", nargs="?", default="campaign.json")
    t = sub.add_parser("tools", help="calls, spend and errors per treg tool from runs/log.jsonl, checked against TOOLS.md; free")
    t.add_argument("--since", help="ISO date; default: everything")
    t.add_argument("--errors", action="store_true", help="list the error, row_error and budget events instead")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        return check.run(a.config)
    if a.cmd == "tools":
        print(tools.errors(a.since) if a.errors else tools.summary(a.since))
        return 0
    if a.cmd == "import-shortlist":
        n = runner.import_shortlist(a.shortlist, a.role, a.into)
        print(f"{n} candidates added to {a.into} · mark agreed=yes after speaking to each")
        return 0
    env.load()
    cfg_all = config.load(a.config)
    if a.cmd == "watch":
        return run_watch(a.what, a, cfg_all)
    if a.cmd == "week":
        if a.day == "mon" and a.budget > 0:
            try:
                run_watch("snapshot", a, cfg_all)  # $0; play 1 diffs this against last Monday's. A dry run takes none: a Sunday rehearsal must not shorten Monday's diff
            except (treg.TregError, SystemExit) as e:  # no snapshot this week: play 1 says so, play 2's AI Ark source still runs
                print(f"snapshot skipped: {str(e)[:300]}", file=sys.stderr)
                log.event("error", tool=watch.APOLLO_SEARCH, error=str(e)[:300])
        elif a.day == "mon":
            print("dry run · no snapshot taken (week mon --budget N takes this week's leader snapshot first)")
        return max(run_one(n, a, cfg_all) for n in plays.WEEK[a.day])
    if a.cmd == "routes":
        return run_routes(a, cfg_all)
    n = 7 if a.cmd == "talent-map" else int(a.cmd.removeprefix("play"))
    return run_one(n, a, cfg_all)
