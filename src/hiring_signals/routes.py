"""hiring-signals routes: the same domains through Pro and through Flash+verify, so the
cheaper route per valid email is a measurement, not a guess. Nobody is emailed from here."""
import csv
from datetime import date
from pathlib import Path

from . import spine
from .budget import BudgetExceeded
from .treg import TregError, _key

ROUTES = {"pro": ":pro", "flash": ":flash"}  # suffix on every treg.<capability> id, replacing the one spine uses
COLUMNS = ["domain", "route", "contact_name", "contact_title", "email", "email_verified", "usd", "error"]


def estimate(cfg: dict, n: int) -> float:
    return n * len(ROUTES) * (spine.PERSON_CAP * len(cfg["contact_titles"]) + spine.EMAIL_CAP)


def path(today: date) -> Path:
    return Path("runs") / f"routes-{today:%Y-%m-%d}.csv"


def newest_plays_csv() -> str | None:
    found = sorted(Path("runs").glob("*/plays.csv"), key=lambda p: p.stat().st_mtime) if Path("runs").exists() else []
    return str(found[-1]) if found else None


def _routed(call, suffix: str, spent: list[float], salt: str):
    """call() that appends the route suffix to routed ids and records every charge. spine.email already asks for
    verification. The idempotency key is salted so a play's earlier call on the same domain is not replayed free,
    which would show Pro at $0 (seen 2026-12-23)."""
    def c(tool, params=None, body=None, headers=None):
        tool = tool.split(":")[0] + suffix if tool.startswith("treg.") else tool
        headers = {**(headers or {}), "Idempotency-Key": _key(tool + salt, params, body)}
        data, usd = call(tool, params, body, headers)
        spent.append(usd)
        return data, usd
    return c


def run(cfg: dict, domains: list[str], budget, call, today: date) -> list[dict]:
    rows: list[dict] = []
    salt = f"|routes|{today:%Y-%m-%d}"
    for d in domains:
        for name, suffix in ROUTES.items():
            spent: list[float] = []
            row = {"domain": d, "route": name, "usd": 0.0, "error": ""}
            c = _routed(call, suffix, spent, salt)
            try:
                who = spine.person(d, cfg["contact_titles"], call=c, budget=budget)
                if who:
                    row.update(who)
                    row.update(spine.email(d, who, c, budget))
            except TregError as e:
                row["error"] = str(e)[:120]
            except BudgetExceeded:
                row["usd"] = round(sum(spent), 4)
                rows.append(row)
                write(rows, today)
                raise
            row["usd"] = round(sum(spent), 4)
            rows.append(row)
    write(rows, today)
    return rows


def write(rows: list[dict], today: date) -> None:
    p = path(today)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def read(today: date) -> list[dict]:
    p = path(today)
    return list(csv.DictReader(p.open())) if p.exists() else []


def summary(rows: list[dict]) -> list[dict]:
    out = []
    for name in ROUTES:
        rs = [r for r in rows if r["route"] == name]
        valid = sum(1 for r in rs if r.get("email_verified") == "valid")
        usd = sum(float(r.get("usd") or 0) for r in rs)
        out.append({"route": name, "domains": len(rs), "found": sum(1 for r in rs if r.get("contact_name")),
                    "emails": sum(1 for r in rs if r.get("email")), "valid": valid, "usd": round(usd, 4),
                    "usd_per_valid": round(usd / valid, 4) if valid else None})
    return out


def table(rows: list[dict]) -> str:
    lines = ["route  domains found emails valid  usd     usd/valid"]
    for s in summary(rows):
        lines.append(f"{s['route']:<6} {s['domains']:>7} {s['found']:>5} {s['emails']:>6} {s['valid']:>5}  {s['usd']:<7.4f} "
                     f"{'-' if s['usd_per_valid'] is None else f'{s['usd_per_valid']:.4f}'}")
    return "\n".join(lines)
