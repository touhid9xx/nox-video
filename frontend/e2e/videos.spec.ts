import { expect, test } from "@playwright/test";

const CORS = { "access-control-allow-origin": "*" };
const VIDEO_ID = "11111111-1111-4111-8111-111111111111";
const JOB_ID = "44444444-4444-4444-8444-444444444444";

function video(status: "uploaded" | "probed") {
  return {
    id: VIDEO_ID,
    owner_id: "22222222-2222-4222-8222-222222222222",
    filename: "clip.mp4",
    sha256: "a".repeat(64),
    size_bytes: 17,
    duration_seconds: 1.0,
    width: status === "probed" ? 320 : 0,
    height: status === "probed" ? 240 : 0,
    fps: status === "probed" ? 12 : 0,
    codec: status === "probed" ? "h264" : "",
    ext: "mp4",
    status,
    created_at: "2026-12-10T10:00:00Z",
    updated_at: "2026-12-10T10:00:01Z",
  };
}

const JOB = {
  id: JOB_ID,
  video_id: VIDEO_ID,
  model_name: "real_esrgan",
  config_json: {},
  config_hash: "abc123",
  status: "queued",
  progress: 0,
  enqueued_at: "2026-12-10T10:00:02Z",
  started_at: null,
  completed_at: null,
  output_video_id: null,
  error_message: null,
  vram_peak_mb: null,
  latency_seconds: null,
  version: 1,
};

const SSE_BODY = [
  `event: status\ndata: ${JSON.stringify({ event: "status", job_id: JOB_ID, status: "running", progress: 0.4 })}\n\n`,
  `event: progress\ndata: ${JSON.stringify({ event: "progress", job_id: JOB_ID, status: "running", progress: 0.8 })}\n\n`,
  `event: done\ndata: ${JSON.stringify({ event: "done", job_id: JOB_ID, status: "completed", progress: 1.0, vram_peak_mb: 0 })}\n\n`,
].join("");

test.beforeEach(async ({ context }) => {
  // The proxy reads this presence cookie (set by the login flow in the real app).
  await context.addCookies([{ name: "vsr_session", value: "1", url: "http://localhost:3000" }]);
});

test("upload form enqueues a job and shows progress until completion", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem(
      "vsr-auth",
      JSON.stringify({
        state: { accessToken: "test-token", refreshToken: "refresh-1", user: null },
        version: 0,
      }),
    );
  });

  await page.route(/\/api\/v1\/videos\/upload$/, async (route) => {
    await route.fulfill({
      status: 201,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify(video("uploaded")),
    });
  });
  await page.route(new RegExp(`/api/v1/videos/${VIDEO_ID}/probe$`), async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify(video("probed")),
    });
  });
  await page.route(/\/api\/v1\/jobs$/, async (route) => {
    await route.fulfill({
      status: 202,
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

  await page.goto("/dashboard/videos/new");
  await expect(page.getByTestId("videos-upload-dropzone")).toBeVisible();

  const submit = page.getByTestId("videos-upload-submit");
  await expect(submit).toBeDisabled();

  await page
    .getByTestId("videos-upload-dropzone")
    .locator('input[type="file"]')
    .setInputFiles({
      name: "clip.mp4",
      mimeType: "video/mp4",
      buffer: Buffer.from("fake-video-bytes"),
    });

  await expect(page.getByTestId("videos-upload-file")).toHaveText("clip.mp4");
  await expect(submit).toBeEnabled();
  await submit.click();

  await expect(page.getByTestId("upload-job-progress")).toBeVisible();
  await expect(page.getByTestId("upload-job-percent")).toContainText("100%");
  await expect(page.getByTestId("upload-job-percent")).toContainText("completed");
});
