const crypto = require('crypto');
// BUG: deprecated cipher, no IV
const enc = (k, d) => crypto.createCipher('aes192', k).update(d);
module.exports = { enc };
