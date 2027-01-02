const safe = (id) => db.query('SELECT * FROM users WHERE id = $1', [id]);
module.exports = { safe };
