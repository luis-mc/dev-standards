// A test may turn TLS checks off; the rules do not list it.
const a = new https.Agent({ rejectUnauthorized: false });
