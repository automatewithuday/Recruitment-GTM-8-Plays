"""Sonnet through `claude -p`, batches of 5 to amortise the CLI start-up. Every
function degrades to empty results on a failure so a run never dies on the LLM."""
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import log

PROMPTS = Path(__file__).parent / "prompts"
BATCH = 5
MODEL = "sonnet"  # the only model these steps run; no Haiku


def ask(prompt: str) -> str:
    r = subprocess.run(["claude", "-p", "--model", MODEL, "--output-format", "text", "--tools", ""],  # no tools: it reads untrusted post text inside this repo
                       input=prompt, capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        raise RuntimeError(f"claude -p failed: {r.stderr.strip()[:300]}")
    return r.stdout


def extract_json(text: str):
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else {}


def _batched(items: list, prompt_file: str, fn=None, workers: int = 4) -> list[dict]:
    """Run prompt_file over items in batches; returns one dict per item ({} on failure)."""
    fn = fn or ask  # resolved at call time so a test can swap `ask`
    head = (PROMPTS / prompt_file).read_text()
    batches = [items[i:i + BATCH] for i in range(0, len(items), BATCH)]

    def one(batch):
        payload = {str(i): it for i, it in enumerate(batch, 1)}
        try:
            out = extract_json(fn(f"{head}\n\nITEMS:\n{json.dumps(payload, ensure_ascii=False)}"))
        except Exception as e:  # the run goes on with empty results; the log keeps the reason
            log.event("error", tool=f"claude -p {MODEL}", prompt=prompt_file, items=len(batch), error=str(e)[:300])
            return [{} for _ in batch]
        return [out.get(str(i)) if isinstance(out.get(str(i)), dict) else {} for i in range(1, len(batch) + 1)]

    res: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for got in ex.map(one, batches):
            res += got
    return res


def skills(descriptions: list[str], roles: list[str] | None = None, fn=None) -> list[str]:
    """One skill per description; `roles` are the posted titles Sonnet must not restate. '' when Sonnet failed."""
    roles = roles or [""] * len(descriptions)
    return [str(o.get("skill") or "") for o in _batched([{"role": r, "description": d[:6000]} for d, r in zip(descriptions, roles)], "skill.md", fn)]


def score(people: list[dict], cfg: dict, fn=None) -> list[dict]:
    items = [{**p, "role": cfg["talent_role"], "keywords": cfg["talent_keywords"], "place": cfg["talent_location"]} for p in people]
    out = []
    for o in _batched(items, "score.md", fn):
        try:
            s = int(o.get("score") or 0)
        except (TypeError, ValueError):
            s = 0
        out.append({"score": s, "reason": str(o.get("reason") or ""), "years_in_role": o.get("years_in_role") or ""})
    return out
