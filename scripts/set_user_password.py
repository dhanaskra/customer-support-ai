import getpass
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.infrastructure.database.models import User
from app.infrastructure.database.session import SessionLocal


def main() -> None:
    email = input("Enter existing user email: ").strip().lower()

    if not email:
        print("Email is required.")
        sys.exit(1)

    password = getpass.getpass("Enter new password: ")
    confirm_password = getpass.getpass("Confirm new password: ")

    if len(password) < 12:
        print("Password must contain at least 12 characters.")
        sys.exit(1)

    if password != confirm_password:
        print("Passwords do not match.")
        sys.exit(1)

    db = SessionLocal()

    try:
        statement = select(User).where(User.email == email)
        user = db.scalar(statement)

        if user is None:
            print("User does not exist.")
            sys.exit(1)

        user.password_hash = hash_password(password)

        db.commit()

        print(f"Password successfully provisioned for {user.email}.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
