"""Round-trip retained deletion only in a local disposable database."""

import subprocess
import sys

from sqlalchemy.engine import make_url

from app.core.config import get_settings


def main():
    url = make_url(get_settings().database_url)
    if url.host not in {"localhost", "127.0.0.1"} or not any(
        word in (url.database or "") for word in ("test", "validation")
    ):
        raise SystemExit("Use a local disposable validation/test database only")
    for args in [
        ["upgrade", "head"],
        ["downgrade", "20261007_0013"],
        ["upgrade", "head"],
        ["check"],
    ]:
        # The migration itself refuses to drop metadata if deleted accounts exist.
        subprocess.run([sys.executable, "-m", "alembic", *args], check=True)
    print("User deletion migration upgrade/downgrade/upgrade/schema check passed")


if __name__ == "__main__":
    main()
