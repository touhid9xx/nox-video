import { expect, test } from "@playwright/test";

const CORS = { "access-control-allow-origin": "*" };
const VIDEO_ID = "11111111-1111-4111-8111-111111111111";

const VIDEO = {
  id: VIDEO_ID,
  owner_id: "22222222-2222-4222-8222-222222222222",
  filename: "drone-coast-360p.mp4",
  sha256: "a".repeat(64),
  size_bytes: 18_400_000,
  duration_seconds: 12.4,
  width: 640,
  height: 360,
  fps: 30,
  codec: "h264",
  ext: "mp4",
  status: "probed",
  created_at: "2026-12-08T10:15:00Z",
  updated_at: "2026-12-08T10:16:00Z",
};

const EXPIRED_ENVELOPE = {
  error: {
    code: "unauthenticated",
    message: "Invalid or expired access token",
    request_id: "req-1",
  },
};

test.beforeEach(async ({ context }) => {
  await context.addCookies([{ name: "vsr_session", value: "1", url: "http://localhost:3000" }]);
});

test("a 401 refreshes the token once and retries the request", async ({ page }) => {
  // Seed the persisted auth store (same shape as zustand persist writes).
  await page.addInitScript(() => {
    localStorage.setItem(
      "vsr-auth",
      JSON.stringify({
        state: {
          accessToken: "expired-token",
          refreshToken: "refresh-1",
          user: {
            id: "99999999-9999-4999-8999-999999999999",
            email: "refresh@example.com",
            role: "operator",
            is_active: true,
            created_at: "2026-12-09T00:00:00Z",
          },
        },
        version: 0,
      }),
    );
  });

  let videoCalls = 0;
  let firstAuthorization = "";
  let retriedAuthorization = "";
  await page.route(new RegExp(`/api/v1/videos/${VIDEO_ID}$`), async (route) => {
    videoCalls += 1;
    if (videoCalls === 1) {
      firstAuthorization = route.request().headers()["authorization"] ?? "";
      await route.fulfill({
        status: 401,
        headers: { "content-type": "application/json", ...CORS },
        body: JSON.stringify(EXPIRED_ENVELOPE),
      });
      return;
    }
    retriedAuthorization = route.request().headers()["authorization"] ?? "";
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify(VIDEO),
    });
  });

  let refreshCalls = 0;
  await page.route(/\/api\/v1\/auth\/refresh$/, async (route) => {
    refreshCalls += 1;
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify({
        access_token: "refreshed-token",
        refresh_token: "refresh-2",
        token_type: "bearer",
      }),
    });
  });

  await page.route(/\/api\/v1\/jobs\?video_id=.*$/, async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify([]),
    });
  });
  await page.route(/\/api\/v1\/videos\/[0-9a-f-]+\/content$/, async (route) => {
    await route.abort();
  });

  await page.goto(`/dashboard/videos/${VIDEO_ID}`);

  await expect(page.getByTestId("video-detail")).toBeVisible();
  expect(firstAuthorization).toBe("Bearer expired-token");
  expect(refreshCalls).toBe(1);
  expect(videoCalls).toBe(2);
  expect(retriedAuthorization).toBe("Bearer refreshed-token");
});
