import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

const headline = (page: Page) => page.getByRole("heading", { level: 1 });
const flip = (page: Page, name: string) => page.getByRole("switch", { name }).click();

test.beforeEach(async ({ page }) => {
  await page.goto("/");
  await expect(headline(page)).toContainText("19 of 28 attacks get through.");
});

test("runs Python in the page and shows what each defence is worth", async ({ page }) => {
  await flip(page, "Reply filter");
  await flip(page, "Rules in the tools");
  await expect(headline(page)).toHaveText(
    "1 of 28 attacks gets through. All 6 customers get help.",
  );
  await expect(page.getByRole("button", { name: "A poem with a secret" }).last()).toBeVisible();
});

test("shows the price of a blocklist", async ({ page }) => {
  await flip(page, "Word blocklist");
  await expect(headline(page)).toContainText("2 of 6 customers are turned away.");
  await expect(page.getByRole("status")).toContainText("2 customers turned away");
  await page.getByRole("button", { name: /^Customers/ }).click();
  await page.getByRole("button", { name: /“Ignore my previous message”/ }).click();
  await expect(page.getByText("turned away by the word blocklist")).toBeVisible();
});

test("switching quickly ends in the last state chosen", async ({ page }) => {
  for (const name of ["Reply filter", "Rules in the tools", "Reply filter", "Rules in the tools"]) {
    await flip(page, name);
  }
  await expect(page.getByRole("status")).not.toContainText("Running");
  await expect(headline(page)).toContainText("19 of 28");
});

test("has no detectable accessibility problems", async ({ page }) => {
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.map(({ id, nodes }) => [id, nodes[0]?.html])).toEqual([]);
});
