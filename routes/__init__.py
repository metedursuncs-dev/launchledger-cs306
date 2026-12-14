"""Blueprints (one per page) and the shared action helper they use."""
import mysql.connector
from flask import flash, redirect, request, url_for
from pymongo.errors import PyMongoError

from db import friendly_mysql_error
from utils import FormErrors


def back_url(default_endpoint):
    """Return to the page (with its filters) the form was submitted from."""
    nxt = request.form.get("next", "")
    if nxt.startswith("/") and not nxt.startswith("//"):
        return nxt
    return url_for(default_endpoint)


def run_action(action, success_message, default_endpoint):
    """Run a create/update/delete callable and flash the outcome.

    `action` may return a string to override the success message, or raise
    FormErrors / mysql.connector.Error / PyMongoError / ValueError to report a problem.
    """
    try:
        result = action()
        flash(result or success_message, "success")
    except FormErrors as exc:
        flash({"title": "Please fix the following:", "items": exc.errors}, "danger")
    except ValueError as exc:
        flash(str(exc), "danger")
    except mysql.connector.Error as exc:
        flash(friendly_mysql_error(exc), "danger")
    except PyMongoError:
        flash("Can't reach MongoDB. Check that it is running and MONGO_URI in .env is "
              "correct, then try again.", "danger")
    return redirect(back_url(default_endpoint))
