const fs = require('fs');
// BUG: a blocking read in a request path
module.exports = (req, res) => {
  const tpl = fs.readFileSync('report.tpl', 'utf8');
  res.send(tpl);
};
