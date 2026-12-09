"""Thin wrapper over the authenticated `treg` CLI. JSON on stdout, charge on stderr."""
import json
import re
import subprocess

_CHARGE = re.compile(r"charged \$([0-9.]+)")


class TregError(RuntimeError):
    pass


def call(tool: str, params: dict | None = None, body: dict | None = None,
         headers: dict | None = None) -> tuple[dict, float]:
    """GET with params, or POST with a JSON body. Returns (json, usd charged)."""
    argv = ["treg", "call", tool]
    for k, v in (params or {}).items():
        argv += ["-p", f"{k}={v}"]
    if body is not None:
        argv += ["--data", json.dumps(body)]
    for k, v in (headers or {}).items():
        argv += ["-H", f"{k}: {v}"]
    r = subprocess.run(argv, capture_output=True, text=True)
    if r.returncode != 0 and "Timeout" in r.stderr:
        r = subprocess.run(argv, capture_output=True, text=True)  # one retry; the CLI read timed out
    if r.returncode != 0:
        raise TregError(r.stderr.strip()[-500:] or r.stdout.strip()[-500:])
    m = _CHARGE.search(r.stderr)
    data = json.loads(r.stdout)
    if isinstance(data, dict) and data.get("error"):  # provider 4xx arrives with rc 0
        raise TregError(f"{tool}: {data['error']}")
    return data, float(m.group(1)) if m else 0.0
