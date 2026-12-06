"""Create the first administrator account without storing a default password."""

from getpass import getpass

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import User
from app.schemas import UserCreate
from app.security import hash_password


def main() -> None:
    Base.metadata.create_all(bind=engine)
    email = input("Administrator email: ").strip().lower()
    full_name = input("Administrator name: ").strip()
    password = getpass("Administrator password (10+ characters): ")
    validated = UserCreate(email=email, full_name=full_name, password=password)

    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.role == "admin")) is not None:
            print("An administrator already exists; no account was changed.")
            return
        if db.scalar(select(User.id).where(User.email == validated.email)) is not None:
            print("That email is already registered; no account was changed.")
            return
        db.add(
            User(
                email=validated.email,
                full_name=validated.full_name,
                password_hash=hash_password(validated.password),
                role="admin",
            )
        )
        db.commit()
    print("Administrator account created.")


if __name__ == "__main__":
    main()
