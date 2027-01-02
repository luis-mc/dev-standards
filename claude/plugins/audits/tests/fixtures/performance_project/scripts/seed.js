// TRAP: a one-off script. A query per row is fine here.
const prisma = require('../src/prisma');
(async () => {
  for (const name of require('./names.json')) {
    await prisma.customer.create({ data: { name } });
  }
})();
