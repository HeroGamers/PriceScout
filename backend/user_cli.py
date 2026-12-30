"""Local account administration for the PriceScout launcher."""

import argparse
import getpass
import json
import re
import sys
import tomllib
from pathlib import Path

from pricescout_collectors.cache import save
from pricescout_collectors.policy import valid_groups

from access import password_hash, users

USERS = Path(__file__).resolve().parents[1] / "data/users.toml"


def add_user(path: Path, name: str, groups: list[str], password: str):
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.@-]{0,99}", name):
        raise ValueError("Use a simple username of 1–100 characters")
    if not valid_groups(groups):
        raise ValueError("Supply at least one nonempty group")
    if not password or len(password.encode()) > 1024:
        raise ValueError("Password must contain 1–1024 bytes")
    digest = password_hash(password)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Serialize read-modify-write even when two administrators add users at once.
    lock = path.with_suffix(".lock")
    with lock.open("x"):
        try:
            if path.exists() and path.stat().st_size:
                previous = path.read_bytes().decode()
                if name in users(path):
                    raise ValueError("Username already exists")
            else:
                previous = ""
            memberships = json.dumps(list(dict.fromkeys(groups)), ensure_ascii=False)
            updated = (
                previous
                + ("\n\n" if previous else "")
                + f'[users."{name}"]\npassword_hash = "{digest}"\ngroups = {memberships}\n'
            )
            tomllib.loads(updated)
            save(path, updated)
        finally:
            lock.unlink()


def main(argv=None, path=USERS):
    parser = argparse.ArgumentParser(prog="pricescout user")
    add = parser.add_subparsers(required=True).add_parser(
        "add", help="Create a local account"
    )
    add.add_argument("username")
    add.add_argument("--group", action="append", help="Repeat for additional groups")
    add.add_argument(
        "--password-stdin", action="store_true", help="Read one line from a pipe"
    )
    args, extra = parser.parse_known_args(argv)
    if extra:
        parser.error(
            "Unexpected arguments. Use the password prompt or --password-stdin."
        )
    try:
        if args.password_stdin:
            if sys.stdin.isatty() or not args.group:
                parser.error("--password-stdin requires piped input and --group")
            password = sys.stdin.readline().rstrip("\r\n")
        else:
            if not sys.stdin.isatty():
                parser.error("Use --password-stdin and --group for scripts")
            if not args.group:
                args.group = [
                    g.strip() for g in input("Groups (comma-separated): ").split(",")
                ]
            password = getpass.getpass("Password: ")
            if password != getpass.getpass("Confirm password: "):
                parser.error("Passwords do not match")
        add_user(path, args.username, args.group, password)
    except FileExistsError:
        parser.error(
            "Account file locked. Check for another user command or stale users.lock."
        )
    except (
        OSError,
        EOFError,
        KeyError,
        TypeError,
        AttributeError,
        tomllib.TOMLDecodeError,
    ):
        parser.error("Cannot update accounts. Check input, permissions and users.toml.")
    except ValueError as exc:
        parser.error(str(exc))
    print(f"Added {args.username} to {', '.join(dict.fromkeys(args.group))}.")


if __name__ == "__main__":
    main()
