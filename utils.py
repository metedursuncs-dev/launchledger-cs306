"""Small input-validation helpers shared by all pages (server-side checks)."""
import re
from datetime import date, datetime

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class FormErrors(Exception):
    """Raised with a list of messages when submitted form data is invalid."""

    def __init__(self, errors):
        super().__init__("; ".join(errors))
        self.errors = errors


class Form:
    """Collects cleaned values and error messages from request.form."""

    def __init__(self, data):
        self.data = data
        self.errors = []

    def text(self, name, label, required=True, max_len=100):
        value = (self.data.get(name) or "").strip()
        if not value:
            if required:
                self.errors.append(f"{label} is required.")
            return None
        if len(value) > max_len:
            self.errors.append(f"{label} must be at most {max_len} characters.")
        return value

    def email(self, name, label, required=False):
        value = self.text(name, label, required=required, max_len=150)
        if value and not EMAIL_RE.match(value):
            self.errors.append(f"{label} must be a valid email address, like name@company.com.")
        return value

    def integer(self, name, label, required=True):
        raw = (self.data.get(name) or "").strip()
        if not raw:
            if required:
                self.errors.append(f"{label} is required.")
            return None
        try:
            return int(raw)
        except ValueError:
            self.errors.append(f"{label} must be a whole number.")
            return None

    def amount(self, name, label, required=True):
        raw = (self.data.get(name) or "").strip().replace(",", ".")
        if not raw:
            if required:
                self.errors.append(f"{label} is required.")
            return None
        try:
            value = round(float(raw), 2)
        except ValueError:
            self.errors.append(f"{label} must be a number.")
            return None
        if value <= 0:
            self.errors.append(f"{label} must be greater than zero.")
        elif value > 100_000_000:
            self.errors.append(f"{label} is too large.")
        return value

    def date(self, name, label, required=True, not_future=False):
        raw = (self.data.get(name) or "").strip()
        if not raw:
            if required:
                self.errors.append(f"{label} is required.")
            return None
        try:
            value = datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            self.errors.append(f"{label} must be a date (YYYY-MM-DD).")
            return None
        if not_future and value > date.today():
            self.errors.append(f"{label} can't be in the future.")
        return value

    def choice(self, name, label, choices, required=True):
        value = (self.data.get(name) or "").strip()
        if not value:
            if required:
                self.errors.append(f"{label} is required.")
            return None
        if value not in choices:
            self.errors.append(f"{label} must be one of: {', '.join(choices)}.")
            return None
        return value

    def check(self):
        if self.errors:
            raise FormErrors(self.errors)


def arg_int(args, name):
    """Read an optional integer filter from the query string."""
    try:
        return int(args.get(name, ""))
    except ValueError:
        return None
