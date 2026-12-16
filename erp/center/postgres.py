"""Housekeeping for the ERP's schema when it runs on Postgres (Supabase). Does nothing on SQLite."""
from django.db import connection

from config.database import SCHEMA


def prepare_schema():
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute(f"create schema if not exists {SCHEMA}")


def lock_down_schema():
    """Keep the ERP's tables away from Supabase's API roles, also for tables added by later migrations.

    The schema is not exposed through the Data API; this is defense in depth. The ERP itself connects as the
    table owner, which bypasses RLS, so enabling it changes nothing for the ERP."""
    if connection.vendor != "postgresql":
        return
    quote = connection.ops.quote_name
    with connection.cursor() as cursor:
        cursor.execute("select tablename from pg_tables where schemaname = %s and not rowsecurity", [SCHEMA])
        for (table,) in cursor.fetchall():
            cursor.execute(f"alter table {SCHEMA}.{quote(table)} enable row level security")
        cursor.execute("select rolname from pg_roles where rolname in ('anon', 'authenticated') order by 1")
        roles = ", ".join(["public"] + [name for (name,) in cursor.fetchall()])
        for kind in ("schema", "all tables in schema", "all sequences in schema"):
            cursor.execute(f"revoke all on {kind} {SCHEMA} from {roles}")
