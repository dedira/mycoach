"""Write the OpenAPI document of the API to the repository, or check that it is current.

The committed document shows every change to the contract in review. Run it after a
change to a route or to a record the API returns; the git hook runs it with `--check`.
"""

import argparse
import json
import sys
from pathlib import Path

from mycoach.api.app import create_app

DOCUMENT = Path("docs/api/openapi.json")
"""Where the document is committed."""


def main(argv: list[str] | None = None) -> int:
    """Write the document, or compare it with the committed one.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code: an error when `--check` finds the document out of date.
    """
    parser = argparse.ArgumentParser(description="Write or check the OpenAPI document.")
    parser.add_argument("--check", action="store_true", help="fail if the document is stale")
    arguments = parser.parse_args(argv)
    current = json.dumps(create_app().openapi(), indent=2, ensure_ascii=False) + "\n"
    if not arguments.check:
        DOCUMENT.write_text(current, encoding="utf-8")
        return 0
    committed = DOCUMENT.read_text(encoding="utf-8") if DOCUMENT.is_file() else ""
    if committed != current:
        print(
            f"{DOCUMENT} is out of date: run mise run api:openapi",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
