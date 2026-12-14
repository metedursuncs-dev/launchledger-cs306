"""Payments page (MySQL): Payments CRUD with an optional investor and receipt.

Receipts.p_id is UNIQUE (one receipt per payment) and cascades on delete, so the
receipt is edited inside the payment form: fill it in to add/update it, clear
both receipt fields to remove it.
"""
from datetime import date

from flask import Blueprint, render_template, request

from db import next_id, query, transaction
from routes import run_action
from utils import Form, FormErrors, arg_int

bp = Blueprint("payments", __name__, url_prefix="/payments")

METHODS = ["Bank Transfer", "Credit Card", "Corporate Card", "Cash"]


@bp.route("/")
def index():
    a = request.args
    f = {
        "q": a.get("q", "").strip(),
        "method": a.get("method", ""),
        "inv_id": arg_int(a, "inv_id"),
        "receipt": a.get("receipt", ""),
        "date_from": a.get("date_from", ""),
        "date_to": a.get("date_to", ""),
    }
    sql = """
        SELECT p.*, i.inv_name, r.receipt_id, r.r_date, r.document_link,
               (SELECT GROUP_CONCAT(pb.er_id ORDER BY pb.er_id) FROM paid_by pb
                 WHERE pb.p_id = p.p_id) AS for_requests,
               (SELECT GROUP_CONCAT(s.sub_category ORDER BY s.sub_category SEPARATOR ', ')
                  FROM paid_by2 p2 JOIN Subscription s ON s.sub_id = p2.sub_id
                 WHERE p2.p_id = p.p_id) AS for_subscriptions
        FROM Payments p
        LEFT JOIN Invester i ON i.inv_id = p.inv_id
        LEFT JOIN Receipts r ON r.p_id = p.p_id
        WHERE 1 = 1
    """
    params = []
    if f["q"]:
        sql += " AND (i.inv_name LIKE %s OR r.document_link LIKE %s OR p.payment_method LIKE %s)"
        params += [f"%{f['q']}%"] * 3
    if f["method"]:
        sql += " AND p.payment_method = %s"
        params.append(f["method"])
    if f["inv_id"]:
        sql += " AND p.inv_id = %s"
        params.append(f["inv_id"])
    if f["receipt"] == "yes":
        sql += " AND r.receipt_id IS NOT NULL"
    elif f["receipt"] == "no":
        sql += " AND r.receipt_id IS NULL"
    if f["date_from"]:
        sql += " AND p.p_date >= %s"
        params.append(f["date_from"])
    if f["date_to"]:
        sql += " AND p.p_date <= %s"
        params.append(f["date_to"])
    sql += " ORDER BY p.p_date DESC, p.p_id DESC"

    rows = query(sql, params)
    investors = query("SELECT inv_id, inv_name FROM Invester ORDER BY inv_name")
    methods = sorted(set(METHODS) | {r["payment_method"] for r in
                     query("SELECT DISTINCT payment_method FROM Payments "
                           "WHERE payment_method IS NOT NULL")})
    return render_template("payments/index.html", payments=rows, investors=investors,
                           methods=methods, filters=f, total=sum(r["p_amount"] for r in rows),
                           today=date.today().isoformat())


def read_form():
    f = Form(request.form)
    data = {
        "p_amount": f.amount("p_amount", "Amount"),
        "p_date": f.date("p_date", "Payment date", not_future=True),
        "payment_method": f.text("payment_method", "Payment method", max_len=50),
        "inv_id": f.integer("inv_id", "Investor", required=False),
        "r_date": f.date("r_date", "Receipt date", required=False, not_future=True),
        "document_link": f.text("document_link", "Receipt link", required=False, max_len=255),
    }
    f.check()
    errors = []
    link = data["document_link"]
    if link and not link.lower().startswith(("http://", "https://")):
        errors.append("Receipt link must start with http:// or https://.")
    if data["r_date"] and data["p_date"] and data["r_date"] < data["p_date"]:
        errors.append("Receipt date can't be before the payment date.")
    if link and not data["r_date"]:
        errors.append("Add the receipt date, or clear the receipt link.")
    if errors:
        raise FormErrors(errors)
    return data


def check_investor(cur, inv_id):
    if inv_id is None:
        return
    cur.execute("SELECT 1 FROM Invester WHERE inv_id = %s", (inv_id,))
    if not cur.fetchone():
        raise FormErrors([f"Investor #{inv_id} doesn't exist."])


def save_receipt(cur, p_id, d):
    """Insert, update or remove the payment's single receipt."""
    cur.execute("SELECT receipt_id FROM Receipts WHERE p_id = %s", (p_id,))
    existing = cur.fetchone()
    if not d["r_date"]:
        if existing:
            cur.execute("DELETE FROM Receipts WHERE p_id = %s", (p_id,))
            return "removed"
        return None
    if existing:
        cur.execute("UPDATE Receipts SET r_date = %s, document_link = %s WHERE p_id = %s",
                    (d["r_date"], d["document_link"], p_id))
        return "updated"
    cur.execute("INSERT INTO Receipts (receipt_id, r_date, document_link, p_id) "
                "VALUES (%s, %s, %s, %s)",
                (next_id(cur, "Receipts", "receipt_id"), d["r_date"], d["document_link"], p_id))
    return "added"


@bp.route("/create", methods=["POST"])
def create():
    def action():
        d = read_form()
        with transaction() as cur:
            check_investor(cur, d["inv_id"])
            new_id = next_id(cur, "Payments", "p_id")
            cur.execute(
                "INSERT INTO Payments (p_id, p_amount, p_date, payment_method, inv_id) "
                "VALUES (%s, %s, %s, %s, %s)",
                (new_id, d["p_amount"], d["p_date"], d["payment_method"], d["inv_id"]))
            receipt = save_receipt(cur, new_id, d)
        return f"Recorded payment #{new_id}" + (" with its receipt." if receipt else ". It has no receipt yet.")
    return run_action(action, "Payment recorded.", "payments.index")


@bp.route("/<int:p_id>/update", methods=["POST"])
def update(p_id):
    def action():
        d = read_form()
        with transaction() as cur:
            cur.execute("SELECT 1 FROM Payments WHERE p_id = %s", (p_id,))
            if not cur.fetchone():
                raise ValueError(f"Payment #{p_id} no longer exists.")
            check_investor(cur, d["inv_id"])
            cur.execute(
                "UPDATE Payments SET p_amount = %s, p_date = %s, payment_method = %s, inv_id = %s "
                "WHERE p_id = %s",
                (d["p_amount"], d["p_date"], d["payment_method"], d["inv_id"], p_id))
            receipt = save_receipt(cur, p_id, d)
        extra = f" Receipt {receipt}." if receipt else ""
        return f"Saved changes to payment #{p_id}.{extra}"
    return run_action(action, "Payment updated.", "payments.index")


@bp.route("/<int:p_id>/delete", methods=["POST"])
def delete(p_id):
    def action():
        with transaction() as cur:
            cur.execute("DELETE FROM Payments WHERE p_id = %s", (p_id,))
            if cur.rowcount == 0:
                raise ValueError(f"Payment #{p_id} no longer exists.")
        return f"Deleted payment #{p_id} and its receipt."
    return run_action(action, "Payment deleted.", "payments.index")
