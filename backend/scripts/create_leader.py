"""Provision the local leader account."""
from app.enums import Role
from scripts.create_investigator import main

if __name__ == "__main__":
    main(Role.LEADER)
