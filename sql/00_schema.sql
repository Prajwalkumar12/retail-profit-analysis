-- =====================================================================
-- Zenvy Retail (fictional) | Schema  — written for MySQL 8
-- Star schema: 1 fact (order_items) + dimensions (orders, customers, products, returns)
-- =====================================================================
-- CREATE DATABASE zenvy_retail; USE zenvy_retail;

-- ---------- RAW tables (loaded as-is from data/raw/*.csv) ----------
CREATE TABLE IF NOT EXISTS customers_raw (
    customer_id VARCHAR(10), customer_name VARCHAR(100), city VARCHAR(50), state VARCHAR(50),
    region VARCHAR(10), segment VARCHAR(20), signup_date VARCHAR(20), acquisition_channel VARCHAR(30)
);
CREATE TABLE IF NOT EXISTS orders_raw (
    order_id VARCHAR(12), order_date DATE, customer_id VARCHAR(10), ship_mode VARCHAR(20), sales_channel VARCHAR(20)
);
CREATE TABLE IF NOT EXISTS order_items (
    order_id VARCHAR(12), line_no INT, product_id VARCHAR(10), quantity INT,
    unit_price DECIMAL(12,2), discount_pct DECIMAL(4,2), shipping_cost DECIMAL(12,2),
    PRIMARY KEY (order_id, line_no)
);
CREATE TABLE IF NOT EXISTS products (
    product_id VARCHAR(10) PRIMARY KEY, product_name VARCHAR(100), category VARCHAR(30),
    sub_category VARCHAR(30), list_price DECIMAL(12,2), unit_cost DECIMAL(12,2)
);
CREATE TABLE IF NOT EXISTS returns (
    order_id VARCHAR(12), line_no INT, return_date DATE, return_reason VARCHAR(30),
    PRIMARY KEY (order_id, line_no)
);

-- Load example (MySQL):
-- LOAD DATA LOCAL INFILE 'data/raw/customers_raw.csv' INTO TABLE customers_raw
--   FIELDS TERMINATED BY ',' ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 ROWS;
-- (repeat for orders_raw, order_items_raw -> order_items, products_raw -> products, returns_raw -> returns)
