// Planted bugs for the audit tests. Nothing here runs.
const express = require('express');
const crypto = require('crypto');
const cors = require('cors');
const { exec } = require('child_process');
const jwt = require('jsonwebtoken');
const https = require('https');
const app = express();

app.use(cors({ origin: '*' }));

app.get('/users/:id', (req, res) => {
  db.query("SELECT * FROM users WHERE id = " + req.params.id, (e, rows) => res.json(rows));
});

app.get('/convert', (req, res) => {
  exec(`convert ${req.query.file} out.png`, () => res.send('ok'));
});

app.get('/calc', (req, res) => res.send(String(eval(req.query.expr))));

function hashPassword(pw) {
  return crypto.createHash('md5').update(pw).digest('hex');
}

function check(token) {
  return jwt.verify(token, 'k', { algorithms: ['none'] });
}

const agent = new https.Agent({ rejectUnauthorized: false });
document.getElementById('x').innerHTML = location.hash;
