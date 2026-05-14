-- Backup the products table
CREATE TABLE products_backup AS SELECT * FROM products;

-- Drop the unique constraint on name (if it exists)
ALTER TABLE products DROP INDEX IF EXISTS name;
ALTER TABLE products DROP INDEX IF EXISTS products_name_key;

-- Add new columns
ALTER TABLE products
  ADD COLUMN vendor VARCHAR(100) NULL,
  ADD COLUMN order_id VARCHAR(100) NULL,
  ADD COLUMN is_deleted INTEGER NOT NULL DEFAULT 0;

-- Create new unique constraint on name, vendor, order_id
ALTER TABLE products 
  ADD CONSTRAINT uix_product_vendor_order 
  UNIQUE (name, vendor, order_id);

-- Add indexes for performance
CREATE INDEX idx_products_is_deleted ON products (is_deleted);
CREATE INDEX idx_products_vendor ON products (vendor);
CREATE INDEX idx_products_order_id ON products (order_id);