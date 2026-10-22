"""Explicit guarded migration command for disposable test databases only."""

import argparse
import os

from tests.support.environment import (
    configure_test_environment,
    validate_test_database_url,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Upgrade a local disposable TEST_DATABASE_URL to Alembic head."
    )
    parser.parse_args()
    target = os.environ.get("TEST_DATABASE_URL")
    if not target:
        parser.error(
            "TEST_DATABASE_URL is required; application DATABASE_URL is never used."
        )
    try:
        validate_test_database_url(target)
    except ValueError as error:
        parser.error(str(error))
    configure_test_environment()

    from alembic.config import Config

    from alembic import command

    command.upgrade(Config("alembic.ini"), "head")


if __name__ == "__main__":
    main()
