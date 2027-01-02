const router = require('express').Router();
const prisma = require('../prisma');

// BUG: a query per order (N+1)
router.get('/with-customers', async (req, res) => {
  const orders = await prisma.order.findMany({ take: 50 });
  const out = [];
  for (const o of orders) {
    const customer = await prisma.customer.findUnique({ where: { id: o.customerId } });
    out.push({ ...o, customer });
  }
  res.json(out);
});

// BUG: the same N+1 as a map over async calls
router.get('/with-items', async (req, res) => {
  const orders = await prisma.order.findMany({ take: 50 });
  const rows = await Promise.all(orders.map(async (o) => prisma.item.findMany({ where: { orderId: o.id }, take: 20 })));
  res.json(rows);
});

// TRAP: one batch query, then a lookup in memory. No query in the loop.
router.get('/batched', async (req, res) => {
  const orders = await prisma.order.findMany({ take: 50 });
  const customers = await prisma.customer.findMany({ where: { id: { in: orders.map((o) => o.customerId) } }, take: 50 });
  const byId = new Map(customers.map((c) => [c.id, c]));
  for (const o of orders) {
    o.customer = byId.get(o.customerId);
  }
  res.json(orders);
});

// TRAP: a fixed list of three statuses, not data-sized
router.get('/counts', async (req, res) => {
  const out = {};
  for (const s of ['open', 'paid', 'void']) {
    out[s] = await prisma.order.count({ where: { status: s } });
  }
  res.json(out);
});

// TRAP: cursor paging with while
router.get('/export', async (req, res) => {
  let cursor = null;
  while (cursor !== undefined) {
    const page = await prisma.order.findMany({ take: 500, cursor });
    cursor = page.length ? page[page.length - 1].id : undefined;
  }
  res.end();
});

// TRAP: a query named in a comment only
// for (const o of orders) { await prisma.customer.findUnique(...) }

// BUG: three independent reads, one after the other
router.get('/dashboard', async (req, res) => {
  const openCount = await prisma.order.count({ where: { status: 'open' } });
  const paidCount = await prisma.order.count({ where: { status: 'paid' } });
  const voidCount = await prisma.order.count({ where: { status: 'void' } });
  res.json({ openCount, paidCount, voidCount });
});

// TRAP: each read needs the result of the one before
router.get('/chain', async (req, res) => {
  const order = await prisma.order.findUnique({ where: { id: req.query.id } });
  const customer = await prisma.customer.findUnique({ where: { id: order.customerId } });
  const address = await prisma.address.findUnique({ where: { id: customer.addressId } });
  res.json({ order, customer, address });
});

// BUG: no take on a list
router.get('/all', async (req, res) => {
  res.json(await prisma.order.findMany({ where: { status: 'open' } }));
});

// TRAP: take on a later line of the call
router.get('/recent', async (req, res) => {
  res.json(await prisma.order.findMany({
    where: { status: 'open' },
    orderBy: { createdAt: 'desc' },
    take: 20,
  }));
});

module.exports = router;
