"""Seed demo users into the `users` collection. Run from the api folder:

    .venv\\Scripts\\python -m scripts.seed_users
"""
from app.db import get_db
from app.security import hash_password

DEMO_PASSWORD = "123"

USERS = [
    {"username": "rm1", "name": "Aarav Sharma", "role": "RM"},
    {"username": "underwriter1", "name": "Meera Iyer", "role": "Underwriter"},
    {"username": "admin1", "name": "Rohan Verma", "role": "Admin"},
]


def main() -> None:
    users = get_db()["users"]
    users.create_index("username", unique=True)
    for u in USERS:
        users.update_one(
            {"username": u["username"]},
            {"$set": {**u, "password_hash": hash_password(DEMO_PASSWORD), "active": True}},
            upsert=True,
        )
        print(f"seeded {u['username']} ({u['role']})")


if __name__ == "__main__":
    main()
