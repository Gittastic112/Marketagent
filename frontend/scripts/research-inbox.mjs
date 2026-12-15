// Exercise only an isolated, signed-in local installation. Never export HTML or cookies.
import { chromium } from "@playwright/test";
import assert from "node:assert/strict";
const origin = "http://127.0.0.1:3000";
const width = Number(process.argv[2] ?? 1440);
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
  for (const [view, ordinal] of [["decisions",0], ["records",1]]) {
    const page = await browser.newPage(options);
    page.setDefaultTimeout(15000);
    const visits = [];
    const actions = new Set();
    let misses = 0;
    page.on("framenavigated", frame => {
      if (frame === page.mainFrame()) visits.push(new URL(frame.url()).pathname);
    });
    phase = "inbox";
    const start = performance.now();
    await page.goto("/?review_state=needs_review&review_view=" + view);
    const queue = page.locator("#research-review-queue");
    await queue.locator(".review-queue-list").waitFor();
    assert.match(await queue.locator(".review-queue-count").innerText(),
      view === "decisions" ? /43 decisions · 296 records/ : /296 matching records/);
    assert.equal(await queue.evaluate(el => el.scrollWidth > el.clientWidth+1), false);
    for (const kind of ["conflict","thesis","alert"]) {
      if (!await queue.locator('[data-kind="'+kind+'"]').count()) misses++;
    }
    assert.equal(misses, 0);
    const row = queue.locator('[data-kind="conflict"]').nth(ordinal);
    const id = await row.getAttribute("id");
    phase = "reason";
    await row.locator(".inbox-explanation summary").click();
    actions.add("explain");
    const inspect = row.getByRole("link", {name:"Inspect financial candidates"});
    const hash = "#" + (await inspect.getAttribute("href")).split("#")[1];
    await inspect.click();
    actions.add("inspect");
    phase = "open source";
    await page.locator(hash).getByRole("link",{name:"Open evidence"}).click();
    actions.add("source");
    await page.waitForURL(/\/documents\//);
    await page.getByText("Source text and basis:", {exact:true}).waitFor();
    assert.equal(new URL(page.url()).searchParams.get("candidate_id"), hash.slice(11));
    const sourceMs = Math.round(performance.now()-start);
    assert.ok(sourceMs < 60000);
    phase = "return";
    await page.goBack();
    await page.locator(hash).waitFor();
    actions.add("back");
    await page.getByRole("link",{name:"Return to review"}).click();
    actions.add("return");
    await queue.locator("#"+id).waitFor();
    assert.equal(new URL(page.url()).searchParams.get("review_view"),view);
    const result = {width, view, sourceMs, elapsedMs: Math.round(performance.now()-start),
      distinctActions: actions.size, repeatedPaths: visits.length - new Set(visits).size, hiddenCategories:misses};
    console.log(JSON.stringify(result));
    if (view === "decisions") {
      phase = "matched batches";
      const prepared = performance.now();
      await queue.getByText(/Review source matches by company.+257 records/).filter({visible:true}).click();
      const buttons = queue.getByRole("button", {name:/Preview \d+ matches for /});
      assert.equal(await buttons.count(),4);
      for (const ticker of ["AAPL","GOOGL","META","NVDA"]) {
        await queue.getByRole("button",{name:new RegExp("matches for "+ticker+"$")}).click();
        const preview = queue.getByRole("region",{name:ticker+" review preview"});
        await preview.waitFor();
        if (ticker === "AAPL") {
          assert.match(await preview.innerText(),/Move 71 from Needs review/);
          assert.match(await preview.innerText(),/11 conflict/);
          assert.match(await preview.innerText(),/24 amendment/);
        }
        assert.equal(await preview.getByRole("link").count(),3);
        await preview.getByRole("button",{name:"Cancel"}).click();
      }
      console.log(JSON.stringify({preparedMs:Math.round(performance.now()-prepared),batches:4,matched:257}));
    }
    await page.close();
  }
} catch (e) {
  console.error("Benchmark stopped",phase,e.name,e.stack?.split("\n").find(line=>line.includes("research-inbox.mjs:"))?.trim());
  process.exitCode=1;
} finally {
  await browser?.close();
}
