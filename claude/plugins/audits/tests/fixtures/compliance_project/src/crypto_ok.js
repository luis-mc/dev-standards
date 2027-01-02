const crypto = require('crypto');
// TRAP: a modern cipher
const enc = (k, iv, d) => crypto.createCipheriv('aes-256-gcm', k, iv).update(d);
module.exports = { enc };
