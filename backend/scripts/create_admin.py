"""Provision the first local administrator."""
from app.enums import Role
from scripts.create_investigator import main

if __name__ == "__main__":
    main(Role.ADMIN)
