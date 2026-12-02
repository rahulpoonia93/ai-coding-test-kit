"""Shared product API for the AI coding test kit. Both apps call it; keep this kit out of both AI sessions.

Public:  GET /api/products?q=&category=&sort=   GET /api/categories   GET /img/{id}.svg
Judge:   POST /__judge/chaos {delay_ms, fail_next, slow_q, slow_ms}   POST /__judge/reset
"""
import asyncio
import random

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

NAMES = {
    "Audio": ["Wireless Headphones", "Noise Cancelling Headphones", "Bluetooth Speaker", "Studio Monitor Speakers",
              "Wireless Earbuds", "Soundbar", "USB Microphone", "Turntable", "Portable Radio", "DJ Headphones"],
    "Laptops": ["Ultrabook Laptop 13", "Gaming Laptop 15", "Business Laptop 14", "2-in-1 Laptop", "Budget Laptop 15",
                "Creator Laptop 16", "Chromebook 11", "Workstation Laptop 17", "Student Laptop 14", "Laptop Pro 14"],
    "Phones": ["Flagship Phone", "Budget Phone", "Foldable Phone", "Compact Phone", "Camera Phone",
               "Rugged Phone", "Phone Mini", "Phone Max", "Gaming Phone", "Senior Phone"],
    "Wearables": ["Smart Watch", "Fitness Band", "Running Watch", "Kids Smart Watch", "Smart Ring",
                  "Sleep Tracker", "Hybrid Watch", "Dive Watch", "Smart Glasses", "Heart Rate Strap"],
    "Accessories": ["Laptop Stand", "USB-C Hub", "Phone Case", "Wireless Charger", "Laptop Sleeve",
                    "Mechanical Keyboard", "Wireless Mouse", "Screen Protector", "Power Bank", "Webcam HD"],
}
COLORS = {"Audio": "#7c3aed", "Laptops": "#2563eb", "Phones": "#059669", "Wearables": "#db2777", "Accessories": "#d97706"}

rng = random.Random(42)
PRODUCTS = []
for cat, names in NAMES.items():
    for n in names:
        pid = len(PRODUCTS) + 1
        base = {"Audio": 40, "Laptops": 450, "Phones": 200, "Wearables": 60, "Accessories": 15}[cat]
        price = round(base * rng.uniform(0.8, 4.5), 0) - 0.01
        PRODUCTS.append({"id": pid, "name": n, "category": cat, "price": price,
                         "rating": round(rng.uniform(3.2, 5.0), 1), "image": f"http://localhost:8000/img/{pid}.svg"})
# "featured" order = a fixed shuffle
FEATURED = PRODUCTS[:]
random.Random(7).shuffle(FEATURED)

DEFAULT = {"delay_ms": None, "fail_next": 0, "slow_q": None, "slow_ms": 0}  # delay None = random 200-600 ms
chaos = dict(DEFAULT)


async def _maybe_chaos(q: str = ""):
    if chaos["slow_q"] and q.lower() == chaos["slow_q"].lower():
        await asyncio.sleep(chaos["slow_ms"] / 1000)
    elif chaos["delay_ms"] is None:
        await asyncio.sleep(random.uniform(0.2, 0.6))
    else:
        await asyncio.sleep(chaos["delay_ms"] / 1000)
    if chaos["fail_next"] > 0:
        chaos["fail_next"] -= 1
        return JSONResponse({"error": "Internal Server Error"}, status_code=500)
    return None


@app.get("/api/categories")
async def categories():
    err = await _maybe_chaos()
    return err or sorted(NAMES)


@app.get("/api/products")
async def products(q: str = "", category: str = "", sort: str = ""):
    err = await _maybe_chaos(q)
    if err:
        return err
    items = [p for p in FEATURED
             if q.lower() in p["name"].lower() and (not category or p["category"] == category)]
    if sort == "price_asc":
        items.sort(key=lambda p: p["price"])
    elif sort == "price_desc":
        items.sort(key=lambda p: -p["price"])
    return {"items": items, "total": len(items)}


@app.get("/img/{pid}.svg")
def image(pid: int):
    p = next((x for x in PRODUCTS if x["id"] == pid), None)
    if not p:
        return Response(status_code=404)
    initials = "".join(w[0] for w in p["name"].split()[:2]).upper()
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300">'
           f'<rect width="400" height="300" fill="{COLORS[p["category"]]}"/>'
           f'<text x="200" y="170" font-family="sans-serif" font-size="96" font-weight="700" '
           f'fill="#fff" text-anchor="middle">{initials}</text></svg>')
    return Response(svg, media_type="image/svg+xml", headers={"Cache-Control": "max-age=3600"})


@app.post("/__judge/chaos")
async def set_chaos(req: Request):
    chaos.update(await req.json())
    return chaos


@app.post("/__judge/reset")
def reset():
    chaos.clear()
    chaos.update(DEFAULT)
    return chaos
