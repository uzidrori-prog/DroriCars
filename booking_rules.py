"""The rules that decide whether a booking may be created, and on which car.

Two rules matter:

1. Work block — the Chery (the main car) cannot be booked by anyone on
   Sunday–Wednesday between 07:00 and 18:30, because Uzi takes it to work.
   The Suzuki has no blocked hours; both cars are otherwise bookable 24/7.
2. No double booking — two bookings of the same car may not overlap.
   Touching edges (one ends exactly when the next starts) are allowed.

You always pick a car explicitly — there are only two, and the app never
switches one for the other behind your back. When the car you asked for is
unavailable, the error names the other car if it happens to be free.
"""

from db import Booking
from modules import (
    MAX_BOOKING_DAYS,
    MIN_BOOKING_MINUTES,
    PAST_GRACE,
    MAIN_CAR_CODE,
    format_when,
    now,
    translate,
    work_blocks_between,
)


class BookingError(Exception):
    """Carries an already-translated, user-facing message."""

    def __init__(self, message):
        super().__init__(message)
        self.message = message


def validate_range(start_at, end_at, lang="he", allow_past=False):
    """Sanity-check the requested window. Raises BookingError."""
    if start_at is None:
        raise BookingError(translate("err_start_required", lang))
    if end_at is None:
        raise BookingError(translate("err_end_required", lang))
    if end_at <= start_at:
        raise BookingError(translate("err_end_before_start", lang))

    minutes = (end_at - start_at).total_seconds() / 60
    if minutes < MIN_BOOKING_MINUTES:
        raise BookingError(translate("err_too_short", lang, n=MIN_BOOKING_MINUTES))
    if (end_at - start_at).days >= MAX_BOOKING_DAYS:
        raise BookingError(translate("err_too_long", lang, n=MAX_BOOKING_DAYS))
    if not allow_past and end_at <= now() - PAST_GRACE:
        raise BookingError(translate("err_past", lang))


def hits_work_block(car, start_at, end_at):
    """True when this booking would take the main car during Uzi's work hours."""
    if car.code != MAIN_CAR_CODE:
        return False
    return bool(work_blocks_between(start_at, end_at))


def find_conflict(car, start_at, end_at, exclude_id=None):
    """The first existing booking of `car` that overlaps the window, if any."""
    query = Booking.query.filter(
        Booking.car_id == car.id,
        Booking.start_at < end_at,
        Booking.end_at > start_at,
    )
    if exclude_id:
        query = query.filter(Booking.id != exclude_id)
    return query.order_by(Booking.start_at).first()


def car_is_available(car, start_at, end_at, exclude_id=None):
    if hits_work_block(car, start_at, end_at):
        return False
    return find_conflict(car, start_at, end_at, exclude_id) is None


def other_car_hint(cars, chosen, start_at, end_at, exclude_id, lang):
    """' — the Suzuki is free then' , when the car you wanted is not.

    Replaces the old automatic fallback: the app no longer switches cars behind
    your back, it just tells you which one is actually free.
    """
    for car in cars:
        if car.id != chosen.id and car.active and car_is_available(car, start_at, end_at, exclude_id):
            return " " + translate("err_try_other", lang, other=car.name(lang))
    return ""


def conflict_message(car, conflict, lang="he"):
    return translate(
        "err_taken",
        lang,
        car=car.name(lang),
        who=conflict.user.name(lang),
        from_=conflict.start_at.strftime("%d/%m %H:%M"),
        to=conflict.end_at.strftime("%d/%m %H:%M"),
    )


def resolve_car(cars, start_at, end_at, requested_code, exclude_id=None, lang="he"):
    """Return the requested car, or raise BookingError saying why you cannot have it.

    There are only two cars and you always pick one explicitly; when the one you
    picked is unavailable the error names the other car if it happens to be free.
    """
    active = [c for c in cars if c.active]
    car = next((c for c in active if c.code == requested_code), None)
    if car is None:
        raise BookingError(translate("err_no_car", lang))

    if hits_work_block(car, start_at, end_at):
        raise BookingError(
            translate("err_blocked", lang)
            + other_car_hint(active, car, start_at, end_at, exclude_id, lang)
        )

    conflict = find_conflict(car, start_at, end_at, exclude_id)
    if conflict:
        raise BookingError(
            conflict_message(car, conflict, lang)
            + other_car_hint(active, car, start_at, end_at, exclude_id, lang)
        )

    return car


def success_message(car, booking, lang="he"):
    return translate(
        "ok_booked", lang, car=car.name(lang), when=format_when(booking.start_at, booking.end_at, lang)
    )
