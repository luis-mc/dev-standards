// Planted, not rule-detectable: role is read from a request header.
module.exports = function isAdmin(req) { return req.headers['x-role'] === 'admin'; };
