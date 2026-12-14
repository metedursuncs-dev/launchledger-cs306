"""Request comments page (MongoDB): CRUD on the expense_comments collection.

Each document is one comment in the discussion thread of an Expense_Request.
It links to MySQL through er_id (and to the author through author.emp_id);
both are checked against MySQL before a comment is saved.

Document shape:
    {
      _id:        ObjectId,
      er_id:      int,                         # Expense_Request.er_id (MySQL)
      author:     {emp_id: int, name: str},    # snapshot of Employee
      kind:       "note" | "question" | "flag",
      body:       str,
      tags:       [str],
      created_at: datetime,
      updated_at: datetime | null
    }
"""
import re
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from flask import Blueprint, render_template, request
from pymongo.errors import PyMongoError

from db import comments_collection, query
from routes import run_action
from utils import Form, FormErrors, arg_int

bp = Blueprint("comments", __name__, url_prefix="/comments")

KINDS = {"note": "Note", "question": "Question", "flag": "Flag"}
MAX_BODY = 1000


@bp.route("/")
def index():
    a = request.args
    f = {
        "q": a.get("q", "").strip(),
        "er_id": arg_int(a, "er_id"),
        "author_id": arg_int(a, "author_id"),
        "kind": a.get("kind", "") if a.get("kind") in KINDS else "",
        "tag": a.get("tag", "").strip().lower(),
        "sort": "oldest" if a.get("sort") == "oldest" else "newest",
    }
    mongo_filter = {}
    if f["q"]:
        mongo_filter["body"] = {"$regex": re.escape(f["q"]), "$options": "i"}
    if f["er_id"]:
        mongo_filter["er_id"] = f["er_id"]
    if f["author_id"]:
        mongo_filter["author.emp_id"] = f["author_id"]
    if f["kind"]:
        mongo_filter["kind"] = f["kind"]
    if f["tag"]:
        mongo_filter["tags"] = f["tag"]

    requests_ = query("""
        SELECT er.er_id, er.description, er.er_amount, er.er_status, e.emp_name
        FROM Expense_Request er JOIN Employee e ON e.emp_id = er.emp_id
        ORDER BY er.er_id DESC""")
    employees = query("SELECT emp_id, emp_name FROM Employee ORDER BY emp_name")
    request_map = {r["er_id"]: r for r in requests_}

    mongo_error = None
    comments, tags, total = [], [], 0
    try:
        col = comments_collection()
        direction = 1 if f["sort"] == "oldest" else -1
        comments = list(col.find(mongo_filter).sort("created_at", direction))
        tags = sorted(t for t in col.distinct("tags") if t)
        total = col.count_documents({})
    except PyMongoError:
        mongo_error = ("Can't reach MongoDB, so comments can't be shown. Start MongoDB "
                       "and check MONGO_URI in .env.")

    # Group into one thread per expense request, keeping the chosen order.
    threads = {}
    for c in comments:
        threads.setdefault(c["er_id"], []).append(c)

    return render_template("comments/index.html", threads=threads, request_map=request_map,
                           requests=requests_, employees=employees, kinds=KINDS, tags=tags,
                           filters=f, shown=len(comments), total=total,
                           mongo_error=mongo_error, max_body=MAX_BODY)


def read_common(f):
    kind = f.choice("kind", "Type", list(KINDS))
    body = f.text("body", "Comment", max_len=MAX_BODY)
    tags = []
    for raw in (request.form.get("tags") or "").split(","):
        tag = raw.strip().lower()
        if not tag:
            continue
        if len(tag) > 30:
            f.errors.append(f"Tag '{tag[:30]}…' is longer than 30 characters.")
        elif not re.fullmatch(r"[\w\- ]+", tag):
            f.errors.append(f"Tag '{tag}' can only contain letters, numbers, spaces and dashes.")
        elif tag not in tags:
            tags.append(tag)
    if len(tags) > 5:
        f.errors.append("Use at most 5 tags.")
    return kind, body, tags


def object_id(comment_id):
    try:
        return ObjectId(comment_id)
    except (InvalidId, TypeError):
        raise ValueError("That comment id isn't valid.")


@bp.route("/create", methods=["POST"])
def create():
    def action():
        f = Form(request.form)
        er_id = f.integer("er_id", "Expense request")
        author_id = f.integer("author_id", "Written by")
        kind, body, tags = read_common(f)
        f.check()
        # Cross-database checks: the request and the author must exist in MySQL.
        if not query("SELECT 1 FROM Expense_Request WHERE er_id = %s", (er_id,), one=True):
            raise FormErrors([f"Expense request #{er_id} doesn't exist."])
        author = query("SELECT emp_id, emp_name FROM Employee WHERE emp_id = %s",
                       (author_id,), one=True)
        if not author:
            raise FormErrors([f"Employee #{author_id} doesn't exist."])
        comments_collection().insert_one({
            "er_id": er_id,
            "author": {"emp_id": author["emp_id"], "name": author["emp_name"]},
            "kind": kind,
            "body": body,
            "tags": tags,
            "created_at": datetime.now(timezone.utc),
            "updated_at": None,
        })
        return f"Posted a {KINDS[kind].lower()} on request #{er_id}."
    return run_action(action, "Comment posted.", "comments.index")


@bp.route("/<comment_id>/update", methods=["POST"])
def update(comment_id):
    def action():
        oid = object_id(comment_id)
        f = Form(request.form)
        kind, body, tags = read_common(f)
        f.check()
        result = comments_collection().update_one(
            {"_id": oid},
            {"$set": {"kind": kind, "body": body, "tags": tags,
                      "updated_at": datetime.now(timezone.utc)}})
        if result.matched_count == 0:
            raise ValueError("That comment no longer exists.")
        return "Saved changes to the comment."
    return run_action(action, "Comment updated.", "comments.index")


@bp.route("/<comment_id>/delete", methods=["POST"])
def delete(comment_id):
    def action():
        result = comments_collection().delete_one({"_id": object_id(comment_id)})
        if result.deleted_count == 0:
            raise ValueError("That comment no longer exists.")
        return "Deleted the comment."
    return run_action(action, "Comment deleted.", "comments.index")
