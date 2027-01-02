import { chromium } from 'playwright';
test('renders', async () => {
  const b = await chromium.launch();
  await b.close();
});
