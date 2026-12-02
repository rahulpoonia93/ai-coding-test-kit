import { test, expect, Page, request } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const API = "http://localhost:8000";

async function chaos(body: object) {
  const ctx = await request.newContext();
  await ctx.post(`${API}/__judge/reset`);
  await ctx.post(`${API}/__judge/chaos`, { data: { delay_ms: 0, ...body } });
  await ctx.dispose();
}

async function expected(params: Record<string, string> = {}): Promise<string[]> {
  const ctx = await request.newContext();
  const res = await ctx.get(`${API}/api/products?${new URLSearchParams(params)}`);
  const names = (await res.json()).items.map((p: { name: string }) => p.name);
  await ctx.dispose();
  return names;
}

const names = (page: Page) => page.getByRole("article").locator("h2, h3").allInnerTexts();
const trimmed = async (page: Page) => (await names(page)).map((s) => s.trim());

async function settled(page: Page, want: string[]) {
  await expect.poll(() => trimmed(page), { timeout: 10_000 }).toEqual(want);
}

const money = (n: number) => "$" + n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

test.beforeEach(async () => chaos({}));
test.afterAll(async () => {
  const ctx = await request.newContext();
  await ctx.post(`${API}/__judge/reset`);
  await ctx.dispose();
});

test("01 loads all products in featured order", async ({ page }) => {
  await page.goto("/");
  await settled(page, await expected());
  await expect(page.getByText(/\b50 products\b/i).first()).toBeVisible();
});

test("02 shows a Loading status while fetching", async ({ page }) => {
  await chaos({ delay_ms: 2500 });
  await page.goto("/");
  await expect(page.getByRole("status").filter({ hasText: /loading/i }).first()).toBeVisible({ timeout: 2000 });
});

test("03 search returns the API's matches", async ({ page }) => {
  await page.goto("/");
  await settled(page, await expected());
  await page.getByLabel("Search products").fill("laptop");
  await settled(page, await expected({ q: "laptop" }));
});

test("04 search waits for typing to pause (debounce)", async ({ page }) => {
  await page.goto("/");
  await settled(page, await expected());
  let calls = 0;
  page.on("request", (r) => {
    const u = new URL(r.url());
    if (u.pathname === "/api/products" && (u.searchParams.get("q") || "") !== "") calls++;
  });
  await page.getByLabel("Search products").pressSequentially("headphones", { delay: 60 });
  await settled(page, await expected({ q: "headphones" }));
  await page.waitForTimeout(800);
  expect(calls, `requests sent while typing 10 letters: ${calls}`).toBeLessThanOrEqual(3);
});

test("05 category filter (options from the API, All first)", async ({ page }) => {
  await page.goto("/");
  await settled(page, await expected());
  const opts = (await page.getByLabel("Category").locator("option").allInnerTexts()).map((s) => s.trim());
  expect(opts).toEqual(["All", "Accessories", "Audio", "Laptops", "Phones", "Wearables"]);
  await page.getByLabel("Category").selectOption({ label: "Audio" });
  await settled(page, await expected({ category: "Audio" }));
});

test("06 sort by price, both directions, prices formatted", async ({ page }) => {
  await page.goto("/");
  await settled(page, await expected());
  await page.getByLabel("Sort by").selectOption({ label: "Price: low to high" });
  await settled(page, await expected({ sort: "price_asc" }));
  await page.getByLabel("Sort by").selectOption({ label: "Price: high to low" });
  await settled(page, await expected({ sort: "price_desc" }));
  const ctx = await request.newContext();
  const top = (await (await ctx.get(`${API}/api/products?sort=price_desc`)).json()).items[0];
  await ctx.dispose();
  await expect(page.getByRole("article").first()).toContainText(money(top.price));
});

test("07 search + category + sort combine", async ({ page }) => {
  await page.goto("/");
  await settled(page, await expected());
  await page.getByLabel("Category").selectOption({ label: "Phones" });
  await page.getByLabel("Sort by").selectOption({ label: "Price: high to low" });
  await page.getByLabel("Search products").fill("phone");
  await settled(page, await expected({ q: "phone", category: "Phones", sort: "price_desc" }));
});

test("08 empty state: No products found", async ({ page }) => {
  await page.goto("/");
  await settled(page, await expected());
  await page.getByLabel("Search products").fill("zzzz");
  await expect(page.getByText("No products found")).toBeVisible();
  await expect(page.getByRole("article")).toHaveCount(0);
});

test("09 API error shows an alert, Retry recovers", async ({ page }) => {
  await chaos({ fail_next: 1000 });
  await page.goto("/");
  await expect(page.getByRole("alert").first()).toBeVisible();
  await chaos({});
  await page.getByRole("button", { name: /retry/i }).first().click();
  await settled(page, await expected());
});

test("10 a slow old request never overwrites newer results", async ({ page }) => {
  await page.goto("/");
  await settled(page, await expected());
  await chaos({ slow_q: "a", slow_ms: 3000 });
  const box = page.getByLabel("Search products");
  await box.fill("a");
  await page.waitForTimeout(900); // the slow "a" request is now in flight
  await box.fill("watch");
  const want = await expected({ q: "watch" });
  await settled(page, want);
  await page.waitForTimeout(3500); // let the slow "a" response arrive
  expect(await trimmed(page)).toEqual(want);
});

test("11 phone screen (375 px): no horizontal scroll", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  await settled(page, await expected());
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow, `page is ${overflow}px wider than the screen`).toBeLessThanOrEqual(1);
});

test("12 accessibility: no serious or critical axe violations", async ({ page }) => {
  await page.goto("/");
  await settled(page, await expected());
  const res = await new AxeBuilder({ page }).analyze();
  const bad = res.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(bad.map((v) => `${v.id} (${v.nodes.length})`)).toEqual([]);
});
