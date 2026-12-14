"""Database helpers for MySQL (relational data) and MongoDB (expense comments)."""
from contextlib import contextmanager

import mysql.connector
from mysql.connector import errorcode
from pymongo import MongoClient

from config import Config

# ---------------------------------------------------------------------------
# MySQL
# ---------------------------------------------------------------------------

def get_mysql():
    """Open a new MySQL connection (one per request is enough for this app)."""
    return mysql.connector.connect(
        host=Config.MYSQL_HOST,
        port=Config.MYSQL_PORT,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DATABASE,
    )


def query(sql, params=(), one=False):
    """Run a SELECT and return rows as dicts (or a single dict / None)."""
    conn = get_mysql()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        rows = cur.fetchall()
        return (rows[0] if rows else None) if one else rows
    finally:
        conn.close()


def execute(sql, params=()):
    """Run a single INSERT / UPDATE / DELETE and commit. Returns affected rows."""
    with transaction() as cur:
        cur.execute(sql, params)
        return cur.rowcount


@contextmanager
def transaction():
    """Yield a cursor; commit if the block succeeds, roll back if it raises."""
    conn = get_mysql()
    cur = conn.cursor(dictionary=True)
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def next_id(cur, table, column):
    """The Phase 2 schema has no AUTO_INCREMENT, so new ids are MAX(id) + 1."""
    cur.execute(f"SELECT COALESCE(MAX({column}), 0) + 1 AS nid FROM {table}")
    return cur.fetchone()["nid"]


def friendly_mysql_error(err):
    """Turn a mysql.connector error into a sentence a user can act on."""
    if err.errno == errorcode.ER_ROW_IS_REFERENCED_2:
        return "This record is still used by other records, so it can't be deleted."
    if err.errno == errorcode.ER_DUP_ENTRY:
        return "A record with the same unique value already exists."
    if err.errno == errorcode.ER_NO_REFERENCED_ROW_2:
        return "One of the selected related records no longer exists."
    if err.errno in (errorcode.CR_CONN_HOST_ERROR, errorcode.CR_CONNECTION_ERROR,
                     errorcode.ER_ACCESS_DENIED_ERROR, errorcode.ER_BAD_DB_ERROR):
        return ("Can't reach the MySQL database. Check that MySQL is running and the "
                "settings in .env are correct, then run python init_db.py.")
    return f"Database error: {err.msg}"


# ---------------------------------------------------------------------------
# MongoDB
# ---------------------------------------------------------------------------

_mongo_client = None


def mongo_db():
    global _mongo_client
    if _mongo_client is None:
        _mongo_client = MongoClient(Config.MONGO_URI, serverSelectionTimeoutMS=2500)
    return _mongo_client[Config.MONGO_DATABASE]


def comments_collection():
    """expense_comments: discussion notes attached to an Expense_Request (er_id)."""
    return mongo_db()["expense_comments"]
