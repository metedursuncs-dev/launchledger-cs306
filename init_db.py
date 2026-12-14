"""Create both databases from scratch and load the sample data.

    python init_db.py           # MySQL + MongoDB
    python init_db.py mysql     # only MySQL
    python init_db.py mongo     # only MongoDB

WARNING: drops and recreates the LaunchLedger MySQL database and the
expense_comments MongoDB collection.
"""
import sys
from pathlib import Path

import mysql.connector
from bson import json_util

from config import Config
from db import comments_collection

BASE = Path(__file__).resolve().parent / "database"


def init_mysql():
    sql = (BASE / "mysql_init.sql").read_text(encoding="utf-8")
    lines = [ln for ln in sql.splitlines() if not ln.strip().startswith("--")]
    statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
    conn = mysql.connector.connect(host=Config.MYSQL_HOST, port=Config.MYSQL_PORT,
                                   user=Config.MYSQL_USER, password=Config.MYSQL_PASSWORD)
    cur = conn.cursor()
    for stmt in statements:
        cur.execute(stmt)
    conn.commit()
    conn.close()
    print(f"MySQL: ran {len(statements)} statements, database LaunchLedger is ready.")


def init_mongo():
    docs = json_util.loads((BASE / "mongo_seed.json").read_text(encoding="utf-8"))
    col = comments_collection()
    col.drop()
    col.insert_many(docs)
    col.create_index([("er_id", 1), ("created_at", -1)])
    col.create_index([("body", "text")])
    print(f"MongoDB: inserted {len(docs)} documents into expense_comments.")


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "all"
    if target in ("all", "mysql"):
        init_mysql()
    if target in ("all", "mongo"):
        init_mongo()
