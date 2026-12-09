import { expect, test } from "@playwright/test";

const CORS = { "access-control-allow-origin": "*" };

const SOURCE_ID = "11111111-1111-4111-8111-111111111111";
const OUTPUT_ID = "22222222-2222-4222-8222-222222222222";
const OWNER_ID = "33333333-3333-4333-8333-333333333333";
const JOB_ID = "44444444-4444-4444-8444-444444444444";

function video(id: string, filename: string) {
  return {
    id,
    owner_id: OWNER_ID,
    filename,
    sha256: "a".repeat(64),
    size_bytes: 1_048_576,
    duration_seconds: 1.0,
    width: 320,
    height: 240,
    fps: 12,
    codec: "h264",
    ext: "mp4",
    status: "probed",
    created_at: "2026-12-09T10:00:00Z",
    updated_at: "2026-12-09T10:01:00Z",
  };
}

const JOB = {
  id: JOB_ID,
  video_id: SOURCE_ID,
  model_name: "real_esrgan",
  config_json: { tile: 256, fp16: false },
  config_hash: "abc123",
  status: "completed",
  progress: 1,
  enqueued_at: "2026-12-09T10:02:00Z",
  started_at: "2026-12-09T10:02:01Z",
  completed_at: "2026-12-09T10:02:16Z",
  output_video_id: OUTPUT_ID,
  error_message: null,
  vram_peak_mb: 1127,
  latency_seconds: 15.03,
  version: 3,
};

test.beforeEach(async ({ context }) => {
  await context.addCookies([{ name: "vsr_session", value: "1", url: "http://localhost:3000" }]);
});

test("video detail shows both compare players and the metrics panel", async ({ page }) => {
  await page.route(new RegExp(`/api/v1/videos/${SOURCE_ID}$`), async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify(video(SOURCE_ID, "clip.mp4")),
    });
  });
  await page.route(new RegExp(`/api/v1/videos/${OUTPUT_ID}$`), async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify(video(OUTPUT_ID, "clip_x4.mp4")),
    });
  });
  await page.route(new RegExp(`/api/v1/jobs\\?video_id=${SOURCE_ID}$`), async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "content-type": "application/json", ...CORS },
      body: JSON.stringify([JOB]),
    });
  });
  // <video src> requests: no playback needed for the DOM assertions.
  await page.route(/\/api\/v1\/videos\/[0-9a-f-]+\/content$/, async (route) => {
    await route.abort();
  });

  await page.goto(`/dashboard/videos/${SOURCE_ID}`);

  await expect(page.getByTestId("compare-player-original")).toBeVisible();
  await expect(page.getByTestId("compare-player-enhanced")).toBeVisible();
  await expect(page.getByTestId("compare-metrics-panel")).toBeVisible();
  await expect(page.getByTestId("compare-metrics-panel")).toContainText("1127");
  await expect(page.getByTestId("compare-run-another")).toBeVisible();
});
