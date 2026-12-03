"""Provision a local analyst without exposing public role assignment."""
from app.enums import Role
from scripts.create_investigator import main

if __name__ == "__main__":
    main(Role.ANALYST)
