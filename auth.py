"""Authentication for Drori Cars.

There is no self-registration: the four family accounts are created by `seed.py`
and each one activates itself once, through a single-use invite link that the
admin (Uzi) generates. Failed logins lock an account for a while so the login
form cannot be brute-forced.
"""

import re
import secrets
from functools import wraps

from flask import abort, current_app
from flask_login import LoginManager, current_user

from db import User, db

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.session_protection = "strong"
# The login form speaks for itself; Flask-Login's default English notice would
# leak an untranslated string onto a Hebrew page.
login_manager.login_message = None

MIN_PASSWORD_LENGTH = 8


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return current_app.login_manager.unauthorized()
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapper


def new_invite_token():
    return secrets.token_urlsafe(32)


# Letters and digits that cannot be confused with each other when read off a
# screen and typed on a phone: no 0/O, 1/l/I, 5/S, 8/B.
_READABLE_ALPHABET = "abcdefghijkmnpqrstuvwxyz234679"


def generate_password(groups=3, size=4):
    """A random, readable starter password such as 'kfum-7pqz-mr34'.

    Always contains both letters and digits, so it satisfies the same policy
    the web form enforces.
    """
    while True:
        chunks = [
            "".join(secrets.choice(_READABLE_ALPHABET) for _ in range(size)) for _ in range(groups)
        ]
        candidate = "-".join(chunks)
        if re.search(r"[a-z]", candidate) and re.search(r"\d", candidate):
            return candidate


def password_problem(password, confirm, lang="he"):
    """Return a translated error string, or None when the password is acceptable."""
    from modules import translate

    if not password or len(password) < MIN_PASSWORD_LENGTH:
        return translate("setpw_short", lang, n=MIN_PASSWORD_LENGTH)
    if password != confirm:
        return translate("setpw_mismatch", lang)
    if not (re.search(r"[A-Za-z֐-׿]", password) and re.search(r"\d", password)):
        return translate("setpw_weak", lang)
    return None
