import { expect, test } from "@playwright/test";
import { backendData, createCompany, signIn } from "./helpers";

test("named research lists retain ordered memberships, recover a draft and reject a stale overwrite", async ({page}, testInfo) => {
  await signIn(page);
  const unique = Date.now().toString().slice(-8);
  const names = ["Mock Data first list company", "Mock Data second list company"];
  const companies = [];
  for (let index = 0; index < 2; index++) {
    const ticker = "L" + index + unique;
    companies.push(await createCompany(page, {ticker, name: names[index], market: "US", primary_exchange: "XNAS", local_symbol: ticker}));
  }
  const name = "Mock Data ordered " + unique;
  await page.goto("/companies");
  const section = page.locator("section").filter({has: page.getByRole("heading", {name: "Research lists", exact: true})});
  await section.getByRole("button", {name: "New research list"}).click();
  await section.getByLabel("List name", {exact: true}).fill(name);
  for (const company of companies) {
    await section.getByRole("combobox", {name: /Add a company/}).selectOption(String(company.id));
    await section.getByRole("button", {name: "Add to list", exact: true}).click();
  }
  await section.getByRole("button", {name: new RegExp("Move .*" + names[1] + ".* up")}).click();
  await section.getByRole("button", {name: "Save list", exact: true}).click();
  await expect(section.getByText("List saved.", {exact: true})).toBeVisible();
  await page.reload();
  await section.getByRole("button", {name, exact: true}).click();
  const ordered = section.getByRole("list", {name: "Ordered list members"});
  await expect(ordered.getByRole("link").first()).toHaveAttribute("href", "/companies/" + companies[1].id);
  await section.getByLabel("List name", {exact: true}).fill(name + " pending");
  await ordered.getByRole("link").first().click();
  await expect(page).toHaveURL("/companies/" + companies[1].id);
  await page.goto("/companies");
  await expect(section.getByLabel("List name", {exact: true})).toHaveValue(name + " pending");
  const pageData = await backendData<{items: {id: number; name: string; version: number}[]}>(page, "/api/research-lists?limit=100");
  const original = pageData.items.find(row => row.name === name)!;
  const revised = name + " saved elsewhere";
  await backendData(page, "/api/research-lists/" + original.id, {
    method: "PUT", data: {name: revised, company_ids: [companies[0].id], expected_version: original.version},
  });
  await section.getByRole("button", {name: "Save list", exact: true}).click();
  await expect(section.getByRole("alert")).toContainText("saved list changed");
  await expect(section.getByLabel("List name", {exact: true})).toHaveValue(name + " pending");
  await section.getByRole("button", {name: "Discard edits and reload"}).click();
  await expect(section.getByLabel("List name", {exact: true})).toHaveValue(revised);
  await expect(ordered.getByRole("link")).toHaveCount(1);
  await section.getByRole("button", {name: "Archive list", exact: true}).click();
  await section.getByLabel("Show lists").selectOption("archived");
  await section.getByRole("button", {name: revised, exact: true}).click();
  await expect(section.getByLabel("List name", {exact: true})).toBeDisabled();
  await section.getByRole("button", {name: "Restore list", exact: true}).click();
  await section.getByLabel("Show lists").selectOption("active");
  await section.getByRole("button", {name: revised, exact: true}).click();
  await expect(ordered.getByRole("link")).toHaveAttribute("href", "/companies/" + companies[0].id);
  await page.screenshot({path: testInfo.outputPath("restored-ordered-list.png")});
});
