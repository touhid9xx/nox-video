import { expect, test } from "@playwright/test";

const TOKEN_PAIR = {
  access_token: "test-access-token",
  refresh_token: "test-refresh-token",
  token_type: "bearer",
};

const USER = {
  id: "00000000-0000-4000-8000-000000000001",
  email: "operator@example.com",
  role: "operator",
  is_active: true,
  created_at: "2026-12-09T00:00:00Z",
};

test("dashboard redirects to login without a session cookie", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login/);
});

test("login flow redirects to the dashboard shell", async ({ page }) => {
  await page.route("**/api/v1/auth/login", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(TOKEN_PAIR),
    });
  });

  await page.goto("/login");
  await page.getByTestId("login-email").fill("operator@example.com");
  await page.getByTestId("login-password").fill("Sup3r-Secret-Pass!");
  await page.getByTestId("login-submit").click();

  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByTestId("dashboard-shell")).toBeVisible();
  await expect(page.getByTestId("mode-toggle")).toBeVisible();
});

test("login surfaces the backend error message", async ({ page }) => {
  await page.route("**/api/v1/auth/login", async (route) => {
    await route.fulfill({
      status: 401,
      contentType: "application/json",
      body: JSON.stringify({
        error: {
          code: "unauthenticated",
          message: "Invalid email or password",
          request_id: "req-1",
        },
      }),
    });
  });

  await page.goto("/login");
  await page.getByTestId("login-email").fill("operator@example.com");
  await page.getByTestId("login-password").fill("Wrong-Pass-123!");
  await page.getByTestId("login-submit").click();

  await expect(page.getByTestId("login-error")).toHaveText("Invalid email or password");
});

test("register flow redirects to login", async ({ page }) => {
  await page.route("**/api/v1/auth/register", async (route) => {
    await route.fulfill({
      status: 201,
      contentType: "application/json",
      body: JSON.stringify(USER),
    });
  });

  await page.goto("/register");
  await page.getByTestId("register-email").fill("operator@example.com");
  await page.getByTestId("register-password").fill("Sup3r-Secret-Pass!");
  await page.getByTestId("register-submit").click();

  await expect(page).toHaveURL(/\/login/);
});
