import { test } from '@playwright/test';
test.beforeEach(async ({ page }) => {
  await page.goto('/login');
  await page.fill('#password', 'x');
});
for (const w of [320, 640]) {
  test(`w ${w}`, async ({ page }) => {
    await page.goto('/', { waitUntil: 'networkidle' });
  });
}
test.only('focus', async () => {});
test.skip('later', async () => {});
