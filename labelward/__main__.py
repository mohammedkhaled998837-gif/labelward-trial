"""Run Labelward: python3 -m labelward

Environment: LABELWARD_HOST (default 127.0.0.1), LABELWARD_PORT
(default 8763), LABELWARD_DB (default data/labelward.sqlite3).
"""

import os
import re
import sys
import unicodedata

from .observability import configure_logging, log
from .store import Store
from .store_common import StoreError
from .web import make_server


def _control_code(value: str) -> str | None:
    for char in value:
        if char != "\t" and unicodedata.category(char) == "Cc":
            return f"U+{ord(char):04X}"
    return None


def _startup_env() -> tuple[str, int, str]:
    """Read the startup environment as typed, refusing by name.

    ``int()`` also reads spellings nobody chose as a port — ``87_63``
    and ``+8763`` — and an empty LABELWARD_DB would open a silent
    temporary database that vanishes on exit. Those refuse startup
    naming the variable; Arabic-Indic digits and space/tab padding
    are the same port as typed, and the defaults are unchanged.
    """
    host = os.environ.get("LABELWARD_HOST", "127.0.0.1")
    code = _control_code(host)
    if code is not None:
        raise StoreError(f"LABELWARD_HOST contains control character {code}; remove it")
    if not host or any(char.isspace() for char in host):
        raise StoreError(
            f"LABELWARD_HOST must be one host name or address, got {host!r}"
        )
    typed_port = os.environ.get("LABELWARD_PORT", "8763")
    code = _control_code(typed_port)
    if code is not None:
        raise StoreError(f"LABELWARD_PORT contains control character {code}; remove it")
    if not re.fullmatch(r"[ \t]*\d+[ \t]*", typed_port):
        raise StoreError(
            "LABELWARD_PORT must be a plain whole number from 1 to "
            f"65535, got {typed_port!r}"
        )
    digits = typed_port.strip(" \t").lstrip("0\u0660")
    if len(digits) > 5:
        raise StoreError(
            "LABELWARD_PORT must be a plain whole number from 1 to "
            "65535, got a number with more than 5 digits"
        )
    port = int(digits) if digits else 0
    if not 1 <= port <= 65535:
        raise StoreError(
            "LABELWARD_PORT must be a plain whole number from 1 to "
            f"65535, got {typed_port!r}"
        )
    db_path = os.environ.get("LABELWARD_DB", "data/labelward.sqlite3")
    code = _control_code(db_path)
    if code is not None:
        raise StoreError(f"LABELWARD_DB contains control character {code}; remove it")
    if not db_path:
        raise StoreError(
            "LABELWARD_DB is empty; name the database file, or unset "
            "it for the default data/labelward.sqlite3"
        )
    return host, port, db_path


USAGE = """usage: labelward [--help]

Start the local Labelward screen and serve it until Ctrl-C.
Configuration is by environment variable:
  LABELWARD_HOST  address to bind (default 127.0.0.1)
  LABELWARD_PORT  port of the local web screen (default 8763)
  LABELWARD_DB    SQLite database file (default data/labelward.sqlite3)
  LABELWARD_ERROR_TRACKING_URL
                  optional http(s) endpoint for unexpected-error
                  reports (type, place, method, route only);
                  unset means off
"""


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args in (["--help"], ["-h"]):
        print(USAGE, end="")
        return 0
    if args:
        print(
            f"Labelward: unknown argument {args[0]!r}; "
            "nothing was started. Run labelward --help for usage.",
            file=sys.stderr,
        )
        return 2
    configure_logging()
    try:
        host, port, db_path = _startup_env()
        store = Store(db_path)
    except StoreError as exc:
        log.error("cannot_start", error=str(exc))
        print(f"Labelward cannot start: {exc}", file=sys.stderr)
        return 1
    try:
        server = make_server(store, host, port)
    except OSError as exc:
        store.close()
        log.error("cannot_start", error=str(exc))
        print(
            f"Labelward cannot start: cannot listen on {host}:{port}: {exc}",
            file=sys.stderr,
        )
        return 1
    log.info("listening", host=host, port=port, database=db_path)
    print(f"Labelward on http://{host}:{port}/ (database {db_path})")
    print("Stop with Ctrl-C.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
