const { test, expect } = require('@playwright/test');
const path = require('path');

const FRONTEND_URL = `file://${path.resolve(__dirname, '../../frontend/index.html')}`;
// api.js resolves API_BASE to localhost when loaded via file:// (as this
// test does) -- if that logic ever changes, update this to match.
const API_BASE = 'http://localhost:8000';

// Stubs the two network calls handleSubmit()/pollUntilDone() make, so the
// test never hits the real backend/Groq. Responds to the job-creation POST
// with a canned job_id, then reports the job as "done" (with the given
// summary) on every poll -- no need to simulate intermediate progress
// states for this test, since main.js's pollUntilDone() only branches on
// "done"/"failed"/"summarizing_chunk", and "done" on the very first poll
// is a valid, simpler path through that same logic.
async function mockSummarizeJob(page, { summary = 'A test summary.' } = {}) {
  const jobId = 'test-job-1';

  await page.route(`${API_BASE}/summarize`, (route) => {
    route.fulfill({
      status: 202,
      contentType: 'application/json',
      body: JSON.stringify({ job_id: jobId }),
    });
  });

  await page.route(`${API_BASE}/summarize/${jobId}`, (route) => {
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        status: 'done',
        progress_current: null,
        progress_total: null,
        summary,
        error: null,
      }),
    });
  });

  return { jobId, summary };
}

test('page loads with the URL input visible', async ({ page }) => {
  await page.goto(FRONTEND_URL);
  await expect(page.locator('#url-input')).toBeVisible();
  await expect(page.locator('#submit-btn')).toBeVisible();
});

test('submitting a valid URL shows progress then the summary', async ({ page }) => {
  const { summary } = await mockSummarizeJob(page);

  await page.goto(FRONTEND_URL);
  await page.locator('#url-input').fill('https://www.youtube.com/watch?v=dQw4w9WgXcQ');
  await page.locator('#submit-btn').click();

  await expect(page.locator('#loading')).toBeVisible();
  await expect(page.locator('#summary-output')).toContainText(summary);
  await expect(page.locator('#loading')).toBeHidden();
});
