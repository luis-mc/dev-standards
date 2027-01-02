const logger = require('./logger');

// TODO anonymize_user once the retention window is agreed
async function createUser(req, db) {
  const user = await db.insert(req.body);
  // BUG: personal data in a log line
  logger.info(`created user ${user.email}`);
  // BUG: a password in a log line
  console.log('login attempt', req.body.password);
  // TRAP: words only, no value written
  logger.info('password policy loaded');
  logger.info('email queue drained');
  // TRAP: an id is not personal data here
  logger.info('created user', { id: user.id });
  return user;
}

async function softDelete(db, id) {
  return db.update({ id }, { deletedAt: new Date() });
}
module.exports = { createUser, softDelete };
// TRAP: the secret goes into a call, and the call's result is logged
logger.debug(JSON.stringify(build(req, token)));
