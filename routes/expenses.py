"""Expense requests page (MySQL): Expense_Request CRUD plus its Approval.

Approval.er_id is UNIQUE, so a request has at most one decision. Saving a
decision also updates the request's status; removing it sets it back to Pending.
Deleting a request cascades to Approval and paid_by in MySQL; its MongoDB
comments are removed as well so no orphan threads stay behind.
"""
from datetime import date

from flask import Blueprint, render_template, request, session
from pymongo.errors import PyMongoError

from db import comments_collection, next_id, query, transaction
from routes import run_action
from utils import Form, FormErrors, arg_int

bp = Blueprint("expenses", __name__, url_prefix="/expenses")

STATUSES = ["Pending", "Approved", "Rejected"]
DECISIONS = ["Approved", "Rejected"]
CATEGORIES = ["Software", "Equipment", "Travel", "Marketing", "Office",
              "Training", "External Service", "Other"]


@bp.route("/")
def index():
    a = request.args
    f = {
        "q": a.get("q", "").strip(),
        "status": a.get("status", ""),
        "category": a.get("category", ""),
        "emp_id": arg_int(a, "emp_id"),
        "date_from": a.get("date_from", ""),
        "date_to": a.get("date_to", ""),
    }
    sql = """
        SELECT er.*, e.emp_name AS requester, d.dep_name,
               ap.app_id, ap.app_date, ap.decision, ap.app_comment,
               ap.emp_id AS approver_id, apr.emp_name AS approver
        FROM Expense_Request er
        JOIN Employee e ON e.emp_id = er.emp_id
        JOIN Department d ON d.dep_id = e.dep_id
        LEFT JOIN Approval ap ON ap.er_id = er.er_id
        LEFT JOIN Employee apr ON apr.emp_id = ap.emp_id
        WHERE 1 = 1
    """
    params = []
    if f["q"]:
        sql += " AND (er.description LIKE %s OR e.emp_name LIKE %s)"
        params += [f"%{f['q']}%"] * 2
    if f["status"] in STATUSES:
        sql += " AND er.er_status = %s"
        params.append(f["status"])
    if f["category"]:
        sql += " AND er.er_category = %s"
        params.append(f["category"])
    if f["emp_id"]:
        sql += " AND er.emp_id = %s"
        params.append(f["emp_id"])
    if f["date_from"]:
        sql += " AND er.er_date >= %s"
        params.append(f["date_from"])
    if f["date_to"]:
        sql += " AND er.er_date <= %s"
        params.append(f["date_to"])
    sql += " ORDER BY er.er_date DESC, er.er_id DESC"

    rows = query(sql, params)
    try:  # comment counts per request, from MongoDB
        comment_counts = {d["_id"]: d["n"] for d in comments_collection().aggregate(
            [{"$group": {"_id": "$er_id", "n": {"$sum": 1}}}])}
    except PyMongoError:
        comment_counts = None
    employees = query("SELECT emp_id, emp_name FROM Employee ORDER BY emp_name")
    categories = sorted(set(CATEGORIES) | {r["er_category"] for r in
                        query("SELECT DISTINCT er_category FROM Expense_Request "
                              "WHERE er_category IS NOT NULL")})
    return render_template("expenses/index.html", requests=rows, employees=employees,
                           statuses=STATUSES, decisions=DECISIONS, categories=categories,
                           comment_counts=comment_counts,
                           filters=f, total=sum(r["er_amount"] for r in rows),
                           today=date.today().isoformat(),
                           stamped=session.pop("stamped", None))


def read_form():
    f = Form(request.form)
    data = {
        "er_date": f.date("er_date", "Request date", not_future=True),
        "er_amount": f.amount("er_amount", "Amount"),
        "er_category": f.text("er_category", "Category", max_len=100),
        "description": f.text("description", "Description", max_len=200),
        "emp_id": f.integer("emp_id", "Requested by"),
    }
    f.check()
    return data


def require_employee(cur, emp_id, label):
    cur.execute("SELECT emp_name FROM Employee WHERE emp_id = %s", (emp_id,))
    row = cur.fetchone()
    if not row:
        raise FormErrors([f"{label}: employee #{emp_id} doesn't exist."])
    return row["emp_name"]


@bp.route("/create", methods=["POST"])
def create():
    def action():
        d = read_form()
        with transaction() as cur:
            require_employee(cur, d["emp_id"], "Requested by")
            new_id = next_id(cur, "Expense_Request", "er_id")
            cur.execute(
                "INSERT INTO Expense_Request (er_id, er_date, er_status, er_amount, "
                "er_category, description, emp_id) VALUES (%s, %s, 'Pending', %s, %s, %s, %s)",
                (new_id, d["er_date"], d["er_amount"], d["er_category"],
                 d["description"], d["emp_id"]))
        return f"Created request #{new_id}. It's waiting for a decision."
    return run_action(action, "Request created.", "expenses.index")


@bp.route("/<int:er_id>/update", methods=["POST"])
def update(er_id):
    def action():
        d = read_form()
        with transaction() as cur:
            require_employee(cur, d["emp_id"], "Requested by")
            cur.execute("SELECT emp_id FROM Approval WHERE er_id = %s", (er_id,))
            ap = cur.fetchone()
            if ap and ap["emp_id"] == d["emp_id"]:
                raise ValueError("The requester can't be the same person who approved this request.")
            cur.execute(
                "UPDATE Expense_Request SET er_date = %s, er_amount = %s, er_category = %s, "
                "description = %s, emp_id = %s WHERE er_id = %s",
                (d["er_date"], d["er_amount"], d["er_category"], d["description"],
                 d["emp_id"], er_id))
            cur.execute("SELECT 1 FROM Expense_Request WHERE er_id = %s", (er_id,))
            if not cur.fetchone():
                raise ValueError(f"Request #{er_id} no longer exists.")
        return f"Saved changes to request #{er_id}."
    return run_action(action, "Request updated.", "expenses.index")


@bp.route("/<int:er_id>/delete", methods=["POST"])
def delete(er_id):
    def action():
        with transaction() as cur:
            cur.execute("DELETE FROM Expense_Request WHERE er_id = %s", (er_id,))
            if cur.rowcount == 0:
                raise ValueError(f"Request #{er_id} no longer exists.")
        note = ""
        try:
            removed = comments_collection().delete_many({"er_id": er_id}).deleted_count
            if removed:
                note = f" {removed} comment(s) on it were removed from MongoDB."
        except PyMongoError:
            note = " Its comments in MongoDB couldn't be removed because MongoDB isn't reachable."
        return f"Deleted request #{er_id} and its approval.{note}"
    return run_action(action, "Request deleted.", "expenses.index")


# ---------------------------------------------------------------------------
# Approval (one per request)
# ---------------------------------------------------------------------------

@bp.route("/<int:er_id>/approval", methods=["POST"])
def save_approval(er_id):
    def action():
        f = Form(request.form)
        approver_id = f.integer("approver_id", "Approver")
        decision = f.choice("decision", "Decision", DECISIONS)
        app_date = f.date("app_date", "Decision date", not_future=True)
        comment = f.text("app_comment", "Comment", required=False, max_len=200)
        f.check()
        with transaction() as cur:
            cur.execute("SELECT emp_id, er_date FROM Expense_Request WHERE er_id = %s", (er_id,))
            er = cur.fetchone()
            if not er:
                raise ValueError(f"Request #{er_id} no longer exists.")
            approver = require_employee(cur, approver_id, "Approver")
            if approver_id == er["emp_id"]:
                raise FormErrors(["Approver must be someone other than the requester."])
            if app_date < er["er_date"]:
                raise FormErrors(["Decision date can't be before the request date."])
            cur.execute("SELECT app_id FROM Approval WHERE er_id = %s", (er_id,))
            existing = cur.fetchone()
            if existing:
                cur.execute(
                    "UPDATE Approval SET app_date = %s, decision = %s, app_comment = %s, "
                    "emp_id = %s WHERE app_id = %s",
                    (app_date, decision, comment, approver_id, existing["app_id"]))
            else:
                cur.execute(
                    "INSERT INTO Approval (app_id, app_date, decision, app_comment, emp_id, er_id) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (next_id(cur, "Approval", "app_id"), app_date, decision, comment,
                     approver_id, er_id))
            cur.execute("UPDATE Expense_Request SET er_status = %s WHERE er_id = %s",
                        (decision, er_id))
        session["stamped"] = er_id  # lets the page play the stamp animation once
        return f"Request #{er_id} {decision.lower()} by {approver}."
    return run_action(action, "Decision saved.", "expenses.index")


@bp.route("/<int:er_id>/approval/delete", methods=["POST"])
def delete_approval(er_id):
    def action():
        with transaction() as cur:
            cur.execute("DELETE FROM Approval WHERE er_id = %s", (er_id,))
            if cur.rowcount == 0:
                raise ValueError(f"Request #{er_id} has no decision to withdraw.")
            cur.execute("UPDATE Expense_Request SET er_status = 'Pending' WHERE er_id = %s",
                        (er_id,))
        return f"Withdrew the decision on request #{er_id}. It's pending again."
    return run_action(action, "Decision withdrawn.", "expenses.index")
