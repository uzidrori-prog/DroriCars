"""Seed the fixed family accounts and the two cars. Safe to re-run."""

from db import Car, User, db

FAMILY = [
    {"username": "uzi", "name_he": "עוזי", "name_en": "Uzi", "color": "#2f6f4f", "is_admin": True},
    {"username": "keren", "name_he": "קרן", "name_en": "Keren", "color": "#a8437a", "is_admin": False},
    {"username": "lior", "name_he": "ליאור", "name_en": "Lior", "color": "#2f6f9f", "is_admin": False},
    {"username": "alma", "name_he": "עלמא", "name_en": "Alma", "color": "#c2762a", "is_admin": False},
]

CARS = [
    {
        "code": "chery",
        "name_he": "צ׳רי",
        "name_en": "Chery",
        "priority": 1,
        "color": "#1f4f8f",
    },
    {
        "code": "suzuki",
        "name_he": "סוזוקי",
        "name_en": "Suzuki",
        "priority": 2,
        "color": "#8a5a1f",
    },
]


def seed_users():
    for spec in FAMILY:
        user = User.query.filter_by(username=spec["username"]).first()
        if user is None:
            user = User(username=spec["username"])
            db.session.add(user)
        user.name_he = spec["name_he"]
        user.name_en = spec["name_en"]
        user.color = spec["color"]
        user.is_admin = spec["is_admin"]
    db.session.commit()


def seed_cars():
    for spec in CARS:
        car = Car.query.filter_by(code=spec["code"]).first()
        if car is None:
            car = Car(code=spec["code"])
            db.session.add(car)
        car.name_he = spec["name_he"]
        car.name_en = spec["name_en"]
        car.priority = spec["priority"]
        car.color = spec["color"]
        car.active = True
    db.session.commit()


def seed_all():
    seed_users()
    seed_cars()


if __name__ == "__main__":
    from app import app

    with app.app_context():
        db.create_all()
        seed_all()
        print("Seeded users and cars.")
