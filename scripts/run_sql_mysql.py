"""
Runs sql/01-03 against your local MySQL (database zenvy_retail, loaded by load_to_mysql.py)
and saves every query result to sql/results_mysql/.
Run from the project folder:   python scripts/run_sql_mysql.py
Asks for the MySQL root password (hidden) and never stores it.
"""
import getpass, os, re
import pandas as pd
import pymysql

FILES = ["01_data_cleaning.sql", "02_exploratory_analysis.sql", "03_root_cause_analysis.sql"]
OUT = "sql/results_mysql"
os.makedirs(OUT, exist_ok=True)

con = pymysql.connect(host="localhost", port=3306, user="root", database="zenvy_retail",
                      password=getpass.getpass("MySQL root password: "), autocommit=True)
cur = con.cursor()
log = open(f"{OUT}/_run_log.txt", "w", encoding="utf-8")

for f in FILES:
    sql = re.sub(r"--[^\n]*", "", open(f"sql/{f}", encoding="utf-8").read())
    n = 0
    for stmt in (s.strip() for s in sql.split(";")):
        if not stmt:
            continue
        cur.execute(stmt)
        if cur.description:                      # statement returned rows
            n += 1
            df = pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])
            df.to_csv(f"{OUT}/{f[:2]}_q{n}.csv", index=False)
            text = f"\n=== {f} | query {n} ===\n{df.head(30).to_string(index=False)}\n"
            log.write(text)
            print(text)
log.close()
con.close()
print("\nAll SQL ran OK in MySQL. Results saved in", OUT)
