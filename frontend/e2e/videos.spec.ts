import { expect, test } from "@playwright/test";

test.beforeEach(async ({ context }) => {
  // The proxy reads this presence cookie (set by the login flow in the real app).
  await context.addCookies([{ name: "vsr_session", value: "1", url: "http://localhost:3000" }]);
});

test("upload form accepts a file and submits", async ({ page }) => {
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

  await expect(page).toHaveURL(/\/dashboard\/videos$/);
});
