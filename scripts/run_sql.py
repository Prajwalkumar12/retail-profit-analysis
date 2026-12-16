"""Runs the MySQL scripts in sql/ against SQLite (with MySQL functions emulated)
so every query is verified, and saves each result to sql/results/."""
import sqlite3, pandas as pd, re, os, datetime as dt
con = sqlite3.connect(":memory:")
con.create_function("YEAR", 1, lambda d: int(str(d)[:4]))
con.create_function("MONTH", 1, lambda d: int(str(d)[5:7]))
con.create_function("DATE_FORMAT", 2, lambda d, f: dt.date.fromisoformat(str(d)[:10]).strftime(f))
con.create_function("STR_TO_DATE", 2, lambda s, f: dt.datetime.strptime(s, f).date().isoformat())
con.create_function("CONCAT", -1, lambda *a: None if None in a else "".join(map(str, a)))
con.create_function("LEFT_", 2, lambda s, n: None if s is None else s[:n])
for f in ["00_schema.sql"]:
    con.executescript(open("sql/"+f).read())
for t, f in [("customers_raw","customers_raw"),("orders_raw","orders_raw"),("order_items","order_items_raw"),
             ("products","products_raw"),("returns","returns_raw")]:
    pd.read_csv(f"data/raw/{f}.csv", dtype=str).to_sql(t, con, if_exists="append", index=False)
# numeric affinity for raw strings
con.executescript("""UPDATE order_items SET quantity=CAST(quantity AS INT), unit_price=CAST(unit_price AS REAL),
 discount_pct=CAST(discount_pct AS REAL), shipping_cost=CAST(shipping_cost AS REAL), line_no=CAST(line_no AS INT);
 UPDATE products SET unit_cost=CAST(unit_cost AS REAL), list_price=CAST(list_price AS REAL);
 UPDATE returns SET line_no=CAST(line_no AS INT);""")
os.makedirs("sql/results", exist_ok=True)
def run(file):
    sql = re.sub(r"--[^\n]*", "", open("sql/"+file).read())
    sql = re.sub(r"\bLEFT\(", "LEFT_(", sql)  # LEFT is reserved in SQLite
    stmts = [s.strip() for s in sql.split(";") if s.strip()]
    n = 0
    for s in stmts:
        if re.match(r"(SELECT|WITH)\b", s, re.I):
            n += 1
            df = pd.read_sql(s, con)
            name = f"{file[:2]}_q{n}"
            df.to_csv(f"sql/results/{name}.csv", index=False)
            print(f"\n=== {file} | query {n} ===\n{df.head(15).to_string(index=False)}")
        else:
            con.execute(s)
for f in ["01_data_cleaning.sql","02_exploratory_analysis.sql","03_root_cause_analysis.sql"]:
    run(f)
