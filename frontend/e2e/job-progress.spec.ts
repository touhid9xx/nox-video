import { expect, test } from "@playwright/test";

const JOB_ID = "33333333-3333-4333-8333-333333333333";
const CORS = { "access-control-allow-origin": "*" };

const JOB = {
  id: JOB_ID,
  video_id: "11111111-1111-4111-8111-111111111111",
  model_name: "real_esrgan",
  config_json: { tile: 256, fp16: true },
  config_hash: "abc123",
  status: "running",
  progress: 0.1,
  enqueued_at: "2026-12-09T10:00:00Z",
  started_at: "2026-12-09T10:00:01Z",
  completed_at: null,
  output_video_id: null,
  error_message: null,
  vram_peak_mb: null,
  latency_seconds: null,
  version: 2,
};

const SSE_BODY = [
  `event: status\ndata: ${JSON.stringify({ event: "status", job_id: JOB_ID, status: "running", progress: 0.1 })}\n\n`,
  `event: progress\ndata: ${JSON.stringify({ event: "progress", job_id: JOB_ID, status: "running", progress: 0.6 })}\n\n`,
  `event: done\ndata: ${JSON.stringify({ event: "done", job_id: JOB_ID, status: "completed", progress: 1.0, vram_peak_mb: 0 })}\n\n`,
].join("");

test.beforeEach(async ({ context }) => {
  await context.addCookies([{ name: "vsr_session", value: "1", url: "http://localhost:3000" }]);
});

test("job progress streams from running to completed", async ({ page }) => {
  await page.route(new RegExp(`/api/v1/jobs/${JOB_ID}$`), async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify(JOB),
    });
  });
  await page.route(new RegExp(`/api/v1/stream/jobs/${JOB_ID}$`), async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "text/event-stream", "cache-control": "no-cache", ...CORS },
      body: SSE_BODY,
    });
  });

  await page.goto(`/dashboard/jobs/${JOB_ID}`);

  await expect(page.getByTestId("job-progress")).toBeVisible();
  await expect(page.getByTestId("job-progress-ring")).toBeVisible();
  await expect(page.getByTestId("job-status-chip")).toHaveText(/completed/i);
  await expect(page.getByTestId("job-progress-value")).toHaveText("100%");
  await expect(page.getByTestId("job-stream-indicator")).toBeVisible();

  // The log tail proves the intermediate 60% event was consumed, not only the final one.
  await expect(page.getByTestId("job-log-tail")).toContainText("progress");
  await expect(page.getByTestId("job-log-tail")).toContainText("60%");
});
