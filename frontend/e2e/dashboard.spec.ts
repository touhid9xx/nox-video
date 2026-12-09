import { expect, test } from "@playwright/test";

const CORS = { "access-control-allow-origin": "*" };

const REPORT_ID = "55555555-5555-4555-8555-555555555555";
const JOB_A = "66666666-6666-4666-8666-666666666666";
const JOB_B = "77777777-7777-4777-8777-777777777777";

const KPIS = {
  videos_total: 7,
  jobs_completed: 5,
  avg_latency_seconds: 7.98,
  avg_psnr: 26.06,
  top_model_by_psnr: "edvr",
};

const REPORT = {
  id: REPORT_ID,
  source_video_id: "11111111-1111-4111-8111-111111111111",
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

test("dashboard renders KPI cards, charts and Grafana links", async ({ page }) => {
  await page.route(/\/api\/v1\/dashboard\/kpis$/, async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify(KPIS),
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

  await page.goto("/dashboard");

  await expect(page.getByTestId("dashboard-kpis")).toBeVisible();
  await expect(page.getByTestId("kpi-videos")).toContainText("7");
  await expect(page.getByTestId("kpi-jobs-completed")).toContainText("5");
  await expect(page.getByTestId("kpi-avg-latency")).toContainText("7.98");

  await expect(
    page.getByTestId("dashboard-chart-jobs").locator('svg[role="application"]'),
  ).toBeVisible();
  await expect(
    page.getByTestId("dashboard-chart-vram").locator('svg[role="application"]'),
  ).toBeVisible();

  await expect(page.getByTestId("grafana-link-model-comparison")).toHaveAttribute(
    "href",
    /model-comparison/,
  );
});
