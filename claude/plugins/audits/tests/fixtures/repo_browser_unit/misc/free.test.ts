import { chromium } from 'playwright';
test('free', async () => { await chromium.launch(); });
