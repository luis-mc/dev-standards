const { Pool } = require('pg');
// BUG: default pool size and no timeouts
const pool = new Pool({ connectionString: process.env.DATABASE_URL });
module.exports = pool;
