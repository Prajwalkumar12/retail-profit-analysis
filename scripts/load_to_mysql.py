"""
Loads the 5 raw CSV files from data/raw/ into a MySQL database called zenvy_retail.
Run from the project folder:   python scripts/load_to_mysql.py
It asks for your MySQL root password (typing is hidden) and never stores it.
"""
import getpass
import pandas as pd
import pymysql

DB = "zenvy_retail"
TABLES = {
    "customers_raw": ("data/raw/customers_raw.csv", """
        customer_id VARCHAR(10), customer_name VARCHAR(100), city VARCHAR(50), state VARCHAR(50),
        region VARCHAR(10), segment VARCHAR(20), signup_date VARCHAR(20), acquisition_channel VARCHAR(30)"""),
    "orders_raw": ("data/raw/orders_raw.csv", """
        order_id VARCHAR(12), order_date DATE, customer_id VARCHAR(10), ship_mode VARCHAR(20), sales_channel VARCHAR(20)"""),
    "order_items": ("data/raw/order_items_raw.csv", """
        order_id VARCHAR(12), line_no INT, product_id VARCHAR(10), quantity INT,
        unit_price DECIMAL(12,2), discount_pct DECIMAL(4,2), shipping_cost DECIMAL(12,2)"""),
    "products": ("data/raw/products_raw.csv", """
        product_id VARCHAR(10), product_name VARCHAR(100), category VARCHAR(30),
        sub_category VARCHAR(30), list_price DECIMAL(12,2), unit_cost DECIMAL(12,2)"""),
    "returns": ("data/raw/returns_raw.csv", """
        order_id VARCHAR(12), line_no INT, return_date DATE, return_reason VARCHAR(30)"""),
}

password = getpass.getpass("MySQL root password: ")
con = pymysql.connect(host="localhost", port=3306, user="root", password=password, autocommit=True)
cur = con.cursor()
cur.execute(f"CREATE DATABASE IF NOT EXISTS {DB}")
cur.execute(f"USE {DB}")

for table, (path, columns) in TABLES.items():
    df = pd.read_csv(path, dtype=str, keep_default_na=False)          # keep raw values exactly as they are
    rows = [tuple(None if v == "" else v for v in r) for r in df.itertuples(index=False)]
    cur.execute(f"DROP TABLE IF EXISTS `{table}`")
    cur.execute(f"CREATE TABLE `{table}` ({columns})")
    marks = ", ".join(["%s"] * len(df.columns))
    cur.executemany(f"INSERT INTO `{table}` ({', '.join(df.columns)}) VALUES ({marks})", rows)
    cur.execute(f"SELECT COUNT(*) FROM `{table}`")
    print(f"{table:<15} {cur.fetchone()[0]:>6} rows loaded")

con.close()
print("\nDone. In Workbench, refresh SCHEMAS and open zenvy_retail.")
