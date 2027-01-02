// Planted, not rule-detectable: the route checks login but not the tenant.
router.get('/invoices/:id', requireLogin, async (req, res) => {
  const inv = await db.select().from(invoices).where(eq(invoices.id, req.params.id));
  res.json(inv);
});
