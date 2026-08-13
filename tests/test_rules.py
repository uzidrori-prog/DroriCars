"""Rule tests: the work block, double booking, and car availability.

Run with:  .venv/bin/python -m pytest -q
"""

import os
import sys
from datetime import datetime, timedelta

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FLASK_SECRET_KEY", "test-key")
os.environ.setdefault("DATABASE_URL", "sqlite://")

import booking_rules as rules  # noqa: E402
from app import app as flask_app  # noqa: E402
from db import Booking, Car, User, db  # noqa: E402
from modules import work_blocks_between  # noqa: E402
from seed import seed_all  # noqa: E402

# 2026-08-09 is a Sunday, so this week covers every weekday deterministically.
SUNDAY = datetime(2026, 8, 9)
MONDAY = SUNDAY + timedelta(days=1)
WEDNESDAY = SUNDAY + timedelta(days=3)
THURSDAY = SUNDAY + timedelta(days=4)
FRIDAY = SUNDAY + timedelta(days=5)
SATURDAY = SUNDAY + timedelta(days=6)


def at(day, hour, minute=0):
    return day + timedelta(hours=hour, minutes=minute)


@pytest.fixture()
def ctx():
    flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SQLALCHEMY_DATABASE_URI="sqlite://")
    with flask_app.app_context():
        db.drop_all()
        db.create_all()
        seed_all()
        yield
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def cars(ctx):
    return Car.query.order_by(Car.priority).all()


def book(user, car, start, end):
    row = Booking(user_id=user.id, car_id=car.id, start_at=start, end_at=end)
    db.session.add(row)
    db.session.commit()
    return row


# -- the work block ---------------------------------------------------------


@pytest.mark.parametrize("day", [SUNDAY, MONDAY, SUNDAY + timedelta(days=2), WEDNESDAY])
def test_work_block_exists_sunday_to_wednesday(day):
    blocks = work_blocks_between(at(day, 0), at(day, 24))
    assert len(blocks) == 1
    assert blocks[0][0].hour == 7 and blocks[0][1].hour == 18 and blocks[0][1].minute == 30


@pytest.mark.parametrize("day", [THURSDAY, FRIDAY, SATURDAY])
def test_no_work_block_thursday_to_saturday(day):
    assert work_blocks_between(at(day, 0), at(day, 24)) == []


def test_chery_rejected_inside_the_block(cars):
    chery = cars[0]
    with pytest.raises(rules.BookingError):
        rules.resolve_car(cars, at(MONDAY, 9), at(MONDAY, 11), chery.code)


def test_chery_rejected_when_only_partly_overlapping(cars):
    chery = cars[0]
    # Starts before 07:00 and runs into the block.
    with pytest.raises(rules.BookingError):
        rules.resolve_car(cars, at(MONDAY, 6), at(MONDAY, 8), chery.code)
    # Starts inside the block and runs past 18:30.
    with pytest.raises(rules.BookingError):
        rules.resolve_car(cars, at(MONDAY, 18), at(MONDAY, 20), chery.code)


def test_chery_allowed_at_the_block_edges(cars):
    chery = cars[0]
    car = rules.resolve_car(cars, at(MONDAY, 5), at(MONDAY, 7), chery.code)
    assert car.code == "chery"
    car = rules.resolve_car(cars, at(MONDAY, 18, 30), at(MONDAY, 21), chery.code)
    assert car.code == "chery"


def test_chery_free_on_thursday_friday_saturday(cars):
    for day in (THURSDAY, FRIDAY, SATURDAY):
        car = rules.resolve_car(cars, at(day, 9), at(day, 17), "chery")
        assert car.code == "chery"


def test_suzuki_is_never_blocked(cars):
    car = rules.resolve_car(cars, at(MONDAY, 9), at(MONDAY, 17), "suzuki")
    assert car.code == "suzuki"


def test_multi_day_booking_crossing_a_blocked_day_is_rejected_for_chery(cars):
    next_sunday = SATURDAY + timedelta(days=1)
    with pytest.raises(rules.BookingError):
        rules.resolve_car(cars, at(SATURDAY, 20), at(next_sunday, 10), "chery")


def test_multi_day_booking_over_a_free_weekend_is_allowed_for_chery(cars):
    car = rules.resolve_car(cars, at(THURSDAY, 20), at(SATURDAY, 22), "chery")
    assert car.code == "chery"


# -- explicit car choice ----------------------------------------------------


def test_a_car_must_be_named(cars):
    for missing in (None, "", "auto", "ferrari"):
        with pytest.raises(rules.BookingError):
            rules.resolve_car(cars, at(THURSDAY, 9), at(THURSDAY, 12), missing)


def test_blocked_chery_error_points_at_the_free_suzuki(cars):
    with pytest.raises(rules.BookingError) as caught:
        rules.resolve_car(cars, at(MONDAY, 9), at(MONDAY, 12), "chery", lang="en")
    assert "Suzuki is free" in caught.value.message


def test_taken_car_error_points_at_the_free_one(cars):
    chery = cars[0]
    uzi = User.query.filter_by(username="uzi").first()
    book(uzi, chery, at(THURSDAY, 8), at(THURSDAY, 14))
    with pytest.raises(rules.BookingError) as caught:
        rules.resolve_car(cars, at(THURSDAY, 9), at(THURSDAY, 12), "chery", lang="en")
    assert "already booked by Uzi" in caught.value.message
    assert "Suzuki is free" in caught.value.message


def test_no_other_car_is_suggested_when_both_are_taken(cars):
    chery, suzuki = cars
    uzi = User.query.filter_by(username="uzi").first()
    keren = User.query.filter_by(username="keren").first()
    book(uzi, chery, at(THURSDAY, 8), at(THURSDAY, 14))
    book(keren, suzuki, at(THURSDAY, 8), at(THURSDAY, 14))
    with pytest.raises(rules.BookingError) as caught:
        rules.resolve_car(cars, at(THURSDAY, 9), at(THURSDAY, 12), "chery", lang="en")
    assert "is free at that time" not in caught.value.message


# -- double booking ---------------------------------------------------------


def test_overlapping_booking_on_the_same_car_is_rejected(cars):
    chery = cars[0]
    uzi = User.query.filter_by(username="uzi").first()
    book(uzi, chery, at(THURSDAY, 8), at(THURSDAY, 12))
    with pytest.raises(rules.BookingError):
        rules.resolve_car(cars, at(THURSDAY, 11), at(THURSDAY, 13), chery.code)


def test_back_to_back_bookings_are_allowed(cars):
    chery = cars[0]
    uzi = User.query.filter_by(username="uzi").first()
    book(uzi, chery, at(THURSDAY, 8), at(THURSDAY, 12))
    car = rules.resolve_car(cars, at(THURSDAY, 12), at(THURSDAY, 14), chery.code)
    assert car.code == "chery"


def test_editing_a_booking_ignores_its_own_row(cars):
    chery = cars[0]
    uzi = User.query.filter_by(username="uzi").first()
    row = book(uzi, chery, at(THURSDAY, 8), at(THURSDAY, 12))
    car = rules.resolve_car(cars, at(THURSDAY, 9), at(THURSDAY, 13), chery.code, exclude_id=row.id)
    assert car.code == "chery"


def test_the_other_car_is_unaffected_by_a_booking(cars):
    chery, suzuki = cars
    uzi = User.query.filter_by(username="uzi").first()
    book(uzi, chery, at(THURSDAY, 8), at(THURSDAY, 12))
    car = rules.resolve_car(cars, at(THURSDAY, 9), at(THURSDAY, 11), suzuki.code)
    assert car.code == "suzuki"


# -- range validation -------------------------------------------------------


def test_end_must_be_after_start(ctx):
    with pytest.raises(rules.BookingError):
        rules.validate_range(at(THURSDAY, 12), at(THURSDAY, 10))


def test_booking_cannot_be_absurdly_long(ctx):
    with pytest.raises(rules.BookingError):
        rules.validate_range(at(THURSDAY, 12), at(THURSDAY, 12) + timedelta(days=20), allow_past=True)


def test_past_bookings_are_rejected(ctx):
    with pytest.raises(rules.BookingError):
        rules.validate_range(datetime(2020, 1, 1, 8), datetime(2020, 1, 1, 10))


# -- HTTP layer -------------------------------------------------------------


@pytest.fixture()
def client(ctx):
    uzi = User.query.filter_by(username="uzi").first()
    uzi.set_password("Test1234")
    db.session.commit()
    c = flask_app.test_client()
    c.post("/login", data={"username": "uzi", "password": "Test1234"})
    return c


def test_login_is_required(ctx):
    c = flask_app.test_client()
    assert c.get("/", follow_redirects=False).status_code == 302
    assert c.get("/bookings", follow_redirects=False).status_code == 302
    assert c.get("/admin/users", follow_redirects=False).status_code == 302


def test_non_admin_cannot_reach_the_user_admin(ctx):
    keren = User.query.filter_by(username="keren").first()
    keren.set_password("Test1234")
    db.session.commit()
    c = flask_app.test_client()
    c.post("/login", data={"username": "keren", "password": "Test1234"})
    assert c.get("/admin/users").status_code == 403


def test_account_locks_after_repeated_failures(ctx):
    keren = User.query.filter_by(username="keren").first()
    keren.set_password("Test1234")
    db.session.commit()
    c = flask_app.test_client()
    for _ in range(5):
        c.post("/login", data={"username": "keren", "password": "wrong"})
    assert User.query.filter_by(username="keren").first().is_locked
    # Even the right password is refused while locked.
    c.post("/login", data={"username": "keren", "password": "Test1234"})
    assert c.get("/", follow_redirects=False).status_code == 302


def _far_monday():
    day = MONDAY + timedelta(days=364)
    while day.weekday() != 0:
        day += timedelta(days=1)
    return day


def test_the_form_refuses_the_chery_inside_the_block(client):
    monday = _far_monday()
    client.post(
        "/book",
        data={
            "car": "chery",
            "start": monday.replace(hour=9).strftime("%Y-%m-%dT%H:%M"),
            "end": monday.replace(hour=12).strftime("%Y-%m-%dT%H:%M"),
            "note": "",
        },
    )
    assert Booking.query.count() == 0


def test_the_form_accepts_the_suzuki_inside_the_block(client):
    monday = _far_monday()
    client.post(
        "/book",
        data={
            "car": "suzuki",
            "start": monday.replace(hour=9).strftime("%Y-%m-%dT%H:%M"),
            "end": monday.replace(hour=12).strftime("%Y-%m-%dT%H:%M"),
            "note": "",
        },
    )
    created = Booking.query.one()
    assert created.car.code == "suzuki"


def test_a_user_cannot_delete_someone_elses_booking(ctx):
    chery = Car.query.filter_by(code="chery").first()
    uzi = User.query.filter_by(username="uzi").first()
    keren = User.query.filter_by(username="keren").first()
    keren.set_password("Test1234")
    row = book(uzi, chery, at(THURSDAY, 8), at(THURSDAY, 12))
    db.session.commit()
    c = flask_app.test_client()
    c.post("/login", data={"username": "keren", "password": "Test1234"})
    c.post(f"/booking/{row.id}/delete")
    assert db.session.get(Booking, row.id) is not None


def test_admin_can_delete_any_booking(client):
    chery = Car.query.filter_by(code="chery").first()
    keren = User.query.filter_by(username="keren").first()
    row = book(keren, chery, at(THURSDAY, 8), at(THURSDAY, 12))
    client.post(f"/booking/{row.id}/delete")
    assert db.session.get(Booking, row.id) is None


def test_invite_token_is_single_use(ctx):
    from auth import new_invite_token

    alma = User.query.filter_by(username="alma").first()
    token = new_invite_token()
    alma.issue_invite(token)
    db.session.commit()

    c = flask_app.test_client()
    assert c.get(f"/setup/alma/{token}").status_code == 200
    c.post(f"/setup/alma/{token}", data={"password": "Newpass123", "confirm": "Newpass123"})
    assert User.query.filter_by(username="alma").first().check_password("Newpass123")
    # The same link no longer works.
    assert c.get(f"/setup/alma/{token}", follow_redirects=False).status_code == 302


def test_a_wrong_invite_token_is_refused(ctx):
    from auth import new_invite_token

    alma = User.query.filter_by(username="alma").first()
    alma.issue_invite(new_invite_token())
    db.session.commit()
    c = flask_app.test_client()
    assert c.get("/setup/alma/not-the-token", follow_redirects=False).status_code == 302


def test_generated_passwords_satisfy_the_policy():
    from auth import generate_password, password_problem

    seen = set()
    for _ in range(200):
        pw = generate_password()
        assert password_problem(pw, pw) is None
        seen.add(pw)
    # 200 draws from the same generator should not collide.
    assert len(seen) == 200


def test_odd_minute_times_are_accepted(client):
    """The form no longer forces 15-minute boundaries; 11:17 must work."""
    day = _far_monday() + timedelta(days=3)  # Thursday, so the Chery is free
    client.post(
        "/book",
        data={
            "car": "chery",
            "start": day.replace(hour=11, minute=17).strftime("%Y-%m-%dT%H:%M"),
            "end": day.replace(hour=13, minute=17).strftime("%Y-%m-%dT%H:%M"),
            "note": "",
        },
    )
    created = Booking.query.one()
    assert created.start_at.minute == 17
    assert created.end_at.minute == 17
