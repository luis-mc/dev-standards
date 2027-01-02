const { Pool } = require('pg');
// TRAP: size and timeouts are set
const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: 10,
  connectionTimeoutMillis: 2000,
  statement_timeout: 5000,
});
module.exports = pool;
