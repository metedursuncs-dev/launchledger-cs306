"""LaunchLedger web app - Flask entry point.

Run:  python app.py   then open http://127.0.0.1:5000
"""
from datetime import date

import mysql.connector
from flask import Flask, render_template
from pymongo.errors import PyMongoError

from config import Config
from db import comments_collection, friendly_mysql_error, query
from routes.comments import bp as comments_bp
from routes.departments import bp as departments_bp
from routes.employees import bp as employees_bp
from routes.expenses import bp as expenses_bp
from routes.payments import bp as payments_bp

app = Flask(__name__)
app.config.from_object(Config)

for blueprint in (employees_bp, expenses_bp, payments_bp, departments_bp, comments_bp):
    app.register_blueprint(blueprint)


@app.template_filter("money")
def money(value):
    if value is None:
        return "-"
    return f"₺{value:,.2f}"


@app.template_filter("day")
def day(value):
    if not value:
        return "-"
    return value.strftime("%d %b %Y")


@app.route("/")
def dashboard():
    stats = query(
        """
        SELECT
          (SELECT COUNT(*) FROM Employee) AS employees,
          (SELECT COUNT(*) FROM Expense_Request WHERE er_status = 'Pending') AS pending,
          (SELECT COALESCE(SUM(er_amount), 0) FROM Expense_Request WHERE er_status = 'Pending') AS pending_total,
          (SELECT COALESCE(SUM(p_amount), 0) FROM Payments) AS paid_total,
          (SELECT COUNT(*) FROM Payments p LEFT JOIN Receipts r ON r.p_id = p.p_id
             WHERE r.receipt_id IS NULL) AS missing_receipts
        """,
        one=True,
    )
    pending = query(
        """
        SELECT er.er_id, er.er_date, er.er_amount, er.er_category, er.description,
               e.emp_name, d.dep_name
        FROM Expense_Request er
        JOIN Employee e ON e.emp_id = er.emp_id
        JOIN Department d ON d.dep_id = e.dep_id
        WHERE er.er_status = 'Pending'
        ORDER BY er.er_date
        """
    )
    budgets = query(
        """
        SELECT d.dep_name, b.b_amount,
               COALESCE(SUM(p.p_amount), 0) AS spent
        FROM Department d
        JOIN Budget b ON b.b_id = d.b_id
        LEFT JOIN allocated_from af ON af.b_id = b.b_id
        LEFT JOIN Payments p ON p.p_id = af.p_id
        GROUP BY d.dep_id, d.dep_name, b.b_amount
        ORDER BY d.dep_name
        """
    )
    try:
        comment_count = comments_collection().count_documents({})
    except PyMongoError:
        comment_count = None
    return render_template("index.html", stats=stats, pending=pending,
                           budgets=budgets, comment_count=comment_count,
                           today=date.today())


@app.errorhandler(mysql.connector.Error)
def mysql_unavailable(err):
    return render_template("error.html", message=friendly_mysql_error(err)), 503


if __name__ == "__main__":
    app.run(debug=True)
