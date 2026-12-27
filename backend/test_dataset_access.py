"""Set CV_TEST_DB=1 with DATABASE_URL pointing at disposable PostgreSQL."""
import os
import unittest
from types import SimpleNamespace

from database import engine
from models.db_models import DataFile


class PolicyTests(unittest.TestCase):
    def test_defaults(self):
        self.assertIn("allowed_groups", DataFile.__table__.columns)
        self.assertIn("user_access_enabled", DataFile.__table__.columns)

    def test_groups(self):
        from services.dataset_access import can_access, validate_groups
        file = SimpleNamespace(is_active=True, user_access_enabled=True, allowed_groups=["AUH"])
        self.assertTrue(can_access(file, " auh "))
        self.assertFalse(can_access(file, "ALL"))
        self.assertEqual(validate_groups([" auh ", "AUH", "OLD"], {"AUH"}, ["OLD"]), ["AUH", "OLD"])
        for groups in [[], ["ALL", "AUH"], [" "], [None], "ALL", None]:
            file.allowed_groups = groups
            self.assertFalse(can_access(file, "AUH"))
            with self.assertRaises(ValueError):
                validate_groups(groups, {"AUH"}, [])
        with self.assertRaises(ValueError):
            validate_groups(["NEW"], {"AUH"}, [])
        file.allowed_groups = ["ALL"]
        self.assertTrue(can_access(file, "DXB"))
        file.user_access_enabled = False
        self.assertFalse(can_access(file, "DXB"))

    @unittest.skipUnless(os.getenv("CV_TEST_DB") == "1", "requires disposable PostgreSQL")
    def test_migration(self):
        from services.dataset_access import migrate_access
        with engine.connect() as conn:
            sql = conn.exec_driver_sql
            sql("CREATE TEMP TABLE data_files (id int, is_active boolean)")
            sql("INSERT INTO data_files VALUES (1,true),(2,false)")
            migrate_access(conn)
            sql("""UPDATE data_files SET allowed_groups='["AUH"]', user_access_enabled=false WHERE id=1""")
            migrate_access(conn)
            self.assertEqual(sql("SELECT * FROM data_files ORDER BY id").all(),
                             [(1, True, ["AUH"], False, 0), (2, False, ["ALL"], True, 0)])
