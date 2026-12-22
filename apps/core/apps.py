from django.apps import AppConfig
from django.db.models.signals import post_migrate


def enable_row_level_security(using, **kwargs):
    """Close Supabase's public REST API to our tables.

    Supabase lets its `anon` role read every table in `public` unless row level
    security is on. Django connects as the table owner, which RLS does not restrict,
    so no policies are needed. Runs after each migrate to cover new tables.
    """
    from django.db import connections

    connection = connections[using]
    if connection.vendor != "postgresql":
        return
    connection.check_constraints()  # flush deferred FK checks; ALTER TABLE refuses to run while any are pending
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT quote_ident(tablename) FROM pg_tables "
            "WHERE schemaname = 'public' AND NOT rowsecurity AND tableowner = current_user"
        )
        for (table,) in cursor.fetchall():
            cursor.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"

    def ready(self):
        post_migrate.connect(enable_row_level_security, sender=self)
