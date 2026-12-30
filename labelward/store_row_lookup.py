"""The batch-scoped row lookup the store modules share.

Each caller passes its own SQL verbatim (never built from a table
name) and its own label for the refusal; the lookup, the
not-found-in-this-batch message, and the row return live here once.
Keyword-only ids keep the (batch, entry) wrapper signature and the
(entry, batch) SQL parameter order impossible to swap silently.
"""

import sqlite3
from typing import cast

from .store_common import StoreError


def batch_row(
    db: sqlite3.Connection,
    sql: str,
    label: str,
    *,
    entry_id: int,
    batch_id: int,
) -> sqlite3.Row:
    row = db.execute(sql, (entry_id, batch_id)).fetchone()
    if row is None:
        raise StoreError(
            f"{label} {entry_id} not found in this batch; nothing was changed"
        )
    return cast(sqlite3.Row, row)
