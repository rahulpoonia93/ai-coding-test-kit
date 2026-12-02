"""Tokens, API-equivalent cost and working time of a Claude Code session, from its local log.

    python tools/claude_session_cost.py <app-folder> [--write a|b]
    python tools/claude_session_cost.py --session <path-to-session.jsonl>

With an app folder it reads the newest session Claude Code saved for that folder
(~/.claude/projects/<folder-with-dashes>/). --write a|b stores the numbers in manual.json for the scorecard.
Time = from your first message to Claude's last reply. Cost = tokens x the prices below (USD per million
tokens); defaults are Claude Opus 5.5 API prices; pass --prices for another model. On a subscription
plan you don't pay this per run: it is what the same tokens would cost on the API.
"""
import argparse
import datetime as dt
import json
import re
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent


def newest_session(folder: Path) -> Path:
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(folder.resolve()))
    d = Path.home() / ".claude" / "projects" / slug
    logs = sorted(d.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not logs:
        raise SystemExit(f"no Claude Code sessions found in {d}")
    return logs[-1]


def measure(path: Path, prices: dict):
    usage, first_user, last_reply = {}, None, None
    for line in path.open(encoding="utf-8"):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        m = e.get("message") or {}
        c = m.get("content")
        if e.get("type") == "user" and first_user is None and not e.get("isMeta") and isinstance(c, str) \
                and not c.lstrip().startswith(("<command", "<local-command", "<system")):
            first_user = e.get("timestamp")  # your first real message (slash commands are skipped)
        if e.get("type") == "assistant" and isinstance(m, dict) and m.get("usage"):
            usage[m.get("id")] = m["usage"]
            last_reply = e.get("timestamp")
    t = {"input": 0, "output": 0, "cache_write_5m": 0, "cache_write_1h": 0, "cache_read": 0}
    for u in usage.values():
        t["input"] += u.get("input_tokens", 0)
        t["output"] += u.get("output_tokens", 0)
        t["cache_read"] += u.get("cache_read_input_tokens", 0)
        cc = u.get("cache_creation") or {}
        if cc:
            t["cache_write_5m"] += cc.get("ephemeral_5m_input_tokens", 0)
            t["cache_write_1h"] += cc.get("ephemeral_1h_input_tokens", 0)
        else:
            t["cache_write_5m"] += u.get("cache_creation_input_tokens", 0)
    cost = sum(t[k] * prices[k] for k in t) / 1e6
    ts = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    minutes = round((ts(last_reply) - ts(first_user)).total_seconds() / 60, 1) if first_user and last_reply else None
    return t, round(cost, 2), minutes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--session")
    ap.add_argument("--write", choices=["a", "b"])
    ap.add_argument("--prices", nargs=3, type=float, metavar=("INPUT", "OUTPUT", "CACHE_READ"),
                    default=[4.0, 20.0, 0.20], help="USD per million tokens (default: Claude Opus 5.5)")
    a = ap.parse_args()
    if not (a.folder or a.session):
        ap.error("give an app folder or --session")
    inp, out, read = a.prices
    prices = {"input": inp, "output": out, "cache_read": read,
              "cache_write_5m": inp * 1.25, "cache_write_1h": inp * 2}
    path = Path(a.session) if a.session else newest_session(Path(a.folder))
    t, cost, minutes = measure(path, prices)
    tokens = sum(t.values())
    print(f"session: {path}\ntokens:  {tokens:,}  {t}\ncost:    ${cost:.2f} (API-equivalent)\nminutes: {minutes}")
    if a.write:
        f = KIT / "manual.json"
        m = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        m.setdefault(a.write, {}).update({"cost_usd": cost, "minutes": minutes, "tokens": tokens})
        f.write_text(json.dumps(m, indent=2), encoding="utf-8")
        print(f"written to manual.json as '{a.write}'")


if __name__ == "__main__":
    main()
