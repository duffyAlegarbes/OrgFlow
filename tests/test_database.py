from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings

from apps.core.apps import enable_row_level_security


class RowLevelSecurityTests(SimpleTestCase):
    def run_hook(self, vendor, tables=()):
        conn = mock.MagicMock(vendor=vendor)
        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.fetchall.return_value = [(t,) for t in tables]
        with mock.patch("django.db.connections", {"default": conn}):
            enable_row_level_security(using="default")
        return conn, [c.args[0] for c in cursor.execute.call_args_list]

    def test_enabled_on_every_unprotected_postgres_table(self):
        conn, sql = self.run_hook("postgresql", ["auth_user", '"Odd"'])
        conn.check_constraints.assert_called_once()
        self.assertEqual(sql[1:], [
            "ALTER TABLE public.auth_user ENABLE ROW LEVEL SECURITY",
            'ALTER TABLE public."Odd" ENABLE ROW LEVEL SECURITY',
        ])

    def test_other_databases_untouched(self):
        conn, sql = self.run_hook("sqlite")
        self.assertEqual(sql, [])
        conn.check_constraints.assert_not_called()


class SeedGuardTests(TestCase):
    @override_settings(DEBUG=True)
    def test_refuses_remote_database(self):
        with mock.patch.dict(connection.settings_dict, {"HOST": "db.example.com"}), self.assertRaisesMessage(CommandError, "remote database"):
            call_command("seed_orgflow")
