const prisma = require('./prisma');
// BUG: a network call while a transaction is open
async function settle(id) {
  await prisma.$transaction(async (tx) => {
    const order = await tx.order.update({ where: { id }, data: { state: 'paid' } });
    await fetch('https://pay.example.com/capture/' + order.id);
  });
}
// TRAP: the network call runs after the transaction
async function settleOk(id) {
  const order = await prisma.$transaction(async (tx) => tx.order.update({ where: { id }, data: { state: 'paid' } }));
  await fetch('https://pay.example.com/capture/' + order.id);
}
module.exports = { settle, settleOk };
