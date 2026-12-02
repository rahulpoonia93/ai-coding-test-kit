"""Score two app folders built from SPEC.md.

    python score.py <folder-A> <folder-B> [--labels "Label A" "Label B"]

For each folder: npm install + npm run build, serve dist/ (A on :5001, B on :5002), run the hidden
Playwright tests and Lighthouse, count code and bundle size. Writes results/scorecard.html.
Cost / minutes / tokens are read from manual.json if you fill it in (see README).
Starts the product API on :8000 itself if it isn't running (needs: pip install -r api/requirements.txt).
"""
import argparse
import gzip
import html as htmllib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

KIT = Path(__file__).resolve().parent
RESULTS = KIT / "results"
API = "http://localhost:8000"
CODE_EXT = {".ts", ".tsx", ".js", ".jsx", ".css", ".scss", ".html", ".vue", ".svelte"}


def up(url):
    try:
        urllib.request.urlopen(url, timeout=2)
        return True
    except Exception:
        return False


def wait_up(url, secs=30):
    for _ in range(secs * 4):
        if up(url):
            return True
        time.sleep(0.25)
    return False


def post(path, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body or {}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    urllib.request.urlopen(req, timeout=5)


def run(cmd, cwd, env=None, timeout=900):
    p = subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True, env=env,
                       timeout=timeout, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def count_code(app: Path):
    lines = files = 0
    src = app / "src"
    for f in (src.rglob("*") if src.exists() else []):
        if f.is_file() and f.suffix in CODE_EXT:
            files += 1
            lines += sum(1 for l in f.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip())
    pkg = json.loads((app / "package.json").read_text(encoding="utf-8")) if (app / "package.json").exists() else {}
    return lines, files, sorted(pkg.get("dependencies", {}))


def bundle_kb(app: Path):
    total = sum(len(gzip.compress(f.read_bytes())) for f in (app / "dist").rglob("*")
                if f.is_file() and f.suffix in {".js", ".css"})
    return round(total / 1024, 1)


def score(key, app: Path, port: int):
    r = {"key": key, "path": str(app), "build": False, "tests": [], "lh": {}, "notes": []}
    if not (app / "package.json").exists():
        r["notes"].append("no package.json")
        return r
    print(f"\n=== {key}: install + build ({app})")
    run("npm ci --no-audit --no-fund" if (app / "package-lock.json").exists()
        else "npm install --no-audit --no-fund", app)
    code, out = run("npm run build", app)
    (RESULTS / f"{key}-build.log").write_text(out, encoding="utf-8")
    r["build"] = code == 0 and (app / "dist" / "index.html").exists()
    r["loc"], r["files"], r["deps"] = count_code(app)
    if not r["build"]:
        r["notes"].append(f"build failed (see results/{key}-build.log)")
        return r
    r["bundle_kb"] = bundle_kb(app)

    server = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--directory", str(app / "dist")],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_up(f"http://localhost:{port}/")
        print(f"=== {key}: hidden tests")
        report = RESULTS / f"{key}-tests.json"
        env = dict(os.environ, APP_URL=f"http://localhost:{port}", REPORT_FILE=str(report))
        _, out = run("npx playwright test", KIT, env=env)
        (RESULTS / f"{key}-tests.log").write_text(out, encoding="utf-8")
        if report.exists():
            for suite in json.loads(report.read_text(encoding="utf-8")).get("suites", []):
                for s in suite.get("specs", []):
                    res = s["tests"][0]["results"][-1] if s["tests"] and s["tests"][0]["results"] else {}
                    err = re.sub(r"\x1b\[[0-9;]*m", "", (res.get("error") or {}).get("message", ""))
                    r["tests"].append({"title": s["title"], "ok": s.get("ok", False),
                                       "error": err.splitlines()[0][:160] if err else ""})
        print(f"=== {key}: lighthouse")
        post("/__judge/reset")
        post("/__judge/chaos", {"delay_ms": 0})
        lh = RESULTS / f"{key}-lighthouse.json"
        run(f'npx lighthouse http://localhost:{port}/ --output=json --output-path="{lh}" '
            f'--only-categories=performance,accessibility,best-practices --chrome-flags="--headless=new" --quiet', KIT)
        post("/__judge/reset")
        if lh.exists():
            cats = json.loads(lh.read_text(encoding="utf-8"))["categories"]
            r["lh"] = {k: round((v.get("score") or 0) * 100) for k, v in cats.items()}
        else:
            r["notes"].append("lighthouse failed (is Chrome installed?)")
    finally:
        server.terminate()
    return r


def scorecard(a, b, la, lb, manual):
    def row(label, va, vb, better=None, fmt=str):
        ca = cb = ""
        if better and isinstance(va, (int, float)) and isinstance(vb, (int, float)) and va != vb:
            win_a = (va < vb) if better == "low" else (va > vb)
            ca, cb = ("win", "") if win_a else ("", "win")
        show = lambda v: "–" if v is None else fmt(v)
        return f"<tr><td>{label}</td><td class='{ca}'>{show(va)}</td><td class='{cb}'>{show(vb)}</td></tr>"

    passed = lambda r: sum(t["ok"] for t in r["tests"]) if r["tests"] else None
    total = max(len(a["tests"]), len(b["tests"])) or 12
    m = lambda k, key: manual.get(k, {}).get(key)
    rows = "".join([
        row("Hidden tests passed", passed(a), passed(b), "high", lambda v: f"{v} / {total}"),
        row("Lines of code (src)", a.get("loc"), b.get("loc"), "low"),
        row("Source files", a.get("files"), b.get("files"), "low"),
        row("Dependencies", len(a.get("deps", [])), len(b.get("deps", [])), "low"),
        row("Bundle size (gzip KB)", a.get("bundle_kb"), b.get("bundle_kb"), "low"),
        row("Lighthouse performance", a["lh"].get("performance"), b["lh"].get("performance"), "high"),
        row("Lighthouse accessibility", a["lh"].get("accessibility"), b["lh"].get("accessibility"), "high"),
        row("Lighthouse best practices", a["lh"].get("best-practices"), b["lh"].get("best-practices"), "high"),
        row("Cost (USD)", m("a", "cost_usd"), m("b", "cost_usd"), "low", lambda v: f"${v:.2f}"),
        row("Time (minutes)", m("a", "minutes"), m("b", "minutes"), "low"),
        row("Tokens", m("a", "tokens"), m("b", "tokens"), "low", lambda v: f"{v:,}"),
    ])
    by_title = {t["title"]: t for t in b["tests"]}
    titles = [t["title"] for t in a["tests"]] or [t["title"] for t in b["tests"]]
    mark = lambda t: "<td>–</td>" if t is None else (
        f"<td class='{'ok' if t['ok'] else 'bad'}'>{'✓' if t['ok'] else '✗'}</td>")
    a_by = {t["title"]: t for t in a["tests"]}
    tests = "".join(f"<tr><td>{htmllib.escape(t)}</td>{mark(a_by.get(t))}{mark(by_title.get(t))}</tr>" for t in titles)
    la, lb = htmllib.escape(la), htmllib.escape(lb)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Scorecard · AI coding test kit</title><style>
body{{background:#0b0b0c;color:#f4f4f5;font:18px/1.4 system-ui,sans-serif;margin:0;padding:48px;}}
h1{{font-size:44px;margin:0}} .sub{{color:#a1a1aa;font-family:ui-monospace,monospace;margin:6px 0 32px}}
table{{border-collapse:collapse;width:100%;max-width:980px;margin-bottom:40px}}
th,td{{padding:12px 16px;border-bottom:1px solid #27272a;text-align:left}} th{{color:#f59e0b;font-size:20px}}
td:nth-child(n+2),th:nth-child(n+2){{text-align:center;font-variant-numeric:tabular-nums;font-size:22px}}
.win{{color:#f59e0b;font-weight:700}} .ok{{color:#22c55e}} .bad{{color:#ef4444}} h2{{color:#a1a1aa;font-size:20px}}
</style></head><body><h1>Same prompt. Two AI runs.</h1>
<div class="sub">AI coding test kit · rahulpoonia.tech</div>
<table><tr><th></th><th>{la}</th><th>{lb}</th></tr>{rows}</table>
<h2>Hidden tests</h2><table><tr><th></th><th>{la}</th><th>{lb}</th></tr>{tests}</table></body></html>"""


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Score two app folders built from SPEC.md")
    ap.add_argument("folder_a")
    ap.add_argument("folder_b")
    ap.add_argument("--labels", nargs=2, metavar=("A", "B"))
    args = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    manual_f = KIT / "manual.json"
    manual = json.loads(manual_f.read_text(encoding="utf-8")) if manual_f.exists() else {}
    la, lb = args.labels or (manual.get("a", {}).get("label", "A"), manual.get("b", {}).get("label", "B"))

    api_proc = None
    if not up(API + "/api/categories"):
        print("starting the product API on :8000")
        api_proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--port", "8000",
                                     "--log-level", "warning"], cwd=KIT / "api")
        if not wait_up(API + "/api/categories"):
            sys.exit("API did not start. Run: pip install -r api/requirements.txt")
    try:
        a = score("a", Path(args.folder_a).resolve(), 5001)
        b = score("b", Path(args.folder_b).resolve(), 5002)
    finally:
        if api_proc:
            api_proc.terminate()

    (RESULTS / "scores.json").write_text(json.dumps([a, b], indent=2), encoding="utf-8")
    (RESULTS / "scorecard.html").write_text(scorecard(a, b, la, lb, manual), encoding="utf-8")
    for label, r in ((la, a), (lb, b)):
        p = sum(t["ok"] for t in r["tests"])
        print(f"\n{label}: build={'ok' if r['build'] else 'FAILED'}  tests {p}/{len(r['tests'])}  "
              f"loc={r.get('loc')}  bundle={r.get('bundle_kb')}KB  lighthouse={r['lh']}  {'; '.join(r['notes'])}")
        for t in r["tests"]:
            if not t["ok"]:
                print(f"   ✗ {t['title']}: {t['error']}")
    print(f"\nScorecard: {RESULTS / 'scorecard.html'}")


if __name__ == "__main__":
    main()
