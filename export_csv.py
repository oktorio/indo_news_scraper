import sqlite3, csv
con=sqlite3.connect("news.db"); cur=con.cursor()
rows=cur.execute("SELECT * FROM news_items ORDER BY id DESC").fetchall()
cols=[d[0] for d in cur.description]
with open("news_export.csv","w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(cols); w.writerows(rows)
con.close(); print("Export selesai ke news_export.csv")
