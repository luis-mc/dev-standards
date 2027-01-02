import { test } from '@playwright/test';
test('waits', async ({ page }) => {
  await page.waitForTimeout(2000);
  await new Promise((resolve) => setTimeout(resolve, 500));
  await page.waitForTimeout(ms);
  if (process.platform === 'win32') return;
});
