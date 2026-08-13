"""Drori Cars — the family car booking app.

Run locally:  FLASK_SECRET_KEY=dev python app.py   (http://127.0.0.1:9895)
"""

import os
from datetime import date, datetime, timedelta

import click
from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

import booking_rules as rules
from auth import (
    admin_required,
    generate_password,
    login_manager,
    new_invite_token,
    password_problem,
)
from db import Booking, Car, User, db
from modules import (
    DEFAULT_LANG,
    LANG_META,
    MAIN_CAR_CODE,
    SLOT_MINUTES,
    TRANSLATIONS,
    day_name,
    format_duration,
    format_when,
    now,
    parse_local,
    round_to_slot,
    to_input_value,
    today,
    translate,
    week_start,
    work_block_for_day,
)

load_dotenv()

DAY_PIXELS = 24 * 44  # height of one day column in the week grid


def create_app():
    app = Flask(__name__)

    is_production = os.environ.get("FLASK_ENV") == "production"
    secret = os.environ.get("FLASK_SECRET_KEY")
    if not secret:
        if is_production:
            raise RuntimeError("FLASK_SECRET_KEY must be set in production")
        secret = "dev-only-insecure-key"

    app.config.update(
        SECRET_KEY=secret,
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL", "sqlite:///app.db"),
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
        # Distinct cookie names: when this app is mounted under vint-age.co.il
        # (at /cars/), a cookie called plain "session" would collide with the
        # VINT-AGE store's own session cookie on the shared domain.
        SESSION_COOKIE_NAME="drori_session",
        REMEMBER_COOKIE_NAME="drori_remember",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=is_production,
        REMEMBER_COOKIE_HTTPONLY=True,
        REMEMBER_COOKIE_SAMESITE="Lax",
        REMEMBER_COOKIE_SECURE=is_production,
        REMEMBER_COOKIE_DURATION=timedelta(days=30),
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        WTF_CSRF_TIME_LIMIT=None,
        MAX_CONTENT_LENGTH=1 * 1024 * 1024,
    )

    if is_production:
        # nginx sits in front and terminates TLS. x_prefix honours the
        # X-Forwarded-Prefix header so the app can also be mounted on a path
        # (https://vint-age.co.il/cars/) and still build correct URLs.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    db.init_app(app)
    login_manager.init_app(app)
    CSRFProtect(app)

    with app.app_context():
        db.create_all()

    register_i18n(app)
    register_routes(app)
    register_errors(app)
    register_cli(app)

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
        )
        if is_production:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    return app


# ---------------------------------------------------------------------------
# i18n plumbing
# ---------------------------------------------------------------------------


def current_lang():
    lang = session.get("lang")
    return lang if lang in TRANSLATIONS else DEFAULT_LANG


def register_i18n(app):
    @app.context_processor
    def inject_i18n():
        lang = current_lang()
        meta = LANG_META[lang]
        return {
            "lang": lang,
            "dir": meta["dir"],
            "bootstrap_css": meta["bootstrap"],
            "other_langs": [(code, m["name"]) for code, m in LANG_META.items() if code != lang],
            "t": lambda key, **kw: translate(key, lang, **kw),
            "day_name": lambda d, short=False: day_name(d, lang, short),
            "format_when": lambda s, e: format_when(s, e, lang),
            "format_duration": lambda delta: format_duration(delta, lang),
            "today_date": today(),
            "current_year": today().year,
            "main_car_code": MAIN_CAR_CODE,
        }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


def register_routes(app):
    @app.get("/health")
    def health():
        return {"status": "ok"}, 200

    @app.get("/lang/<code>")
    def set_lang(code):
        if code in TRANSLATIONS:
            session["lang"] = code
        return redirect(request.referrer or url_for("calendar"))

    # -- auth ----------------------------------------------------------
    @app.route("/login", methods=["GET", "POST"])
    def login():
        lang = current_lang()
        if current_user.is_authenticated:
            return redirect(url_for("calendar"))

        if request.method == "POST":
            username = (request.form.get("username") or "").strip().lower()
            password = request.form.get("password") or ""
            remember = bool(request.form.get("remember"))
            user = User.query.filter_by(username=username).first()

            if user and user.is_locked:
                minutes = max(1, int((user.locked_until - now()).total_seconds() // 60) + 1)
                flash(translate("login_locked", lang, minutes=minutes), "danger")
            elif user and not user.has_password:
                flash(translate("login_no_password", lang), "warning")
            elif user and user.check_password(password):
                user.register_successful_login()
                db.session.commit()
                session.permanent = True
                login_user(user, remember=remember)
                app.logger.info("login ok user=%s", user.username)
                return redirect(safe_next() or url_for("calendar"))
            else:
                if user:
                    user.register_failed_login()
                    db.session.commit()
                app.logger.warning("login failed user=%s ip=%s", username, request.remote_addr)
                flash(translate("login_bad", lang), "danger")

        # Deliberately no user list here — the login page is public.
        return render_template("login.html")

    @app.post("/logout")
    @login_required
    def logout():
        logout_user()
        flash(translate("logged_out", current_lang()), "info")
        return redirect(url_for("login"))

    @app.route("/setup/<username>/<token>", methods=["GET", "POST"])
    def setup_password(username, token):
        lang = current_lang()
        user = User.query.filter_by(username=username.lower()).first()
        if user is None or not user.invite_is_valid(token):
            flash(translate("setpw_bad_token", lang), "danger")
            return redirect(url_for("login"))

        if request.method == "POST":
            password = request.form.get("password") or ""
            confirm = request.form.get("confirm") or ""
            problem = password_problem(password, confirm, lang)
            if problem:
                flash(problem, "danger")
            else:
                user.set_password(password)
                db.session.commit()
                flash(translate("setpw_done", lang), "success")
                return redirect(url_for("login"))

        return render_template("set_password.html", target=user, token=token)

    @app.route("/account", methods=["GET", "POST"])
    @login_required
    def account():
        lang = current_lang()
        if request.method == "POST":
            current = request.form.get("current") or ""
            password = request.form.get("password") or ""
            confirm = request.form.get("confirm") or ""
            if not current_user.check_password(current):
                flash(translate("change_pw_bad", lang), "danger")
            else:
                problem = password_problem(password, confirm, lang)
                if problem:
                    flash(problem, "danger")
                else:
                    current_user.set_password(password)
                    db.session.commit()
                    flash(translate("setpw_done", lang), "success")
                    return redirect(url_for("calendar"))
        return render_template("account.html")

    # -- calendar ------------------------------------------------------
    @app.get("/")
    @login_required
    def calendar():
        lang = current_lang()
        start = parse_date(request.args.get("week")) or today()
        start = week_start(start)
        end = start + timedelta(days=7)

        cars = Car.query.filter_by(active=True).order_by(Car.priority).all()
        bookings = (
            Booking.query.filter(
                Booking.start_at < datetime.combine(end, datetime.min.time()),
                Booking.end_at > datetime.combine(start, datetime.min.time()),
            )
            .order_by(Booking.start_at)
            .all()
        )

        days = build_week(start, cars, bookings, lang)
        return render_template(
            "calendar.html",
            days=days,
            cars=cars,
            hours=range(24),
            day_pixels=DAY_PIXELS,
            week_start_date=start,
            prev_week=start - timedelta(days=7),
            next_week=start + timedelta(days=7),
            this_week=week_start(today()),
            statuses=car_statuses(cars, lang),
            booking_count=len(bookings),
        )

    # -- booking -------------------------------------------------------
    @app.route("/book", methods=["GET", "POST"])
    @login_required
    def book():
        lang = current_lang()
        cars = Car.query.filter_by(active=True).order_by(Car.priority).all()
        form = {
            "car": request.form.get("car") or request.args.get("car") or MAIN_CAR_CODE,
            "start": request.form.get("start") or request.args.get("start") or "",
            "end": request.form.get("end") or request.args.get("end") or "",
            "note": (request.form.get("note") or "").strip(),
        }
        if not form["start"]:
            default_start = round_to_slot(now() + timedelta(minutes=SLOT_MINUTES))
            form["start"] = to_input_value(default_start)
            form["end"] = to_input_value(default_start + timedelta(hours=2))

        if request.method == "POST":
            start_at = parse_local(form["start"])
            end_at = parse_local(form["end"])
            try:
                rules.validate_range(start_at, end_at, lang)
                car = rules.resolve_car(cars, start_at, end_at, form["car"], lang=lang)
                booking = Booking(
                    user_id=current_user.id,
                    car_id=car.id,
                    start_at=start_at,
                    end_at=end_at,
                    note=form["note"][:200] or None,
                )
                db.session.add(booking)
                db.session.commit()
                flash(rules.success_message(car, booking, lang), "success")
                return redirect(url_for("calendar", week=booking.start_at.date().isoformat()))
            except rules.BookingError as exc:
                flash(exc.message, "danger")

        return render_template("book.html", cars=cars, form=form, booking=None)

    @app.route("/booking/<int:booking_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_booking(booking_id):
        lang = current_lang()
        booking = db.session.get(Booking, booking_id) or abort(404)
        if booking.user_id != current_user.id and not current_user.is_admin:
            flash(translate("err_not_yours", lang), "danger")
            return redirect(url_for("bookings"))

        cars = Car.query.filter_by(active=True).order_by(Car.priority).all()
        form = {
            "car": request.form.get("car") or booking.car.code,
            "start": request.form.get("start") or to_input_value(booking.start_at),
            "end": request.form.get("end") or to_input_value(booking.end_at),
            "note": (request.form.get("note") if request.method == "POST" else booking.note) or "",
        }

        if request.method == "POST":
            start_at = parse_local(form["start"])
            end_at = parse_local(form["end"])
            try:
                rules.validate_range(start_at, end_at, lang, allow_past=booking.is_past)
                car = rules.resolve_car(
                    cars, start_at, end_at, form["car"], exclude_id=booking.id, lang=lang
                )
                booking.car_id = car.id
                booking.start_at = start_at
                booking.end_at = end_at
                booking.note = form["note"].strip()[:200] or None
                db.session.commit()
                flash(translate("ok_updated", lang), "success")
                return redirect(url_for("bookings"))
            except rules.BookingError as exc:
                flash(exc.message, "danger")

        return render_template("book.html", cars=cars, form=form, booking=booking)

    @app.post("/booking/<int:booking_id>/delete")
    @login_required
    def delete_booking(booking_id):
        lang = current_lang()
        booking = db.session.get(Booking, booking_id) or abort(404)
        if booking.user_id != current_user.id and not current_user.is_admin:
            flash(translate("err_not_yours", lang), "danger")
            return redirect(url_for("bookings"))
        db.session.delete(booking)
        db.session.commit()
        flash(translate("ok_deleted", lang), "info")
        return redirect(request.form.get("back") or url_for("bookings"))

    @app.get("/bookings")
    @login_required
    def bookings():
        scope = request.args.get("scope", "mine")
        query = Booking.query
        if scope == "mine":
            query = query.filter(Booking.user_id == current_user.id)
        moment = now()
        upcoming = query.filter(Booking.end_at > moment).order_by(Booking.start_at).all()
        past = (
            query.filter(Booking.end_at <= moment)
            .order_by(Booking.start_at.desc())
            .limit(50)
            .all()
        )
        return render_template("bookings.html", upcoming=upcoming, past=past, scope=scope)

    # -- admin ---------------------------------------------------------
    @app.get("/admin/users")
    @admin_required
    def admin_users():
        return render_template(
            "admin_users.html",
            users=User.query.order_by(User.id).all(),
            invite_link=session.pop("invite_link", None),
            invite_name=session.pop("invite_name", None),
        )

    @app.post("/admin/users/<int:user_id>/invite")
    @admin_required
    def admin_invite(user_id):
        user = db.session.get(User, user_id) or abort(404)
        token = new_invite_token()
        user.issue_invite(token)
        db.session.commit()
        session["invite_link"] = url_for(
            "setup_password", username=user.username, token=token, _external=True
        )
        session["invite_name"] = user.name(current_lang())
        return redirect(url_for("admin_users"))

    @app.post("/admin/users/<int:user_id>/unlock")
    @admin_required
    def admin_unlock(user_id):
        user = db.session.get(User, user_id) or abort(404)
        user.failed_logins = 0
        user.locked_until = None
        db.session.commit()
        flash(translate("users_unlocked", current_lang()), "success")
        return redirect(url_for("admin_users"))


def register_errors(app):
    @app.errorhandler(403)
    def forbidden(_):
        return render_template("error.html", code=403, title_key="403_title", body_key="403_body"), 403

    @app.errorhandler(404)
    def not_found(_):
        return render_template("error.html", code=404, title_key="404_title", body_key="404_body"), 404


def register_cli(app):
    @app.cli.command("init-db")
    def init_db():
        """Create tables and seed the family accounts and the two cars."""
        from seed import seed_all

        db.create_all()
        seed_all()
        print("Database ready.")

    @app.cli.command("invite")
    def invite():
        """Print a one-time password-setup link for a user."""
        username = input("username (uzi/keren/lior/alma): ").strip().lower()
        user = User.query.filter_by(username=username).first()
        if not user:
            print("No such user.")
            return
        token = new_invite_token()
        user.issue_invite(token)
        db.session.commit()
        base = os.environ.get("APP_BASE_URL", "http://127.0.0.1:9895").rstrip("/")
        print(f"{base}/setup/{user.username}/{token}")

    @app.cli.command("set-password")
    @click.argument("username", required=False)
    @click.option("--ask", is_flag=True, help="Type the password yourself instead of generating one.")
    def set_password(username, ask):
        """Set a password for one user, or a fresh random one for everyone.

        Use when the invite-link flow is not available (no HTTPS yet, or someone
        lost their link). Pass a username, or 'all' for every account.

        Without --ask a readable random password is generated and printed once;
        hand it over privately. With --ask you are prompted for the password,
        hidden as you type, so it never appears on screen, in your shell history
        or in the server's process list.
        """
        if username in (None, "all"):
            if ask:
                print("--ask sets one account at a time; name the user.")
                return
            targets = User.query.order_by(User.id).all()
        else:
            targets = User.query.filter_by(username=username.lower()).all()
            if not targets:
                print(f"No user named {username!r}.")
                return

        if ask:
            user = targets[0]
            chosen = click.prompt(
                f"New password for {user.username}", hide_input=True, confirmation_prompt=True
            )
            problem = password_problem(chosen, chosen)
            if problem:
                print(problem)
                return
            user.set_password(chosen)
            db.session.commit()
            print(f"Password updated for {user.username}. Not shown, not logged.")
            return

        for user in targets:
            password = generate_password()
            user.set_password(password)
            print(f"{user.username:<8} {password}")
        db.session.commit()

    @app.cli.command("list-users")
    def list_users():
        """Show who has a password and who is locked out."""
        for user in User.query.order_by(User.id).all():
            state = "locked" if user.is_locked else ("password set" if user.has_password else "no password")
            last = user.last_login_at.strftime("%d/%m/%Y %H:%M") if user.last_login_at else "never"
            print(f"{user.username:<8} {'admin' if user.is_admin else '     '}  {state:<13} last login: {last}")


# ---------------------------------------------------------------------------
# View helpers
# ---------------------------------------------------------------------------


def safe_next():
    """Only allow same-site relative redirects after login."""
    target = request.args.get("next") or request.form.get("next")
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return None


def parse_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def build_week(start, cars, bookings, lang):
    """Lay the week out as 7 days, each with one lane per car."""
    moment = now()
    days = []
    for offset in range(7):
        d = start + timedelta(days=offset)
        day_start = datetime.combine(d, datetime.min.time())
        day_end = day_start + timedelta(days=1)
        lanes = []
        for car in cars:
            events = []
            for booking in bookings:
                if booking.car_id != car.id:
                    continue
                if not (booking.start_at < day_end and booking.end_at > day_start):
                    continue
                clip_start = max(booking.start_at, day_start)
                clip_end = min(booking.end_at, day_end)
                events.append(
                    {
                        "booking": booking,
                        "top": minutes_of(clip_start, day_start) / 1440 * 100,
                        "height": max(
                            (clip_end - clip_start).total_seconds() / 60 / 1440 * 100, 2.0
                        ),
                        "continues_before": booking.start_at < day_start,
                        "continues_after": booking.end_at > day_end,
                        "label": f"{booking.start_at.strftime('%H:%M')}–{booking.end_at.strftime('%H:%M')}",
                    }
                )
            block = None
            if car.code == MAIN_CAR_CODE:
                window = work_block_for_day(d)
                if window:
                    block = {
                        "top": minutes_of(window[0], day_start) / 1440 * 100,
                        "height": (window[1] - window[0]).total_seconds() / 60 / 1440 * 100,
                        "label": f"{window[0].strftime('%H:%M')}–{window[1].strftime('%H:%M')}",
                    }
            lanes.append({"car": car, "events": events, "block": block})

        days.append(
            {
                "date": d,
                "is_today": d == moment.date(),
                "now_top": (minutes_of(moment, day_start) / 1440 * 100) if d == moment.date() else None,
                "lanes": lanes,
            }
        )
    return days


def minutes_of(dt, day_start):
    return max((dt - day_start).total_seconds() / 60, 0)


def car_statuses(cars, lang):
    """A one-line 'what is happening right now' summary for each car."""
    moment = now()
    out = []
    for car in cars:
        active = (
            Booking.query.filter(
                Booking.car_id == car.id, Booking.start_at <= moment, Booking.end_at > moment
            )
            .order_by(Booking.start_at)
            .first()
        )
        nxt = (
            Booking.query.filter(Booking.car_id == car.id, Booking.start_at > moment)
            .order_by(Booking.start_at)
            .first()
        )
        blocked_now = car.code == MAIN_CAR_CODE and bool(
            rules.hits_work_block(car, moment, moment + timedelta(minutes=1))
        )
        out.append(
            {
                "car": car,
                "active": active,
                "next": nxt,
                "blocked_now": blocked_now and active is None,
            }
        )
    return out


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 9895)), debug=True)
