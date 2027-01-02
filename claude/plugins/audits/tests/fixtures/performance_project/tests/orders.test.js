// TRAP: test code
const prisma = require('../src/prisma');
test('x', async () => {
  for (const id of ids) {
    await prisma.order.findUnique({ where: { id } });
  }
});
