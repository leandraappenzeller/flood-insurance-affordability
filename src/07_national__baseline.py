import duckdb
con = duckdb.connect()
print(con.execute("SELECT current_setting('threads')").fetchone()[0])
print(con.execute("SELECT current_setting('memory_limit')").fetchone()[0])