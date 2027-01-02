// BUG: grows for as long as the process runs
const userCache = new Map();
function getUser(id, load) {
  if (!userCache.has(id)) userCache.set(id, load(id));
  return userCache.get(id);
}
module.exports = { getUser };
