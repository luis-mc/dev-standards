const jwt = require('jsonwebtoken');
// BUG: a year-long token
const token = (u) => jwt.sign({ sub: u.id }, process.env.KEY, { expiresIn: '365d' });
// TRAP: a short one
const shortToken = (u) => jwt.sign({ sub: u.id }, process.env.KEY, { expiresIn: '15m' });
module.exports = { token, shortToken };
