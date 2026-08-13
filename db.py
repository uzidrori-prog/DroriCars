"""Database models for Drori Cars.

All datetimes that describe a booking (start_at / end_at) are stored as NAIVE
local Israel time (Asia/Jerusalem). The blocking rules are expressed in local
wall-clock time, so keeping bookings in the same frame avoids a whole class of
DST bugs. Bookkeeping columns (created_at, last_login_at, ...) are also local.
"""

from datetime import datetime, timedelta
from hashlib import sha256

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import MetaData
from werkzeug.security import check_password_hash, generate_password_hash

# Named constraints so SQLite ALTERs stay possible if the schema ever grows.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

db = SQLAlchemy(metadata=MetaData(naming_convention=NAMING_CONVENTION))

MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(32), unique=True, nullable=False, index=True)
    name_he = db.Column(db.String(64), nullable=False)
    name_en = db.Column(db.String(64), nullable=False)
    color = db.Column(db.String(16), nullable=False, default="#3f6fb5")
    is_admin = db.Column(db.Boolean, nullable=False, default=False)

    password_hash = db.Column(db.String(255))
    # One-time invite / reset token. Only the SHA-256 digest is stored.
    invite_hash = db.Column(db.String(64))
    invite_expires_at = db.Column(db.DateTime)

    failed_logins = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime)
    last_login_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    bookings = db.relationship("Booking", back_populates="user", cascade="all, delete-orphan")

    # -- naming -------------------------------------------------------
    def name(self, lang="he"):
        return self.name_he if lang == "he" else self.name_en

    # -- passwords ----------------------------------------------------
    @property
    def has_password(self):
        return bool(self.password_hash)

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)
        self.invite_hash = None
        self.invite_expires_at = None
        self.failed_logins = 0
        self.locked_until = None

    def check_password(self, raw):
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, raw)

    # -- lockout ------------------------------------------------------
    @property
    def is_locked(self):
        return bool(self.locked_until and self.locked_until > datetime.now())

    def register_failed_login(self):
        self.failed_logins = (self.failed_logins or 0) + 1
        if self.failed_logins >= MAX_FAILED_LOGINS:
            self.locked_until = datetime.now() + timedelta(minutes=LOCKOUT_MINUTES)
            self.failed_logins = 0

    def register_successful_login(self):
        self.failed_logins = 0
        self.locked_until = None
        self.last_login_at = datetime.now()

    # -- invite tokens -------------------------------------------------
    def issue_invite(self, raw_token, valid_days=7):
        self.invite_hash = hash_token(raw_token)
        self.invite_expires_at = datetime.now() + timedelta(days=valid_days)

    def invite_is_valid(self, raw_token):
        if not self.invite_hash or not self.invite_expires_at:
            return False
        if self.invite_expires_at < datetime.now():
            return False
        return compare_digest_str(self.invite_hash, hash_token(raw_token))

    def __repr__(self):
        return f"<User {self.username}>"


class Car(db.Model):
    __tablename__ = "cars"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    name_he = db.Column(db.String(64), nullable=False)
    name_en = db.Column(db.String(64), nullable=False)
    # 1 = preferred car. Auto-assignment always tries the lowest priority first.
    priority = db.Column(db.Integer, nullable=False, default=99)
    color = db.Column(db.String(16), nullable=False, default="#3f6fb5")
    active = db.Column(db.Boolean, nullable=False, default=True)

    bookings = db.relationship("Booking", back_populates="car", cascade="all, delete-orphan")

    def name(self, lang="he"):
        return self.name_he if lang == "he" else self.name_en

    @property
    def is_main(self):
        return self.priority == 1

    def __repr__(self):
        return f"<Car {self.code}>"


class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    car_id = db.Column(db.Integer, db.ForeignKey("cars.id"), nullable=False, index=True)

    start_at = db.Column(db.DateTime, nullable=False, index=True)
    end_at = db.Column(db.DateTime, nullable=False, index=True)
    note = db.Column(db.String(200))

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)

    user = db.relationship("User", back_populates="bookings")
    car = db.relationship("Car", back_populates="bookings")

    @property
    def duration(self):
        return self.end_at - self.start_at

    @property
    def is_past(self):
        return self.end_at <= datetime.now()

    @property
    def is_active_now(self):
        return self.start_at <= datetime.now() < self.end_at

    def __repr__(self):
        return f"<Booking {self.id} car={self.car_id} {self.start_at}>"


def hash_token(raw):
    return sha256(raw.encode("utf-8")).hexdigest()


def compare_digest_str(a, b):
    from hmac import compare_digest

    return compare_digest(a.encode("utf-8"), b.encode("utf-8"))
