"""hiring-signals check: everything a run needs, read without spending. No catalog calls."""
import json
import shutil
import subprocess
from datetime import date, timedelta

from . import config, log

MIN_TREG = (1, 3)  # first CLI with `treg --json call`, which treg.py parses


def _run(*argv) -> tuple[str | None, str]:
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=30)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        return None, str(e)[-200:]
    return (r.stdout.strip() if r.returncode == 0 else None), r.stderr.strip()[-200:]


def _version(text: str | None) -> tuple[int, ...]:
    try:
        return tuple(int(x) for x in (text or "").split()[-1].split(".")[:2])
    except ValueError:
        return ()


def run(config_path: str = "campaign.json") -> int:
    ok = True

    def line(good, text: str, fix: str = "") -> None:
        nonlocal ok
        ok = ok and bool(good)
        print(("ok    " if good else "FAIL  ") + text + ("" if good or not fix else f"  → {fix}"))

    out, _ = _run("treg", "--version")
    ver = _version(out)
    line(ver >= MIN_TREG, f"treg CLI {out or 'not found'}", "curl -fsSL https://treg.to/install.sh | sh  (or `treg update`)")

    out, err = _run("treg", "--json", "whoami")
    who = json.loads(out) if out else {}
    line(who.get("team"), f"treg signed in · team {who.get('team')}" if who.get("team") else f"treg not signed in · {err}", "treg login")

    out, _ = _run("treg", "--json", "balance")
    bal = (json.loads(out) if out else {}).get("balance_usd")
    if bal is None:
        line(False, "treg balance unreadable", "treg login, then treg balance")
    else:
        print(f"{'ok   ' if bal >= 5 else 'warn '} treg balance ${bal:.2f}" + ("" if bal >= 5 else "  → a 5-company test of every play is about $5: treg topup"))

    line(shutil.which("claude"), "claude CLI on PATH (plays 6 and 7)", "install Claude Code: https://claude.com/claude-code")

    errs = log.read(since=(date.today() - timedelta(days=7)).isoformat(), kinds=("error", "row_error", "discovery_error", "budget"))
    print(f"{'ok   ' if not errs else 'warn '} {len(errs)} logged errors in the last 7 days" + ("  → uv run hiring-signals tools --errors" if errs else ""))

    try:
        cfg = config.load(config_path)
        line(True, f"{config_path} · slug {cfg['slug']} · function {cfg['function']} · plays {', '.join(sorted(cfg['plays'], key=int))}")
        icp = cfg["icp"]
        line(True, f"{cfg['icp_path']} · {config.icp_line(cfg)} · providers {', '.join(sorted({p for d in icp['filters'].values() for p in d}))}")
        if cfg["icp_path"].endswith(".example.yaml"):
            print(f"warn  icp_file is the example → set icp_file: config/icp.yaml in {config_path}, then /setup")
        if icp.get("status") == "approved":
            print(f"ok    icp approved by {icp.get('approved_by') or '?'} {icp.get('approved_at') or ''}".rstrip())
        else:
            print("warn  icp status: proposed → the owner sets status: approved, approved_by and approved_at in the yaml; config/ locks after that")
        for k, v in (icp.get("open_decisions") or {}).items():
            print(f"warn  {k}: {v}")
    except (SystemExit, FileNotFoundError, json.JSONDecodeError) as e:
        line(False, f"{config_path}: {e}", "cp campaign.example.json campaign.json, then /setup")
    return 0 if ok else 1
