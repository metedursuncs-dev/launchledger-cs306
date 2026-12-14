"""Employees page (MySQL): Employee CRUD with role / department lookups.

Expense_Request.emp_id and Approval.emp_id have no ON DELETE CASCADE, so a
delete can fail with MySQL error 1451. We catch it and explain why.
"""
import mysql.connector
from flask import Blueprint, render_template, request
from mysql.connector import errorcode

from db import next_id, query, transaction
from routes import run_action
from utils import Form, arg_int

bp = Blueprint("employees", __name__, url_prefix="/employees")


def lookups():
    roles = query("SELECT role_id, role_name FROM Role ORDER BY role_name")
    departments = query("SELECT dep_id, dep_name FROM Department ORDER BY dep_name")
    return roles, departments


@bp.route("/")
def index():
    q = request.args.get("q", "").strip()
    dep_id = arg_int(request.args, "dep_id")
    role_id = arg_int(request.args, "role_id")

    sql = """
        SELECT e.emp_id, e.emp_name, e.emp_email, e.role_id, e.dep_id,
               r.role_name, d.dep_name,
               (SELECT COUNT(*) FROM Expense_Request er WHERE er.emp_id = e.emp_id) AS requests,
               (SELECT COUNT(*) FROM Approval a WHERE a.emp_id = e.emp_id) AS approvals
        FROM Employee e
        JOIN Role r ON r.role_id = e.role_id
        JOIN Department d ON d.dep_id = e.dep_id
        WHERE 1 = 1
    """
    params = []
    if q:
        sql += " AND (e.emp_name LIKE %s OR e.emp_email LIKE %s)"
        params += [f"%{q}%", f"%{q}%"]
    if dep_id:
        sql += " AND e.dep_id = %s"
        params.append(dep_id)
    if role_id:
        sql += " AND e.role_id = %s"
        params.append(role_id)
    sql += " ORDER BY e.emp_id"

    roles, departments = lookups()
    return render_template("employees/index.html", employees=query(sql, params),
                           roles=roles, departments=departments,
                           filters={"q": q, "dep_id": dep_id, "role_id": role_id})


def read_form():
    f = Form(request.form)
    data = {
        "emp_name": f.text("emp_name", "Name", max_len=100),
        "emp_email": f.email("emp_email", "Email"),
        "role_id": f.integer("role_id", "Role"),
        "dep_id": f.integer("dep_id", "Department"),
    }
    f.check()
    return data


def email_taken(cur, email, exclude_id=None):
    if not email:
        return False
    cur.execute("SELECT emp_id FROM Employee WHERE emp_email = %s AND emp_id <> %s",
                (email, exclude_id or 0))
    return cur.fetchone() is not None


@bp.route("/create", methods=["POST"])
def create():
    def action():
        d = read_form()
        with transaction() as cur:
            if email_taken(cur, d["emp_email"]):
                raise ValueError(f"{d['emp_email']} already belongs to another employee.")
            new_id = next_id(cur, "Employee", "emp_id")
            cur.execute(
                "INSERT INTO Employee (emp_id, emp_name, emp_email, role_id, dep_id) "
                "VALUES (%s, %s, %s, %s, %s)",
                (new_id, d["emp_name"], d["emp_email"], d["role_id"], d["dep_id"]))
        return f"Added {d['emp_name']} as employee #{new_id}."
    return run_action(action, "Employee added.", "employees.index")


@bp.route("/<int:emp_id>/update", methods=["POST"])
def update(emp_id):
    def action():
        d = read_form()
        with transaction() as cur:
            if email_taken(cur, d["emp_email"], emp_id):
                raise ValueError(f"{d['emp_email']} already belongs to another employee.")
            cur.execute(
                "UPDATE Employee SET emp_name = %s, emp_email = %s, role_id = %s, dep_id = %s "
                "WHERE emp_id = %s",
                (d["emp_name"], d["emp_email"], d["role_id"], d["dep_id"], emp_id))
            if cur.rowcount == 0:
                cur.execute("SELECT 1 FROM Employee WHERE emp_id = %s", (emp_id,))
                if not cur.fetchone():
                    raise ValueError(f"Employee #{emp_id} no longer exists.")
                return f"No changes to {d['emp_name']}."
        return f"Saved changes to {d['emp_name']}."
    return run_action(action, "Employee updated.", "employees.index")


@bp.route("/<int:emp_id>/delete", methods=["POST"])
def delete(emp_id):
    def action():
        emp = query("SELECT emp_name FROM Employee WHERE emp_id = %s", (emp_id,), one=True)
        if not emp:
            raise ValueError(f"Employee #{emp_id} no longer exists.")
        try:
            with transaction() as cur:
                cur.execute("DELETE FROM Employee WHERE emp_id = %s", (emp_id,))
        except mysql.connector.Error as err:
            if err.errno != errorcode.ER_ROW_IS_REFERENCED_2:
                raise
            # No ON DELETE CASCADE on Expense_Request.emp_id / Approval.emp_id.
            counts = query(
                "SELECT (SELECT COUNT(*) FROM Expense_Request WHERE emp_id = %s) AS requests, "
                "(SELECT COUNT(*) FROM Approval WHERE emp_id = %s) AS approvals",
                (emp_id, emp_id), one=True)
            parts = []
            if counts["requests"]:
                parts.append(f"{counts['requests']} expense request(s)")
            if counts["approvals"]:
                parts.append(f"{counts['approvals']} approval decision(s)")
            raise ValueError(
                f"{emp['emp_name']} can't be deleted because they are linked to "
                f"{' and '.join(parts) or 'other records'}. Reassign or delete those first; "
                "the company keeps who requested and approved every expense.")
        return f"Deleted {emp['emp_name']}."
    return run_action(action, "Employee deleted.", "employees.index")
