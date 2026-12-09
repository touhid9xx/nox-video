import { expect, test } from "@playwright/test";

const CORS = { "access-control-allow-origin": "*" };

const VIDEO = {
  id: "11111111-1111-4111-8111-111111111111",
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

const SIX_VIDEOS = Array.from({ length: 6 }, (_, index) => ({
  ...VIDEO,
  id: `11111111-1111-4111-8111-1111111111${String(index).padStart(2, "0")}`,
  filename: `clip-${index}.mp4`,
}));

test.beforeEach(async ({ context }) => {
  await context.addCookies([{ name: "vsr_session", value: "1", url: "http://localhost:3000" }]);
});

test("video list renders API rows, paginates and filters to empty", async ({ page }) => {
  await page.route(/\/api\/v1\/videos(\?.*)?$/, async (route) => {
    const url = new URL(route.request().url());
    const offset = Number(url.searchParams.get("offset") ?? "0");
    const status = url.searchParams.get("status");
    const filtered = status ? SIX_VIDEOS.filter((video) => video.status === status) : SIX_VIDEOS;
    const items = filtered.slice(offset, offset + 5);
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify({ items, total: filtered.length, limit: 5, offset }),
    });
  });

  await page.goto("/dashboard/videos");
  await expect(page.getByTestId("videos-table")).toBeVisible();
  await expect(page.getByTestId("videos-row")).toHaveCount(5);

  await page.getByTestId("videos-next").click();
  await expect(page.getByTestId("videos-row")).toHaveCount(1);

  await page.getByTestId("videos-status-filter").selectOption("deleted");
  await expect(page.getByTestId("videos-empty")).toBeVisible();
  await expect(page.getByTestId("videos-table")).toHaveCount(0);
});

test("video detail shows the skeleton then the metadata", async ({ page }) => {
  await page.route(/\/api\/v1\/videos\/[0-9a-f-]+$/, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 800));
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify(VIDEO),
    });
  });

  await page.goto(`/dashboard/videos/${VIDEO.id}`);
  await expect(page.getByTestId("video-detail-skeleton")).toBeVisible();
  await expect(page.getByTestId("video-detail")).toBeVisible();
  await expect(page.getByTestId("video-detail")).toContainText(VIDEO.filename);
});
