"""Provision a local investigator without exposing public role assignment."""
import argparse
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.database import get_engine
from app.enums import Role
from app.models.user import User
from app.schemas.auth import Credentials


def main(role=Role.INVESTIGATOR):
    parser = argparse.ArgumentParser(description=f"Provision a local {role.value} account.")
    parser.add_argument("username")
    args = parser.parse_args()
    password = getpass(f"{role.value.capitalize()} password: ")
    if password != getpass("Confirm password: "):
        parser.exit(1, "Passwords do not match.\n")
    try:
        credentials = Credentials(username=args.username, password=password)
    except ValidationError:
        parser.exit(1, "Use a valid username and a password of 12–128 characters.\n")

    username = credentials.username.lower()
    try:
        with Session(get_engine()) as session:
            if session.scalar(select(User.id).where(User.username == username)) is not None:
                parser.exit(1, f"Choose a new {role.value} username.\n")
            session.add(User(username=username, password_hash=hash_password(password), role=role.value))
            session.commit()
    except IntegrityError:
        parser.exit(1, f"Choose a new {role.value} username.\n")
    print(f"Created {role.value} {username}.")


if __name__ == "__main__":
    main()
