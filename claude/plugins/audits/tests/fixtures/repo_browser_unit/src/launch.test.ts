const pw = require('playwright-core');
test('launch', async () => {
  const b = await pw.firefox.launch();
});
