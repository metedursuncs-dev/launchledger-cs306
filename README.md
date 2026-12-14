# LaunchLedger — CS306 Project Part 1 (Group 15)

LaunchLedger is a web application for startups to track expense requests, approvals,
payments, receipts, department budgets and subscriptions. Relational data lives in
**MySQL**; the discussion comments people leave on expense requests live in **MongoDB**.

Group members: Eren Bayhan, Doğukan Bayhan, Defne Işık, Mete Dursun

---

## Database design

### Relational part (MySQL)
The schema is the Phase 2 schema, unchanged (`database/mysql_init.sql`): Role, Budget,
Department, Employee, Invester, contacts, Payments, Receipts, Subscription, has3,
paid_by2, allocated_from, Expense_Request, paid_by, Approval.

The schema has no `AUTO_INCREMENT`, so the application assigns new ids as `MAX(id) + 1`
inside the same transaction as the insert.

### NoSQL component (MongoDB)
Comments on an expense request are free-form, grow over time, carry a variable number
of tags and are always read together as one thread. That fits a document store better
than a new relational table.

- **Database:** `launchledger`
- **Collection:** `expense_comments`, one document per comment

```json
{
  "_id":        ObjectId,
  "er_id":      12,                                   // Expense_Request.er_id in MySQL
  "author":     { "emp_id": 6, "name": "Emre Çelik" }, // embedded snapshot of the Employee
  "kind":       "flag",                               // "note" | "question" | "flag"
  "body":       "Missing the vendor quote. Attach it before this can be approved.",
  "tags":       ["missing-document", "urgent"],       // array of strings, at most 5
  "created_at": ISODate("2026-12-11T14:20:00Z"),
  "updated_at": null                                  // ISODate after an edit
}
```

- **Indexes:** `{ er_id: 1, created_at: -1 }` for loading a thread, and a text index on `body`.
- **Link to MySQL:** `er_id` and `author.emp_id` are checked against MySQL before a
  comment is saved. Deleting an expense request also deletes its comments.
- **Sample data:** `database/mongo_seed.json`, 15 comments on 9 requests (MongoDB Extended JSON).

---

## Implementation

| Layer | Technology |
|---|---|
| Backend | Python 3, Flask (one Blueprint per page, in `routes/`) |
| Relational DB | MySQL 8, `mysql-connector-python` (`db.py`: `query`, `transaction`) |
| NoSQL DB | MongoDB, `pymongo` (`db.py`: `comments_collection`) |
| Frontend | Jinja2 templates, Bootstrap 5, custom theme in `static/css/style.css`, `static/js/main.js` |
| Config | `.env` read by `python-dotenv` (`config.py`) |

How a request works: the page sends a form (`POST /<page>/create`, `/<id>/update`,
`/<id>/delete`). The route validates the input on the server (`utils.py`), writes to
MySQL inside a transaction or to MongoDB, flashes a success or error message and
redirects back to the list with the same filters. Inputs are also checked in the
browser before submitting. Every delete asks for confirmation first.

Database errors are turned into readable messages. For example, `Expense_Request.emp_id`
and `Approval.emp_id` have no `ON DELETE CASCADE`, so deleting an employee who has
requests or approvals fails with MySQL error 1451. The app catches it and says how many
requests and approvals block the delete. Departments that still have employees are
handled the same way.

### Pages

| Page | Database | Create / Read / Update / Delete | Search and filter |
|---|---|---|---|
| Employees | MySQL | Employee | name or email, department, role |
| Expense requests | MySQL | Expense_Request, plus its Approval (decide, change, withdraw) | text, status, category, requester, date range |
| Payments | MySQL | Payments, plus its Receipt | text, method, investor, has receipt, date range |
| Departments | MySQL | Department with its Budget; Subscription with its departments (has3) | name, minimum budget; service, method, department |
| Request comments | MongoDB | expense_comments documents | text, request, author, type, tag, sort order |

The Overview page shows pending requests and budget use per department.

---

## Setup instructions

Requirements: Python 3.10+, MySQL 8 and MongoDB 6+ running locally (or a MongoDB Atlas URI).

1. Install the Python packages:
   ```
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in your MySQL user and password
   (and `MONGO_URI` if MongoDB is not on `localhost:27017`).
3. Create both databases with their sample data. **This drops and recreates the
   `LaunchLedger` MySQL database and the `expense_comments` collection.**
   ```
   python init_db.py
   ```
   Alternatives: `mysql -u root -p < database/mysql_init.sql`, and
   `mongoimport --db launchledger --collection expense_comments --jsonArray --file database/mongo_seed.json`.
4. Start the app and open http://127.0.0.1:5000
   ```
   python app.py
   ```

---

## Individual contributions

| Member | Page(s) | Functionality |
|---|---|---|
| Defne Işık | Employees | Employee CRUD, search/filter, FK-protected delete |
| Mete Dursun | Expense requests | Expense_Request CRUD, Approval decisions, filters |
| Mete Dursun | Request comments (MongoDB) | MongoDB collection design, comments CRUD, filters, link to Expense_Request |
| Eren Bayhan | Payments | Payments CRUD with receipts, filters |
| Doğukan Bayhan | Departments | Department + Budget CRUD, Subscription CRUD |

---

## Project structure

```
app.py               Flask app, dashboard, template filters
config.py            settings from .env
db.py                MySQL and MongoDB helpers
utils.py             server-side form validation
init_db.py           creates both databases with sample data
routes/              one Blueprint per page
templates/           Jinja2 templates (base layout + one folder per page)
static/              theme CSS and client-side JS
database/            mysql_init.sql, mongo_seed.json
screenshots/         test screenshots
```
