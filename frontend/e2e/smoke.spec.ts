import { expect, test } from "@playwright/test";

test("hero page renders with theme toggle", async ({ page }) => {
  const response = await page.goto("/");
  expect(response?.status()).toBe(200);

  await expect(page.getByTestId("hero")).toBeVisible();
  await expect(page.getByTestId("theme-toggle")).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("super-resolution");
});

test("theme toggle switches the app to dark mode", async ({ page }) => {
  await page.goto("/");

  await page.getByTestId("theme-toggle").click();
  await page.getByRole("menuitem", { name: "Dark" }).click();

  await expect(page.locator("html")).toHaveClass(/dark/);
});
