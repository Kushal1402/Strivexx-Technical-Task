"""Command-line tasks. Usage: python -m app.cli create-admin [--reset-password]

create-admin reads ADMIN_NAME, ADMIN_EMAIL and ADMIN_PASSWORD from the settings (.env), checks
them with the registration rules, and creates or updates the admin account. Admin credentials
are never seeded by a migration (D-13). The password is never printed.
"""

import argparse
import sys

from pydantic import ValidationError

from app.core.config import settings
from app.core.logging import mask_email
from app.db.session import SessionLocal
from app.schemas.auth import RegisterIn
from app.services import user_service

# The registration fields, named after the settings they came from.
SETTING_NAMES = {"name": "ADMIN_NAME", "email": "ADMIN_EMAIL", "password": "ADMIN_PASSWORD"}


def create_admin(*, reset_password: bool) -> int:
    try:
        admin = RegisterIn(
            name=settings.ADMIN_NAME,
            email=settings.ADMIN_EMAIL,
            password=settings.ADMIN_PASSWORD.get_secret_value(),
        )
    except ValidationError as exc:
        # Only the field and the message: a Pydantic error would otherwise include the input.
        for error in exc.errors():
            field = str(error["loc"][0])
            message = error["msg"].removeprefix("Value error, ")
            print(f"{SETTING_NAMES.get(field, field)}: {message}", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        user = user_service.ensure_admin(
            db,
            name=admin.name,
            email=admin.email,
            password=admin.password,
            reset_password=reset_password,
        )
    print(f"Admin ready: {mask_email(user.email)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser(
        "create-admin", help="Create the admin account from ADMIN_* settings (idempotent)."
    )
    create.add_argument(
        "--reset-password",
        action="store_true",
        help="Also set an existing admin's password to ADMIN_PASSWORD.",
    )
    args = parser.parse_args()

    if args.command == "create-admin":
        return create_admin(reset_password=args.reset_password)
    return 1


if __name__ == "__main__":
    sys.exit(main())
