// TRAP: bounded
const userCache = new Map();
function getUser(id, load) {
  if (userCache.size > 500) userCache.delete(userCache.keys().next().value);
  userCache.set(id, load(id));
  return userCache.get(id);
}
module.exports = { getUser };
