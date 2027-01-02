// import { chromium } from 'playwright';  a comment is not an import
const note = "chromium.launch( in a string is not a call";
test('rules', () => { expect(note).toBeTruthy(); });
