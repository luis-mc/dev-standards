CREATE TABLE invoices (
  id BIGINT PRIMARY KEY,
  order_id BIGINT REFERENCES orders (id),
  customer_id BIGINT REFERENCES customers (id)
);
CREATE INDEX idx_invoices_customer ON invoices (customer_id);
