import { expect, test } from "@playwright/test";

const CORS = { "access-control-allow-origin": "*" };

const VIDEO_ID = "11111111-1111-4111-8111-111111111111";
const REPORT_ID = "55555555-5555-4555-8555-555555555555";
const JOB_A = "66666666-6666-4666-8666-666666666666";
const JOB_B = "77777777-7777-4777-8777-777777777777";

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

const REPORT = {
  id: REPORT_ID,
  source_video_id: VIDEO_ID,
  job_ids: [JOB_A, JOB_B],
  summary_text: null,
  prompt_version: null,
  llm_model: null,
  temperature: null,
  created_at: "2026-12-09T10:00:00Z",
};

const METRICS = [
  {
    model_name: "real_esrgan",
    job_id: JOB_A,
    status: "completed",
    psnr: 25.02,
    ssim: 0.742,
    vram_peak_mb: 499,
    latency_seconds: 5.37,
  },
  {
    model_name: "edvr",
    job_id: JOB_B,
    status: "completed",
    psnr: 28.81,
    ssim: 0.86,
    vram_peak_mb: 593,
    latency_seconds: 6.9,
  },
];

test.beforeEach(async ({ context }) => {
  await context.addCookies([{ name: "vsr_session", value: "1", url: "http://localhost:3000" }]);
});

test("compare page auto-selects the newest report's source video", async ({ page }) => {
  await page.route(/\/api\/v1\/videos(\?.*)?$/, async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify({ items: [VIDEO], total: 1, limit: 50, offset: 0 }),
    });
  });
  await page.route(/\/api\/v1\/reports(\?.*)?$/, async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify([REPORT]),
    });
  });
  await page.route(/\/api\/v1\/compare\/[0-9a-f-]+\/metrics$/, async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify(METRICS),
    });
  });

  await page.goto("/dashboard/compare");

  await expect(page.getByTestId("compare-video-select")).toHaveValue(VIDEO_ID);
  await expect(
    page.getByTestId("compare-model-chart").locator('svg[role="application"]'),
  ).toBeVisible();
  await expect(page.getByTestId("compare-metrics-table").locator("tbody tr")).toHaveCount(2);
});

test("compare page explains a video without any report instead of loading forever", async ({
  page,
}) => {
  await page.route(/\/api\/v1\/videos(\?.*)?$/, async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify({ items: [VIDEO], total: 1, limit: 50, offset: 0 }),
    });
  });
  await page.route(/\/api\/v1\/reports(\?.*)?$/, async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify([]),
    });
  });

  await page.goto("/dashboard/compare");
  await page.getByTestId("compare-video-select").selectOption(VIDEO_ID);

  await expect(page.getByText(/No comparison report for this video yet/i)).toBeVisible();
});

test("compare dashboard renders the chart and both tables from the API", async ({ page }) => {
  await page.route(/\/api\/v1\/videos(\?.*)?$/, async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify({ items: [VIDEO], total: 1, limit: 50, offset: 0 }),
    });
  });
  await page.route(/\/api\/v1\/reports(\?.*)?$/, async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify([REPORT]),
    });
  });
  await page.route(/\/api\/v1\/compare\/[0-9a-f-]+\/metrics$/, async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify(METRICS),
    });
  });

  await page.goto("/dashboard/compare");
  await expect(page.getByTestId("compare-page")).toBeVisible();

  await page.getByTestId("compare-video-select").selectOption(VIDEO_ID);

  await expect(
    page.getByTestId("compare-model-chart").locator('svg[role="application"]'),
  ).toBeVisible();
  await expect(page.getByTestId("compare-metrics-table").locator("tbody tr")).toHaveCount(2);
  await expect(page.getByTestId("reports-table").locator("tbody tr")).toHaveCount(1);
  await expect(page.getByTestId("compare-metrics-table")).toContainText("edvr");
});
