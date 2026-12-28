"""Apply or verify the database roles that protect the audit history.

Run as the schema owner. A release applies the same grants after its migrations.
"""

import argparse
import asyncio

from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.db.audit_privileges import (
    apply_privileges,
    privilege_problems,
    runtime_roles_exist,
)


async def run(*, apply: bool) -> None:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            if not await runtime_roles_exist(connection):
                raise SystemExit(
                    "The runtime roles do not exist. Create them first; "
                    "see docs/AUDIT_LOGGING.md."
                )
            if apply:
                await apply_privileges(connection)
            if problems := await privilege_problems(connection):
                raise SystemExit("\n".join(["Unexpected privileges:", *problems]))
        print("Only the audit worker can write the audit history.")
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--check", action="store_true")
    asyncio.run(run(apply=parser.parse_args().apply))


if __name__ == "__main__":
    main()
