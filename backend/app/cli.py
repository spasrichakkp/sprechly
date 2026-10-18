"""Sprechly admin commands: ``bash scripts/sprechly-admin.sh <command>`` (from the repository root).

    create-admin --username NAME   make NAME an admin with a new password; an existing
                                   account (e.g. the pre-login learner "sahil") keeps its data
    invite [--note T] [--uses N] [--days D] [--base-url URL]
                                   print a new invite code and registration link
    set-password --username NAME   set a new password (ends the account's logins)
    set-openrouter-key --username NAME
                                   store the account's own OpenRouter key (checked with OpenRouter)
    users                          list accounts

Passwords and keys are asked for interactively and never echoed or logged.
"""

import argparse
import asyncio
import getpass
import sys

from app.core.config import settings
from app.core.db_setup import run_migrations
from app.core.errors import DomainError
from app.models.auth import UserRole
from app.repositories import accounts
from app.schemas.auth import InviteCreate
from app.services.auth import admin
from app.services.auth.registration import MIN_PASSWORD_LENGTH, create_account
from app.services.learner.api_keys import set_openrouter_key_for_username
from app.services.learner.identity import DEFAULT_NATIVE_LANGUAGE


def _ask_password() -> str:
    first = getpass.getpass(f"Neues Passwort (mindestens {MIN_PASSWORD_LENGTH} Zeichen): ")
    if getpass.getpass("Passwort wiederholen: ") != first:
        raise SystemExit("Die Passwörter stimmen nicht überein.")
    return first


async def _create_admin(args: argparse.Namespace) -> None:
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        existing = await accounts.user_by_username(db, args.username)
        password = _ask_password()
        if existing is not None:
            user = await admin.set_password(db, existing.username, password, make_admin=True)
            print(f"{user.username} ist jetzt Admin; das Konto behält seine Daten.")
            return
        user = await create_account(
            db,
            username=args.username,
            display_name=args.display_name or args.username,
            native_language=args.native_language,
            password=password,
            role=UserRole.ADMIN,
        )
        print(f"Admin-Konto {user.username} angelegt.")


async def _invite(args: argparse.Namespace) -> None:
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        created = await admin.create_invite(
            db,
            InviteCreate(note=args.note, max_uses=args.uses, expires_in_days=args.days),
            created_by=None,
            base_url=args.base_url,
        )
    print(f"Einladungscode: {created.code}")
    print(f"Link:           {created.link}")
    print(f"Gültig bis:     {created.expires_at:%Y-%m-%d %H:%M} UTC · {created.max_uses}× nutzbar")


async def _set_password(args: argparse.Namespace) -> None:
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        user = await admin.set_password(db, args.username, _ask_password())
    print(f"Neues Passwort für {user.username} gesetzt; alle Anmeldungen wurden beendet.")


async def _set_openrouter_key(args: argparse.Namespace) -> None:
    from app.core.database import AsyncSessionLocal

    key = getpass.getpass("OpenRouter-Schlüssel (sk-or-…): ")
    async with AsyncSessionLocal() as db:
        user = await set_openrouter_key_for_username(db, args.username, key)
    print(f"OpenRouter-Schlüssel für {user.username} gespeichert (endet auf …{key.strip()[-4:]}).")


async def _users(_args: argparse.Namespace) -> None:
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        rows = await admin.list_accounts(db)
    for row in rows:
        state = "aktiv" if row.is_active else "deaktiviert"
        last = f"{row.last_login:%Y-%m-%d %H:%M}" if row.last_login else "nie"
        print(f"{row.id:>4}  {row.username:<30} {row.role.value:<6} {state:<12} letzte Anmeldung: {last}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sprechly-admin", description="Sprechly accounts and invites.")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create-admin", help="create an admin, or make an existing account admin")
    create.add_argument("--username", required=True)
    create.add_argument("--display-name", help="how Mira addresses the admin (new accounts)")
    create.add_argument("--native-language", default=DEFAULT_NATIVE_LANGUAGE, help="language code, e.g. pa, en, tr")
    create.set_defaults(run=_create_admin)

    invite = commands.add_parser("invite", help="create an invite code")
    invite.add_argument("--note", help="who the invite is for (only admins see it)")
    invite.add_argument("--uses", type=int, default=1, help="how many accounts may register with it")
    invite.add_argument("--days", type=int, default=None, help=f"valid for (default {settings.INVITE_DEFAULT_DAYS})")
    invite.add_argument("--base-url", default=None, help=f"address in the link (default {settings.PUBLIC_BASE_URL})")
    invite.set_defaults(run=_invite)

    password = commands.add_parser("set-password", help="set a new password for an account")
    password.add_argument("--username", required=True)
    password.set_defaults(run=_set_password)

    openrouter = commands.add_parser("set-openrouter-key", help="store an account's own OpenRouter key")
    openrouter.add_argument("--username", required=True)
    openrouter.set_defaults(run=_set_openrouter_key)

    users = commands.add_parser("users", help="list accounts")
    users.set_defaults(run=_users)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    run_migrations()  # the database may be new, or older than the account tables
    try:
        asyncio.run(args.run(args))
    except DomainError as error:
        print(f"Fehler: {error.detail}", file=sys.stderr)
        return 1
    except ValueError as error:  # pydantic validation of the invite options
        print(f"Fehler: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
