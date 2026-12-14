"""Departments page (MySQL): Department CRUD with its Budget, and Subscription
CRUD with the departments that use it (has3).

Department.b_id is NOT NULL UNIQUE, so every department owns exactly one budget:
creating a department creates its Budget row, and deleting it removes both.
Employee.dep_id has no ON DELETE CASCADE, so departments with employees can't
be deleted (MySQL error 1451), which we explain to the user.
"""
import mysql.connector
from flask import Blueprint, render_template, request
from mysql.connector import errorcode

from db import next_id, query, transaction
from routes import run_action
from utils import Form, FormErrors, arg_int

bp = Blueprint("departments", __name__, url_prefix="/departments")

SUB_METHODS = ["Credit Card", "Corporate Card", "Bank Transfer"]


@bp.route("/")
def index():
    a = request.args
    tab = "subscriptions" if a.get("tab") == "subscriptions" else "departments"

    # --- departments -------------------------------------------------------
    dq = a.get("dq", "").strip()
    min_budget = a.get("min_budget", "").strip()
    dsql = """
        SELECT d.dep_id, d.dep_name, b.b_id, b.b_amount,
               (SELECT COUNT(*) FROM Employee e WHERE e.dep_id = d.dep_id) AS employees,
               (SELECT COUNT(*) FROM has3 h WHERE h.dep_id = d.dep_id) AS subscriptions,
               (SELECT COALESCE(SUM(p.p_amount), 0) FROM allocated_from af
                  JOIN Payments p ON p.p_id = af.p_id WHERE af.b_id = b.b_id) AS spent
        FROM Department d JOIN Budget b ON b.b_id = d.b_id
        WHERE 1 = 1
    """
    dparams = []
    if dq:
        dsql += " AND d.dep_name LIKE %s"
        dparams.append(f"%{dq}%")
    try:
        min_value = float(min_budget) if min_budget else None
    except ValueError:
        min_value, min_budget = None, ""
    if min_value is not None:
        dsql += " AND b.b_amount >= %s"
        dparams.append(min_value)
    dsql += " ORDER BY d.dep_name"

    # --- subscriptions -----------------------------------------------------
    sq = a.get("sq", "").strip()
    smethod = a.get("smethod", "")
    sdep = arg_int(a, "sdep")
    ssql = """
        SELECT s.sub_id, s.sub_category, s.payment_method,
               GROUP_CONCAT(DISTINCT d.dep_name ORDER BY d.dep_name SEPARATOR '|') AS dep_names,
               GROUP_CONCAT(DISTINCT d.dep_id ORDER BY d.dep_id) AS dep_ids,
               (SELECT COUNT(*) FROM paid_by2 p2 WHERE p2.sub_id = s.sub_id) AS payments,
               (SELECT COALESCE(SUM(p.p_amount), 0) FROM paid_by2 p2
                  JOIN Payments p ON p.p_id = p2.p_id WHERE p2.sub_id = s.sub_id) AS paid
        FROM Subscription s
        LEFT JOIN has3 h ON h.sub_id = s.sub_id
        LEFT JOIN Department d ON d.dep_id = h.dep_id
        WHERE 1 = 1
    """
    sparams = []
    if sq:
        ssql += " AND s.sub_category LIKE %s"
        sparams.append(f"%{sq}%")
    if smethod:
        ssql += " AND s.payment_method = %s"
        sparams.append(smethod)
    if sdep:
        ssql += " AND s.sub_id IN (SELECT sub_id FROM has3 WHERE dep_id = %s)"
        sparams.append(sdep)
    ssql += " GROUP BY s.sub_id, s.sub_category, s.payment_method ORDER BY s.sub_category"

    departments = query(dsql, dparams)
    all_departments = query("SELECT dep_id, dep_name FROM Department ORDER BY dep_name")
    return render_template(
        "departments/index.html", tab=tab, departments=departments,
        subscriptions=query(ssql, sparams), all_departments=all_departments,
        methods=SUB_METHODS,
        filters={"dq": dq, "min_budget": min_budget, "sq": sq, "smethod": smethod, "sdep": sdep})


# ---------------------------------------------------------------------------
# Departments (+ Budget)
# ---------------------------------------------------------------------------

def read_department():
    f = Form(request.form)
    data = {
        "dep_name": f.text("dep_name", "Department name", max_len=100),
        "b_amount": f.amount("b_amount", "Budget"),
    }
    f.check()
    return data


def name_taken(cur, name, exclude_id=0):
    cur.execute("SELECT 1 FROM Department WHERE LOWER(dep_name) = LOWER(%s) AND dep_id <> %s",
                (name, exclude_id))
    return cur.fetchone() is not None


@bp.route("/create", methods=["POST"])
def create():
    def action():
        d = read_department()
        with transaction() as cur:
            if name_taken(cur, d["dep_name"]):
                raise FormErrors([f"There is already a department called {d['dep_name']}."])
            b_id = next_id(cur, "Budget", "b_id")
            cur.execute("INSERT INTO Budget (b_id, b_amount) VALUES (%s, %s)", (b_id, d["b_amount"]))
            dep_id = next_id(cur, "Department", "dep_id")
            cur.execute("INSERT INTO Department (dep_id, dep_name, b_id) VALUES (%s, %s, %s)",
                        (dep_id, d["dep_name"], b_id))
        return f"Added the {d['dep_name']} department with a budget of ₺{d['b_amount']:,.2f}."
    return run_action(action, "Department added.", "departments.index")


@bp.route("/<int:dep_id>/update", methods=["POST"])
def update(dep_id):
    def action():
        d = read_department()
        with transaction() as cur:
            cur.execute("SELECT b_id FROM Department WHERE dep_id = %s", (dep_id,))
            row = cur.fetchone()
            if not row:
                raise ValueError(f"Department #{dep_id} no longer exists.")
            if name_taken(cur, d["dep_name"], dep_id):
                raise FormErrors([f"There is already a department called {d['dep_name']}."])
            cur.execute("UPDATE Department SET dep_name = %s WHERE dep_id = %s", (d["dep_name"], dep_id))
            cur.execute("UPDATE Budget SET b_amount = %s WHERE b_id = %s", (d["b_amount"], row["b_id"]))
        return f"Saved changes to {d['dep_name']}."
    return run_action(action, "Department updated.", "departments.index")


@bp.route("/<int:dep_id>/delete", methods=["POST"])
def delete(dep_id):
    def action():
        dep = query("SELECT dep_name, b_id FROM Department WHERE dep_id = %s", (dep_id,), one=True)
        if not dep:
            raise ValueError(f"Department #{dep_id} no longer exists.")
        try:
            with transaction() as cur:
                cur.execute("DELETE FROM Department WHERE dep_id = %s", (dep_id,))
                cur.execute("DELETE FROM Budget WHERE b_id = %s", (dep["b_id"],))
        except mysql.connector.Error as err:
            if err.errno != errorcode.ER_ROW_IS_REFERENCED_2:
                raise
            n = query("SELECT COUNT(*) AS n FROM Employee WHERE dep_id = %s", (dep_id,), one=True)["n"]
            raise ValueError(f"{dep['dep_name']} can't be deleted while {n} employee(s) work in it. "
                             "Move them to another department first.")
        return f"Deleted {dep['dep_name']} and its budget."
    return run_action(action, "Department deleted.", "departments.index")


# ---------------------------------------------------------------------------
# Subscriptions (+ has3 department links)
# ---------------------------------------------------------------------------

def read_subscription():
    f = Form(request.form)
    data = {
        "sub_category": f.text("sub_category", "Service", max_len=100),
        "payment_method": f.choice("payment_method", "Payment method", SUB_METHODS),
    }
    dep_ids = []
    for raw in request.form.getlist("dep_ids"):
        try:
            dep_ids.append(int(raw))
        except ValueError:
            f.errors.append("Departments contain an invalid value.")
    if not dep_ids:
        f.errors.append("Choose at least one department that uses this subscription.")
    data["dep_ids"] = sorted(set(dep_ids))
    f.check()
    return data


def link_departments(cur, sub_id, dep_ids):
    cur.execute("DELETE FROM has3 WHERE sub_id = %s", (sub_id,))
    for dep_id in dep_ids:
        cur.execute("INSERT INTO has3 (dep_id, sub_id) VALUES (%s, %s)", (dep_id, sub_id))


@bp.route("/subscriptions/create", methods=["POST"])
def create_subscription():
    def action():
        d = read_subscription()
        with transaction() as cur:
            sub_id = next_id(cur, "Subscription", "sub_id")
            cur.execute("INSERT INTO Subscription (sub_id, sub_category, payment_method) "
                        "VALUES (%s, %s, %s)", (sub_id, d["sub_category"], d["payment_method"]))
            link_departments(cur, sub_id, d["dep_ids"])
        return f"Added the {d['sub_category']} subscription."
    return run_action(action, "Subscription added.", "departments.index")


@bp.route("/subscriptions/<int:sub_id>/update", methods=["POST"])
def update_subscription(sub_id):
    def action():
        d = read_subscription()
        with transaction() as cur:
            cur.execute("SELECT 1 FROM Subscription WHERE sub_id = %s", (sub_id,))
            if not cur.fetchone():
                raise ValueError(f"Subscription #{sub_id} no longer exists.")
            cur.execute("UPDATE Subscription SET sub_category = %s, payment_method = %s "
                        "WHERE sub_id = %s", (d["sub_category"], d["payment_method"], sub_id))
            link_departments(cur, sub_id, d["dep_ids"])
        return f"Saved changes to {d['sub_category']}."
    return run_action(action, "Subscription updated.", "departments.index")


@bp.route("/subscriptions/<int:sub_id>/delete", methods=["POST"])
def delete_subscription(sub_id):
    def action():
        with transaction() as cur:
            cur.execute("SELECT sub_category FROM Subscription WHERE sub_id = %s", (sub_id,))
            row = cur.fetchone()
            if not row:
                raise ValueError(f"Subscription #{sub_id} no longer exists.")
            cur.execute("DELETE FROM Subscription WHERE sub_id = %s", (sub_id,))
        return f"Deleted the {row['sub_category']} subscription."
    return run_action(action, "Subscription deleted.", "departments.index")
