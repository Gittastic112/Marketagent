// Exercise only an isolated, signed-in local installation. Never export HTML or cookies.
import { chromium } from "@playwright/test";
import { createHash, randomUUID } from "node:crypto";
import assert from "node:assert/strict";
const origin = "http://127.0.0.1:3000";
const warm = Number(process.argv[2] ?? 30);
const cold = Number(process.argv[3] ?? 5);
const width = Number(process.argv[4] ?? 1440);
const launch = () => chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
let browser;
let phase = "login";
try {
  browser = await launch();
  const options = { baseURL: origin, viewport: { width, height: 900 } };
  const login = await browser.newPage(options);
  await login.goto("/auth/signin");
  await login.getByLabel("Username").fill(process.env.LOCAL_AUTH_USERNAME);
  await login.getByLabel("Password").fill(process.env.LOCAL_AUTH_PASSWORD);
  await login.getByRole("button", {name: "Sign in", exact: true}).click();
  await login.waitForURL(origin+"/");
  options.storageState = await login.context().storageState();
  async function read(path) {
    const response = await login.request.get("/api/backend"+path);
    assert.equal(response.status(), 200);
    return (await response.json()).data;
  }
  phase = "setup";
  const issuers = await read("/companies/choices");
  const issuer = issuers.find(item => item.ticker === "AAPL");
  const root = "/companies/" + issuer.id;
  const [model] = await read(root + "/valuation-model-summaries");
  const routes = [
    ["financials", root+"/fundamentals", "#financial-candidate-review tr[id^=candidate-] button:enabled"],
    ["valuation", root+"/valuation/"+model.id, ".model-details summary"],
  ];
  async function trial(page, [name,path,selector], mode) {
    phase = name;
    const id = randomUUID();
    const result = await page.goto(path, { waitUntil: "commit" });
    assert.equal(result.status(), 200);
    try {
      await page.locator("main:visible").locator(selector).filter({visible:true}).first().waitFor({state:"visible"});
    } catch (error) {
      const unavailable = await page.getByRole("main").getByText(/failed|unavailable|could not be loaded/i).count();
      console.log(JSON.stringify({id,name,width,mode,state:unavailable ? "unavailable" : "loading-timeout"}));
      throw error;
    }
    const usable = await page.evaluate(() => performance.now());
    await page.waitForLoadState("load");
    const main = page.getByRole("main");
    if (name === "valuation") {
      await main.getByRole("region", {name:"Financial impact"}).waitFor();
      await main.getByRole("region", {name:"Selected valuation result"}).waitFor();
      await main.locator(selector).click();
      await main.locator(".model-details[open]").waitFor();
    } else {
      await main.getByRole("button",{name:/source matches/i}).first().waitFor();
    }
    assert.equal(await main.getByText(/fetch failed|could not be loaded|workspace unavailable/i).count(), 0);
    const data = await page.evaluate(() => {
      const [n] = performance.getEntriesByType("navigation");
      return {http: n.responseEnd - n.startTime, first: n.responseStart, bytes: n.decodedBodySize,
        ready: performance.now(), overflow: document.documentElement.scrollWidth > innerWidth+1};
    });
    console.log(JSON.stringify({id,name,width,mode,state:"ready",usable,...data}));
  }
  if (process.argv[5] === "compare") {
    const today = new Intl.DateTimeFormat("en-CA", {timeZone:"America/New_York"}).format(new Date());
    const cases = ["AAPL","AAPL","AAPL","GOOGL","META","NVDA"].map(symbol => [symbol,today,"available_by_date"]);
    cases.push(["AAPL","2024-09-30","available_by_date"], ["AAPL",today,"latest_recorded"], ["AAPL","2000-01-01","available_by_date"]);
    const digest = body => createHash("sha256").update(JSON.stringify(body)).digest("hex");
    for (const [symbol,day,knowledge] of cases) {
      phase = "compare dated inputs";
      const {id} = issuers.find(item => item.ticker === symbol);
      const data = await read(`/companies/${id}/dated-inputs?valuation_date=${day}&knowledge=${knowledge}`);
      assert.equal(data.valuation_date,day);
      assert.equal(data.knowledge,knowledge);
      console.log(JSON.stringify({symbol,day,knowledge,digest:digest(data)}));
    }
    for (let i=0; i<3; i++) {
      phase = "compare impact";
      const data = await read(`/valuation-models/${model.id}/financial-impact`);
      assert.equal(data.status,"held");
      assert.match(data.notes.join(" "), /cash/i);
      assert.equal(data.proposed,null);
      console.log(JSON.stringify({status:data.status,day:data.as_of,digest:digest(data)}));
    }
  } else if (process.argv[5] === "journey") {
    await journey(login);
  } else {
    for (let i=0; i<cold; i++) for (const route of routes) {
      await browser.close();
      browser = await launch();
      await trial(await browser.newPage(options), route, "cold-browser");
    }
    const page = await browser.newPage(options);
    for (let i=0; i<=warm; i++) for(const route of (i%2?[...routes].reverse():routes)) {
      await trial(page,route,i?"warm":"warmup");
    }
  }
  async function journey(page) {
    const main = page.getByRole("main");
    const candidates = await read("/api" + root + "/financial-statements/extracted");
    const expected = await read(root + "/source-facts");
    let historyReads = 0;
    page.on("request", r => { if (r.url().includes("/source-facts/history")) historyReads++; });
    page.setDefaultTimeout(7000);
    phase = "open";
    await page.goto(routes[0][1]);
    const panel = main.locator("#financial-candidate-review");
    await panel.getByRole("button", {name: /source matches/i}).first().waitFor();
    assert.equal(historyReads, 0);
    await panel.getByLabel("Review group").selectOption("all");
    const ids = [];
    let pages = 0;
    while (true) {
      const rows = panel.locator("tr[id^=candidate-]");
      await rows.first().waitFor({state:"visible"});
      ids.push(...await rows.evaluateAll(rs => rs.map(r => Number(r.id.slice(10)))));
      const next = panel.getByRole("button", {name: "Next candidates"});
      if (!await next.isEnabled()) break;
      phase = "keyboard";
      await next.focus();
      await page.keyboard.press("Enter");
      await page.waitForFunction(() => document.activeElement?.id.startsWith("candidate-"));
      assert.ok(++pages < 100);
    }
    assert.deepEqual(ids, candidates.map(row => row.id));
    phase = "deep-link";
    const hash = "#candidate-" + ids.at(-1);
    await page.goto(routes[0][1]+hash);
    const target = main.locator(hash);
    await target.waitFor();
    phase = "source";
    await target.getByRole("link", {name: "Open evidence"}).click();
    await page.waitForURL(/\/documents\//);
    await main.waitFor();
    phase = "back";
    await page.goBack();
    await target.waitFor();
    await page.waitForFunction(selector => {
      const b = document.querySelector(selector)?.getBoundingClientRect();
      return b && b.top < innerHeight && b.bottom > 0;
    }, hash);
    phase = "history";
    const history = main.getByRole("region", {name: "Reviewed financial history", exact: true});
    await history.getByRole("button", {name: "Show reviewed history"}).click();
    let count = 0;
    while (true) {
      const received = await page.waitForFunction(() => {
        const text = document.querySelector("#reviewed-facts [role=status]")?.textContent;
        return text?.match(/Page (\d+) · (\d+) of (\d+)/)?.slice(1).map(Number);
      });
      const [n, size, total] = await received.jsonValue();
      assert.equal(total, expected.length);
      const links = history.getByRole("link", {name: "Open evidence",includeHidden: true});
      assert.equal(await links.count(), size);
      count += size;
      if (count >= total) break;
      assert.ok(n < 100);
      await history.getByRole("button", {name: "Next records"}).click();
      await history.getByText("Page " + (n+1) + " ·", {exact: false}).waitFor();
    }
    assert.equal(count, expected.length);
    phase = "dated";
    const start = performance.now();
    const detail = main.locator("#dated-inputs").getByRole("link", {name: /Inspect .*source revision/}).first();
    await detail.click();
    await main.getByRole("link", {name:"Open exact source evidence"}).first().waitFor();
    const expandedMs = performance.now()-start;
    phase = "hold";
    await page.goto(routes[1][1]);
    const impact = main.getByRole("region", {name:"Financial impact"});
    await impact.waitFor();
    assert.match(await impact.innerText(),/cash/i);
    assert.doesNotMatch(await impact.innerText(),/Estimate per share/);
    console.log(JSON.stringify({width, rows:ids.length, history:count, historyReads, expandedMs, cashHeld:true}));
  }
} catch (e) {
  console.error("Benchmark stopped",phase,e.name,e.stack?.split("\n").find(line=>line.includes("research-latency.mjs:"))?.trim());
  process.exitCode=1;
} finally {
  await browser?.close();
}
