"""Booking rules, time helpers and the lightweight i18n layer for Drori Cars."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Jerusalem")

# ---------------------------------------------------------------------------
# Business rules
# ---------------------------------------------------------------------------

MAIN_CAR_CODE = "chery"
SECOND_CAR_CODE = "suzuki"

# Uzi drives the main car to work, so the Chery cannot be booked by anybody
# during these windows. Python weekday(): Mon=0 ... Sun=6.
WORK_BLOCK_WEEKDAYS = frozenset({6, 0, 1, 2})  # Sunday, Monday, Tuesday, Wednesday
WORK_BLOCK_START = time(7, 0)
WORK_BLOCK_END = time(18, 30)

# Guard rails on a single booking.
MIN_BOOKING_MINUTES = 15
MAX_BOOKING_DAYS = 14
# How far in the past a booking may start (lets you log a trip you just took).
PAST_GRACE = timedelta(hours=2)
SLOT_MINUTES = 15


def now():
    """Current wall-clock time in Israel, as a naive datetime."""
    return datetime.now(TZ).replace(tzinfo=None)


def today():
    return now().date()


def is_work_block_day(d):
    return d.weekday() in WORK_BLOCK_WEEKDAYS


def work_block_for_day(d):
    """The (start, end) blocked window on date `d`, or None if the day is free."""
    if not is_work_block_day(d):
        return None
    return (datetime.combine(d, WORK_BLOCK_START), datetime.combine(d, WORK_BLOCK_END))


def work_blocks_between(start_at, end_at):
    """Every work-block window that overlaps the half-open range [start, end)."""
    blocks = []
    d = start_at.date()
    last = end_at.date()
    while d <= last:
        window = work_block_for_day(d)
        if window and window[0] < end_at and window[1] > start_at:
            blocks.append(window)
        d += timedelta(days=1)
    return blocks


def overlaps(a_start, a_end, b_start, b_end):
    """Half-open overlap: touching edges (10:00-12:00 then 12:00-14:00) are fine."""
    return a_start < b_end and b_start < a_end


def week_start(d):
    """Sunday of the week containing `d` (the Israeli week starts on Sunday)."""
    # weekday(): Sun=6 -> offset 0, Mon=0 -> offset 1, ... Sat=5 -> offset 6
    return d - timedelta(days=(d.weekday() + 1) % 7)


def round_to_slot(dt):
    """Round a datetime down to the nearest booking slot."""
    return dt.replace(minute=(dt.minute // SLOT_MINUTES) * SLOT_MINUTES, second=0, microsecond=0)


def parse_local(value):
    """Parse the value of an <input type="datetime-local">. Returns None if invalid."""
    if not value:
        return None
    value = value.strip().replace(" ", "T")
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).replace(second=0, microsecond=0)
        except ValueError:
            continue
    return None


def to_input_value(dt):
    return dt.strftime("%Y-%m-%dT%H:%M") if dt else ""


def format_duration(delta, lang="he"):
    total = int(delta.total_seconds() // 60)
    days, rem = divmod(total, 24 * 60)
    hours, minutes = divmod(rem, 60)
    parts = []
    if lang == "he":
        if days:
            parts.append("יום" if days == 1 else f"{days} ימים")
        if hours:
            parts.append("שעה" if hours == 1 else f"{hours} שעות")
        if minutes:
            parts.append(f"{minutes} דק׳")
        return " ו־".join(parts) if parts else "0 דק׳"
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    return " ".join(parts) if parts else "0m"


# ---------------------------------------------------------------------------
# i18n
# ---------------------------------------------------------------------------

LANG_META = {
    "he": {"name": "עברית", "dir": "rtl", "bootstrap": "bootstrap.rtl.min.css", "locale": "he-IL"},
    "en": {"name": "English", "dir": "ltr", "bootstrap": "bootstrap.min.css", "locale": "en-GB"},
}
DEFAULT_LANG = "he"

DAY_NAMES = {
    # keyed by Python weekday()
    "he": {6: "ראשון", 0: "שני", 1: "שלישי", 2: "רביעי", 3: "חמישי", 4: "שישי", 5: "שבת"},
    "en": {6: "Sunday", 0: "Monday", 1: "Tuesday", 2: "Wednesday", 3: "Thursday", 4: "Friday", 5: "Saturday"},
}
DAY_SHORT = {
    "he": {6: "א׳", 0: "ב׳", 1: "ג׳", 2: "ד׳", 3: "ה׳", 4: "ו׳", 5: "ש׳"},
    "en": {6: "Sun", 0: "Mon", 1: "Tue", 2: "Wed", 3: "Thu", 4: "Fri", 5: "Sat"},
}

TRANSLATIONS = {
    "he": {
        "site_name": "Drori Cars",
        "tagline": "יומן הרכבים המשפחתי",
        # nav
        "nav_calendar": "לוח שבועי",
        "nav_book": "הזמנת רכב",
        "nav_my_bookings": "ההזמנות שלי",
        "nav_all_bookings": "כל ההזמנות",
        "nav_users": "משתמשים",
        "nav_logout": "התנתקות",
        "nav_login": "כניסה",
        # login
        "login_title": "כניסה למערכת",
        "login_subtitle": "היומן פתוח למשפחת דרורי בלבד",
        "login_user": "משתמש",
        "login_password": "סיסמה",
        "login_submit": "כניסה",
        "login_bad": "שם משתמש או סיסמה שגויים.",
        "login_locked": "החשבון ננעל זמנית בגלל ניסיונות כושלים. נסו שוב בעוד {minutes} דקות.",
        "login_no_password": "עדיין לא הוגדרה סיסמה לחשבון הזה. בקשו מעוזי קישור הגדרה.",
        "logged_out": "התנתקתם מהמערכת.",
        "login_remember": "זכור אותי במכשיר הזה",
        # set password
        "setpw_title": "הגדרת סיסמה",
        "setpw_intro": "שלום {name}, בחרו סיסמה לחשבון שלכם.",
        "setpw_password": "סיסמה חדשה",
        "setpw_confirm": "אימות סיסמה",
        "setpw_submit": "שמירת סיסמה",
        "setpw_mismatch": "הסיסמאות אינן תואמות.",
        "setpw_short": "הסיסמה חייבת להכיל לפחות {n} תווים.",
        "setpw_weak": "בחרו סיסמה חזקה יותר — לפחות אות אחת וספרה אחת.",
        "setpw_done": "הסיסמה נשמרה. אפשר להיכנס.",
        "setpw_bad_token": "הקישור אינו תקף או שפג תוקפו. בקשו מעוזי קישור חדש.",
        "change_pw": "שינוי סיסמה",
        "change_pw_current": "סיסמה נוכחית",
        "change_pw_bad": "הסיסמה הנוכחית שגויה.",
        # calendar
        "cal_title": "לוח שבועי",
        "cal_prev": "שבוע קודם",
        "cal_next": "שבוע הבא",
        "cal_today": "השבוע",
        "cal_week_of": "שבוע של {date}",
        "cal_legend_blocked": "חסום — עוזי בעבודה",
        "cal_no_bookings": "אין הזמנות השבוע.",
        "cal_now": "עכשיו",
        # booking form
        "book_title": "הזמנת רכב",
        "book_car": "איזה רכב?",
        "book_car_note": "צ׳רי הוא הרכב הראשי — קחו את סוזוקי רק אם צ׳רי תפוס או חסום.",
        "car_role_main": "הרכב הראשי",
        "car_role_second": "רכב שני",
        "car_hint_main": "חסום א׳–ד׳ בין 07:00 ל־18:30 (עוזי בעבודה).",
        "car_hint_second": "פנוי תמיד — כל השבוע, מסביב לשעון.",
        "book_start": "התחלה",
        "book_end": "סיום",
        "book_note": "הערה (אופציונלי)",
        "book_note_ph": "לאן נוסעים?",
        "book_submit": "אישור הזמנה",
        "book_update": "עדכון הזמנה",
        "book_cancel": "ביטול",
        "book_quick": "הזמנה מהירה",
        "book_edit_title": "עריכת הזמנה",
        # errors
        "err_start_required": "צריך למלא זמן התחלה.",
        "err_end_required": "צריך למלא זמן סיום.",
        "err_bad_time": "פורמט הזמן אינו תקין.",
        "err_end_before_start": "זמן הסיום חייב להיות אחרי זמן ההתחלה.",
        "err_too_short": "ההזמנה המינימלית היא {n} דקות.",
        "err_too_long": "לא ניתן להזמין ליותר מ־{n} ימים ברצף.",
        "err_past": "לא ניתן להזמין לזמן שכבר עבר.",
        "err_blocked": "צ׳רי חסום בימים א׳–ד׳ בין 07:00 ל־18:30 (עוזי בעבודה). בחרו את סוזוקי או שעה אחרת.",
        "err_taken": "{car} כבר מוזמן על ידי {who} בין {from_} ל־{to}.",
        "err_try_other": "{other} פנוי בשעות האלה.",
        "err_no_car": "צריך לבחור רכב.",
        "err_not_yours": "אפשר לשנות רק הזמנות שלכם.",
        "err_generic": "משהו השתבש. נסו שוב.",
        # results
        "ok_booked": "{car} הוזמן ל{when}.",
        "ok_updated": "ההזמנה עודכנה.",
        "ok_deleted": "ההזמנה בוטלה.",
        # bookings list
        "my_title": "ההזמנות שלי",
        "all_title": "כל ההזמנות",
        "list_upcoming": "הזמנות קרובות",
        "list_past": "היסטוריה",
        "list_empty": "אין כאן הזמנות עדיין.",
        "list_car": "רכב",
        "list_who": "מי",
        "list_when": "מתי",
        "list_duration": "משך",
        "list_note": "הערה",
        "list_actions": "פעולות",
        "action_edit": "עריכה",
        "action_delete": "מחיקה",
        "confirm_delete": "למחוק את ההזמנה?",
        "now_badge": "בשימוש עכשיו",
        # dashboard
        "dash_status": "מצב הרכבים",
        "dash_free": "פנוי",
        "dash_in_use": "בשימוש",
        "dash_blocked_now": "חסום — עוזי בעבודה",
        "dash_until": "עד {time}",
        "dash_next": "ההזמנה הבאה: {when}",
        "dash_no_next": "אין הזמנות עתידיות",
        # users admin
        "users_title": "משתמשי המשפחה",
        "users_name": "שם",
        "users_username": "שם משתמש",
        "users_status": "סטטוס",
        "users_last_login": "כניסה אחרונה",
        "users_has_pw": "סיסמה מוגדרת",
        "users_no_pw": "ממתין להגדרת סיסמה",
        "users_locked": "נעול עד {time}",
        "users_admin": "מנהל",
        "users_invite": "יצירת קישור הגדרת סיסמה",
        "users_invite_made": "קישור חד־פעמי ל{name} (תקף 7 ימים) — העבירו אותו אליהם:",
        "users_unlock": "שחרור נעילה",
        "users_unlocked": "הנעילה שוחררה.",
        "users_hint": "הקישור מוצג פעם אחת בלבד. אם הוא אבד — פשוט צרו חדש.",
        # misc
        "never": "אף פעם",
        "yes": "כן",
        "no": "לא",
        "403_title": "אין הרשאה",
        "403_body": "הדף הזה זמין למנהל בלבד.",
        "404_title": "הדף לא נמצא",
        "404_body": "אין כאן כלום.",
        "footer": "Drori Cars · יומן הרכבים של משפחת דרורי",
    },
    "en": {
        "site_name": "Drori Cars",
        "tagline": "The family car calendar",
        "nav_calendar": "Week view",
        "nav_book": "Book a car",
        "nav_my_bookings": "My bookings",
        "nav_all_bookings": "All bookings",
        "nav_users": "Users",
        "nav_logout": "Log out",
        "nav_login": "Log in",
        "login_title": "Sign in",
        "login_subtitle": "This calendar is for the Drori family only",
        "login_user": "User",
        "login_password": "Password",
        "login_submit": "Sign in",
        "login_bad": "Wrong username or password.",
        "login_locked": "This account is temporarily locked after failed attempts. Try again in {minutes} minutes.",
        "login_no_password": "No password has been set for this account yet. Ask Uzi for a setup link.",
        "logged_out": "You have been signed out.",
        "login_remember": "Remember me on this device",
        "setpw_title": "Set your password",
        "setpw_intro": "Hi {name}, choose a password for your account.",
        "setpw_password": "New password",
        "setpw_confirm": "Confirm password",
        "setpw_submit": "Save password",
        "setpw_mismatch": "The passwords do not match.",
        "setpw_short": "Password must be at least {n} characters.",
        "setpw_weak": "Pick a stronger password — at least one letter and one digit.",
        "setpw_done": "Password saved. You can sign in now.",
        "setpw_bad_token": "This link is invalid or expired. Ask Uzi for a new one.",
        "change_pw": "Change password",
        "change_pw_current": "Current password",
        "change_pw_bad": "Current password is wrong.",
        "cal_title": "Week view",
        "cal_prev": "Previous week",
        "cal_next": "Next week",
        "cal_today": "This week",
        "cal_week_of": "Week of {date}",
        "cal_legend_blocked": "Blocked — Uzi at work",
        "cal_no_bookings": "No bookings this week.",
        "cal_now": "now",
        "book_title": "Book a car",
        "book_car": "Which car?",
        "book_car_note": "The Chery is the main car — take the Suzuki only when the Chery is taken or blocked.",
        "car_role_main": "the main car",
        "car_role_second": "second car",
        "car_hint_main": "Blocked Sun–Wed between 07:00 and 18:30 (Uzi at work).",
        "car_hint_second": "Always free — all week, around the clock.",
        "book_start": "From",
        "book_end": "To",
        "book_note": "Note (optional)",
        "book_note_ph": "Where are you going?",
        "book_submit": "Confirm booking",
        "book_update": "Update booking",
        "book_cancel": "Cancel",
        "book_quick": "Quick book",
        "book_edit_title": "Edit booking",
        "err_start_required": "Please pick a start time.",
        "err_end_required": "Please pick an end time.",
        "err_bad_time": "That time format is not valid.",
        "err_end_before_start": "The end time must be after the start time.",
        "err_too_short": "The shortest booking is {n} minutes.",
        "err_too_long": "A single booking cannot be longer than {n} days.",
        "err_past": "You cannot book a time that has already passed.",
        "err_blocked": "The Chery is blocked Sun–Wed between 07:00 and 18:30 (Uzi is at work). Pick the Suzuki or another time.",
        "err_taken": "{car} is already booked by {who} from {from_} to {to}.",
        "err_try_other": "The {other} is free at that time.",
        "err_no_car": "Please choose a car.",
        "err_not_yours": "You can only change your own bookings.",
        "err_generic": "Something went wrong. Please try again.",
        "ok_booked": "{car} booked for {when}.",
        "ok_updated": "Booking updated.",
        "ok_deleted": "Booking cancelled.",
        "my_title": "My bookings",
        "all_title": "All bookings",
        "list_upcoming": "Upcoming",
        "list_past": "History",
        "list_empty": "Nothing here yet.",
        "list_car": "Car",
        "list_who": "Who",
        "list_when": "When",
        "list_duration": "Length",
        "list_note": "Note",
        "list_actions": "Actions",
        "action_edit": "Edit",
        "action_delete": "Delete",
        "confirm_delete": "Delete this booking?",
        "now_badge": "in use now",
        "dash_status": "Car status",
        "dash_free": "Free",
        "dash_in_use": "In use",
        "dash_blocked_now": "Blocked — Uzi at work",
        "dash_until": "until {time}",
        "dash_next": "Next booking: {when}",
        "dash_no_next": "No upcoming bookings",
        "users_title": "Family users",
        "users_name": "Name",
        "users_username": "Username",
        "users_status": "Status",
        "users_last_login": "Last login",
        "users_has_pw": "Password set",
        "users_no_pw": "Waiting for password setup",
        "users_locked": "Locked until {time}",
        "users_admin": "Admin",
        "users_invite": "Create password-setup link",
        "users_invite_made": "One-time link for {name} (valid 7 days) — send it to them:",
        "users_unlock": "Unlock",
        "users_unlocked": "Account unlocked.",
        "users_hint": "The link is shown once. If it gets lost, just create a new one.",
        "never": "Never",
        "yes": "Yes",
        "no": "No",
        "403_title": "Not allowed",
        "403_body": "This page is for the admin only.",
        "404_title": "Page not found",
        "404_body": "Nothing here.",
        "footer": "Drori Cars · the Drori family car calendar",
    },
}


def translate(key, lang=DEFAULT_LANG, **kwargs):
    table = TRANSLATIONS.get(lang, TRANSLATIONS[DEFAULT_LANG])
    text = table.get(key) or TRANSLATIONS[DEFAULT_LANG].get(key) or key
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError):
            return text
    return text


def day_name(d, lang=DEFAULT_LANG, short=False):
    table = DAY_SHORT if short else DAY_NAMES
    return table.get(lang, table[DEFAULT_LANG])[d.weekday()]


def format_when(start_at, end_at, lang=DEFAULT_LANG):
    """A compact human phrase for a booking range."""
    same_day = start_at.date() == end_at.date()
    d = day_name(start_at, lang)
    if lang == "he":
        head = f"יום {d} {start_at.strftime('%d/%m')}"
        if same_day:
            return f"{head}, {start_at.strftime('%H:%M')}–{end_at.strftime('%H:%M')}"
        return f"{head} {start_at.strftime('%H:%M')} עד יום {day_name(end_at, lang)} {end_at.strftime('%d/%m %H:%M')}"
    head = f"{d} {start_at.strftime('%d/%m')}"
    if same_day:
        return f"{head}, {start_at.strftime('%H:%M')}–{end_at.strftime('%H:%M')}"
    return f"{head} {start_at.strftime('%H:%M')} until {day_name(end_at, lang)} {end_at.strftime('%d/%m %H:%M')}"
