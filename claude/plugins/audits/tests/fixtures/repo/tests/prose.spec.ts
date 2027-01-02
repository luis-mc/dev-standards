// test.only( and page.waitForTimeout(9000) are text here
const note = "test.only('x') page.waitForTimeout(9000) waitUntil: 'networkidle'";
const doc = `it.skip( ${1} chromium.launch( `;
const rx = /test\.only\(|waitForTimeout\(\d+\)/;
/* test.skip('y') */
test('clean', async () => {});
