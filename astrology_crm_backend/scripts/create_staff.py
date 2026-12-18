"""Controlled CLI for provisioning internal staff accounts and resetting passwords."""

import argparse
import asyncio
import sys
from pathlib import Path

# Ensure backend root is importable when invoked directly as a script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app.main  # noqa: F401, E402  -- ensure all SQLAlchemy models/mappers are registered
from app.core.database import AsyncSessionLocal  # noqa: E402
from app.core.enums import UserRole
from app.modules.users.schemas import StaffCreate
from app.modules.users.service import create_staff_user, reset_staff_password


async def _run_create(args: argparse.Namespace) -> int:
    payload = StaffCreate(
        employee_code=args.employee_code,
        full_name=args.full_name,
        email=args.email,
        mobile=args.mobile,
        password=args.password,
        role=UserRole(args.role),
        is_active=True,
    )
    async with AsyncSessionLocal() as db:
        user = await create_staff_user(db, payload)
        print(
            f"Provisioned staff account: id={user.id} code={user.employee_code} "
            f"role={user.role.value} email={user.email}"
        )
    return 0


async def _run_reset_password(args: argparse.Namespace) -> int:
    async with AsyncSessionLocal() as db:
        user = await reset_staff_password(
            db, email=args.email, new_password=args.password
        )
        print(
            f"Password reset completed for employee_code={user.employee_code} "
            f"email={user.email}"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Astrology CRM internal staff provisioning CLI"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_cmd = subparsers.add_parser(
        "create-user", help="Provision a new TELECALLER or ASTROLOGER account"
    )
    create_cmd.add_argument("--employee-code", required=True)
    create_cmd.add_argument("--full-name", required=True)
    create_cmd.add_argument("--email", required=True)
    create_cmd.add_argument("--mobile", required=True)
    create_cmd.add_argument("--password", required=True)
    create_cmd.add_argument(
        "--role",
        required=True,
        choices=[UserRole.TELECALLER.value, UserRole.ASTROLOGER.value],
    )

    reset_cmd = subparsers.add_parser(
        "reset-password", help="Reset a staff user's password"
    )
    reset_cmd.add_argument("--email", required=True)
    reset_cmd.add_argument("--password", required=True)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "create-user":
        return asyncio.run(_run_create(args))
    if args.command == "reset-password":
        return asyncio.run(_run_reset_password(args))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
