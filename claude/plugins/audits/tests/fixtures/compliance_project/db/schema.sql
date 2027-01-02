CREATE TABLE users (
  id BIGINT PRIMARY KEY,
  email VARCHAR(255) NOT NULL,
  phone VARCHAR(40),
  date_of_birth DATE,
  created_at TIMESTAMP,
  deleted_at TIMESTAMP
);
