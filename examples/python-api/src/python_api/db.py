"""Database access: one short-lived connection per request.

The connection is configured by the standard PG* environment variables (PGHOST, PGPORT,
PGDATABASE, PGUSER, PGPASSWORD), which the ai-dev compose override sets.
"""

import psycopg


class DatabaseError(Exception):
    """The database could not be queried."""


def info() -> dict[str, str]:
    """Return the database name and a pgvector value, proving the extension works."""
    try:
        with psycopg.connect(connect_timeout=3) as connection:
            row = connection.execute(
                "select current_database(), '[1,2,3]'::vector::text"
            ).fetchone()
    except psycopg.Error as error:
        raise DatabaseError("database not reachable") from error
    if row is None:
        raise DatabaseError("the query returned no row")
    return {"database": str(row[0]), "vector": str(row[1])}
