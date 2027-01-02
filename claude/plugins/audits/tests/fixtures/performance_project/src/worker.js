const pool = require('./db');
const { sleep } = require('./util');

// BUG: retries for ever, with a fixed wait
async function callPartner(send) {
  while (true) {
    try {
      return await send();
    } catch (e) {
      console.warn('retrying after failure');
      await sleep(1000);
    }
  }
}

// TRAP: a counted retry with backoff
async function callPartnerSafely(send) {
  for (let attempt = 0; attempt < 5; attempt++) {
    try {
      return await send();
    } catch (e) {
      await sleep(2 ** attempt * 100);
    }
  }
  throw new Error('gave up');
}

// BUG: polls a table on a tight loop
async function pollJobs() {
  while (true) {
    const jobs = await pool.query('SELECT id FROM jobs WHERE state = $1 LIMIT 10', ['new']);
    await sleep(500);
  }
}

module.exports = { callPartner, callPartnerSafely, pollJobs };
