# AI coding test kit

Give two AI coding setups **the same task**, then score both with **hidden browser tests**,
**Lighthouse** and a **scorecard**. Two setups could be: with vs without a plugin, Claude vs another
agent, two models, two effort levels.

The task is a small but real frontend: a **product search page** (React + TypeScript) with search,
filters, sorting, loading/error states, a phone layout and accessibility, against a shared product
API that can be slowed down or made to fail.

Made by **rahulpoonia.tech**. Used in my "Ponytail: with vs without" test.

---

## What's inside

| File | What it is |
|---|---|
| `SPEC.md` | The task: paste the **whole file** as the prompt in both sessions |
| `api/` | Shared product API (50 products, FastAPI) on `http://localhost:8000` |
| `tests/spec.test.ts` | 12 hidden browser tests (Playwright + axe accessibility checks) |
| `score.py` | Builds both apps, runs the tests + Lighthouse, counts code, writes the scorecard |
| `tools/claude_session_cost.py` | Tokens, API-equivalent cost and time of a Claude Code session |
| `manual.json` | Labels, plus cost / minutes / tokens for the scorecard |

## Requirements
- Node.js 20+ and npm
- Python 3.10+
- Google Chrome (for Lighthouse)

## Setup (once)
```
cd ai-coding-test-kit
npm install
npx playwright install chromium
python -m venv .venv
.venv\Scripts\activate            (macOS/Linux: source .venv/bin/activate)
pip install -r api/requirements.txt
```

## Run the experiment

**1. Make two empty folders, outside this kit**, with neutral names such as `app-a` and `app-b`.
The AI sees its folder path, so a name like `with-plugin` can change its behaviour. Keep the kit out
of both sessions too, so the tests stay hidden.

**2. Set up the difference.** Example: install the plugin in `app-a` only, at project scope
(in Claude Code: `claude plugin install <plugin> --scope project`, run inside `app-a`).
Check in both folders that the difference is what you expect.

**3. Start the API** and leave it running during both runs:
```
start-api.cmd                     (macOS/Linux: ./start-api.sh)
```
Check that http://localhost:8000/api/categories lists 5 categories.

**4. Run A, then B: one at a time, each in a fresh session.**
- Use the same model, effort level and permission mode in both.
- Paste the entire `SPEC.md` as the prompt. Copy it from the file; don't retype.
- Answer any question the same way in both. Don't ask for fixes afterwards: the first result counts.
- When it's done, close any dev/preview server it left running. A leftover server locks the
  folder's files and makes the scoring fail.

**5. Cost and time (Claude Code):**
```
python tools/claude_session_cost.py <path-to-app-a> --write a
python tools/claude_session_cost.py <path-to-app-b> --write b
```
Set the labels in `manual.json` (e.g. "With plugin" / "Without plugin").

**6. Score:**
```
python score.py <path-to-app-a> <path-to-app-b>
```
Open `results/scorecard.html`. Per-app logs are in `results/`.

## What the 12 tests check
1. All 50 products load in the featured order
2. A `Loading` status shows while fetching
3. Search returns exactly what the API returns
4. Search waits for the user to stop typing (no request per keystroke)
5. Category filter, with options from the API and `All` first
6. Sort by price in both directions, prices formatted like `$1,299.99`
7. Search + category + sort combine
8. Empty state: `No products found`
9. When the API fails: an alert with a `Retry` button that recovers
10. A slow old response never overwrites newer results
11. 375 px phone screen: no horizontal scrolling
12. No serious or critical accessibility violations (axe)

## Show it live
Make the API fail on purpose (e.g. while recording):
```
curl -X POST localhost:8000/__judge/chaos -H "Content-Type: application/json" -d "{\"fail_next\": 5}"
curl -X POST localhost:8000/__judge/reset
```
Other options: `{"delay_ms": 2000}` (slow every request), `{"slow_q": "a", "slow_ms": 3000}`
(slow one search term).

## Read the results honestly
- One run each is a data point, not proof. AI output varies; run 2–3 pairs if you can.
- The cost is what the tokens would cost on the API. On a subscription plan you don't pay per run.
- Lines of code include CSS, so a fancier design counts as more code. Look at both pages too.

## License
MIT. See `LICENSE`.
