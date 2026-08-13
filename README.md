# Drori Cars

A small booking calendar for the Drori family's two cars, at
**https://car.vint-age.co.il**.

- **Two cars** — the **Chery** (the main car) and the **Suzuki**.
- **Four accounts** — Uzi (admin), Keren, Lior and Alma. There is no
  self-registration; the accounts are fixed and each is activated once through a
  single-use link the admin generates.
- **Bookable 24/7, all seven days**, at 15-minute resolution — with one
  exception below.
- **Hebrew (RTL) by default**, switchable to English.

## The two rules

1. **Uzi's work block.** The Chery cannot be booked by anyone — Uzi included —
   on **Sunday, Monday, Tuesday and Wednesday between 07:00 and 18:30**, because
   Uzi takes it to work. Those windows appear as hatched blocks in the calendar.
   The Suzuki has no blocked hours.
2. **No double booking.** Two bookings of the same car may not overlap. A
   booking that ends exactly when the next one starts is fine.

You always pick the car yourself — the form offers exactly the two, with the
Chery preselected as the main car. Nothing is ever substituted silently: if the
car you asked for is blocked or taken, the error says so and tells you whether
the other one is free at that time.

## Layout

| File | What lives there |
| --- | --- |
| `app.py` | App factory, config, routes, week-grid assembly |
| `db.py` | `User`, `Car`, `Booking` models |
| `booking_rules.py` | The work block, overlap checks, car availability |
| `modules.py` | Time helpers and the Hebrew/English string tables |
| `auth.py` | Login manager, `admin_required`, invite tokens, password policy |
| `seed.py` | The four accounts and the two cars (safe to re-run) |
| `deploy/` | gunicorn, systemd, nginx and the deploy script |
| `tests/` | Rule and access-control tests |

Booking times are stored as naive **Asia/Jerusalem** local time, because the
blocking rules are expressed in local wall-clock hours.

## Running locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
FLASK_SECRET_KEY=dev .venv/bin/python seed.py     # creates instance/app.db
FLASK_SECRET_KEY=dev .venv/bin/python app.py      # http://127.0.0.1:9895
```

Give yourself a password with a one-time link:

```bash
FLASK_SECRET_KEY=dev FLASK_APP=app.py .venv/bin/flask invite
```

Run the tests:

```bash
.venv/bin/python -m pytest -q
```

## Deploying

See [DEPLOY.md](DEPLOY.md). Short version: the droplet already runs VINT-AGE, so
Drori Cars is a second nginx site and systemd service beside it, on port 8100
with its own database at `/var/lib/drori-cars/app.db`.
