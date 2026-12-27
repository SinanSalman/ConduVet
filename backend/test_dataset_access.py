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


@unittest.skipUnless(os.getenv("CV_TEST_DB") == "1", "requires disposable PostgreSQL and httpx")
class AccessAPI(unittest.TestCase):
    def setUp(self):
        from uuid import uuid4
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from auth.jwt import get_current_admin, get_current_user
        from database import Base, get_db
        from models.db_models import AppUser, DataRecord, SchemaDefinition
        from routers import admin, data
        schema = "cvtest_" + uuid4().hex
        with engine.begin() as c:
            c.exec_driver_sql(f"CREATE SCHEMA {schema}")

        def cleanup():
            with engine.begin() as c:
                c.exec_driver_sql(f"DROP SCHEMA {schema} CASCADE")
        self.addCleanup(cleanup)
        scoped = create_engine(engine.url, connect_args={"options": f"-csearch_path={schema}"})
        self.addCleanup(scoped.dispose)
        Base.metadata.create_all(scoped)
        self.session = sessionmaker(scoped, autoflush=False)

        def sessions():
            with self.session() as db:
                yield db

        app = FastAPI()
        app.include_router(data.router)
        app.include_router(admin.router)
        app.dependency_overrides[get_db] = sessions
        self.uid = "D"
        app.dependency_overrides[get_current_user] = lambda: {"sub": self.uid}
        app.dependency_overrides[get_current_admin] = lambda: {"sub": "ADMIN"}
        self.client = TestClient(app, headers={"X-Real-IP": "127.0.0.1"})
        with self.session.begin() as db:
            for uid, group in [("A", "AUH"), ("D", "DXB"), ("V", "DXB"), ("X", "ALL")]:
                db.add(AppUser(userid=uid, group_name=group, name=uid, email=uid, password_hash="",
                               role="Vetter" if uid == "V" else "Normal"))
            for i in (1, 2):
                db.add(DataFile(id=i, filename=str(i), display_name=str(i)))
            db.flush()
            db.add(SchemaDefinition(file_id=1, field_name="Fixed", data_type="Text", is_protected=True))
            for i, uid in enumerate(["D", "A", "D"], 1):
                db.add(DataRecord(file_id=2 if i == 3 else 1, owner=uid, is_locked=True,
                                  locked_by=uid, record_status="Old", record_data={"Fixed": "ok"}))

    def patch(self, revision=0, **settings):
        return self.client.patch("/api/admin/files/1/access", json=dict(access_revision=revision, **settings))

    def test_routes(self):
        c = self.client
        self.assertEqual(c.get("/api/admin/access-groups").json(), ["AUH", "DXB"])
        self.assertEqual(self.patch(allowed_groups=[]).status_code, 422)
        self.assertEqual(self.patch(allowed_groups=["auh"]).status_code, 200)
        self.assertEqual(self.patch(user_access_enabled=False).status_code, 409)
        for self.uid in ("V", "D", "X", "REMOVED"):
            self.assertNotIn(1, [f["id"] for f in c.get("/api/files").json()])
            for method, path in [("GET", p) for p in ("schema", "records", "locks", "access",
                    "edited-fields", "records/1/history/Fixed")] + [
                    ("POST", p) for p in ("submit", "records/new", "records/1/lock",
                                          "records/1/unlock")] + [("DELETE", "records/1")]:
                for file_id in (1, 999):
                    res = c.request(method, f"/api/files/{file_id}/{path}", json=[])
                    self.assertEqual((res.status_code, res.json()), (404, {"detail": "File not found"}), path)
        self.uid = "A"
        self.assertEqual([r["id"] for r in c.get("/api/files/1/records").json()], [2])
        self.assertEqual(c.post("/api/files/1/records/3/lock").status_code, 404)
        self.assertEqual(c.post("/api/files/1/submit", json=[{"id": 2, "data": {"Fixed": "x"}}]).status_code, 422)
        self.assertEqual(c.get("/api/files/1/locks").json()[0]["id"], 2)
        self.assertEqual(self.patch(1, user_access_enabled=False).status_code, 200)
        self.assertEqual(c.get("/api/files/1/access").status_code, 404)
        self.assertEqual(c.put("/api/admin/files/1/records", json=[{"id": 2, "data": {}}]).status_code, 200)
        self.assertEqual(self.patch(2, allowed_groups=["DXB"]).status_code, 200)
        self.assertEqual(self.patch(3, user_access_enabled=True).status_code, 200)
        self.assertEqual(c.get("/api/files/1/access").status_code, 404)
        self.uid = "D"
        self.assertEqual(c.get("/api/files/1/locks").json(), [])
        self.assertEqual(len(c.get("/api/files/2/locks").json()), 1)
        self.assertEqual(self.patch(4, allowed_groups=["ALL"]).status_code, 200)
        c.delete("/api/admin/files/1")
        self.assertEqual(self.patch(5, user_access_enabled=True).status_code, 404)

    def test_concurrent_revocation(self):
        from concurrent.futures import ThreadPoolExecutor
        from models.db_models import DataRecord
        with self.session() as db, ThreadPoolExecutor() as pool:
            file = db.query(DataFile).filter_by(id=1).with_for_update().one()
            file.user_access_enabled = False
            db.flush()
            pending = pool.submit(self.client.post, "/api/files/1/submit",
                                  json=[{"id": 1, "data": {"Fixed": "ok", "Other": "edit"}}])
            try:
                with self.assertRaises(TimeoutError):
                    pending.result(timeout=0.25)
            finally:
                db.commit()
            self.assertEqual(pending.result().status_code, 404)
            self.assertNotIn("Other", db.get(DataRecord, 1).record_data)

    def test_roster_and_rollback(self):
        import tempfile
        from unittest.mock import patch
        from models.db_models import AppConfig, DataRecord
        with patch("routers.admin.release_excluded_locks", side_effect=RuntimeError("rollback")):
            with self.assertRaises(RuntimeError):
                self.patch(user_access_enabled=False)
        with self.session() as db:
            self.assertTrue(db.get(DataFile, 1).user_access_enabled)
            self.assertTrue(db.get(DataRecord, 1).is_locked)
        self.assertEqual(self.patch(allowed_groups=["DXB"]).status_code, 200)
        with tempfile.TemporaryDirectory() as directory:
            with self.session.begin() as db:
                db.add(AppConfig(title="Test", admin_account="ADMIN", admin_pass_hash="test",
                                 users_file_path=directory + "/users.csv"))
            roster = "userid,name,password,email,group,role\nD,D,,d@example.org,AUH,Normal\n"
            res = self.client.post("/api/admin/config/users", files={"users_file": ("users.csv", roster)})
            self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(self.client.get("/api/files/1/access").status_code, 404)
        self.assertEqual(self.client.get("/api/files/2/access").status_code, 200)
        with self.session() as db:
            self.assertFalse(db.get(DataRecord, 1).is_locked)
            self.assertTrue(db.get(DataRecord, 3).is_locked)

    def test_batch_conflict(self):
        from models.db_models import DataRecord
        for missing in (999, 3, 2):
            response = self.client.post("/api/files/1/submit", json=[
                {"id": 1, "data": {"Fixed": "ok", "Other": "draft"}},
                {"id": missing, "data": {}},
            ])
            self.assertEqual(response.status_code, 409)
            with self.session() as db:
                self.assertNotIn("Other", db.get(DataRecord, 1).record_data)

    def test_current_export_scope(self):
        from models.db_models import AppUser, DataRecord
        self.uid = "V"
        with self.session.begin() as db:
            record = db.get(DataRecord, 1)
            record.group_name = "DXB"
        def scope():
            return self.client.get("/api/files/1/access?include_records=true").json()
        self.assertIn(1, scope()["record_ids"])
        with self.session.begin() as db:
            db.get(AppUser, "V").group_name = "AUH"
        current = scope()
        self.assertEqual(current["group"], "AUH")
        self.assertNotIn(1, current["record_ids"])

    def test_roster_wait_does_not_block_event_loop(self):
        import tempfile
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from models.db_models import AppConfig
        from sqlalchemy import event
        waiting = Event()
        with tempfile.TemporaryDirectory() as directory, self.client as client:
            with self.session.begin() as db:
                db.add(AppConfig(title="Test", admin_account="ADMIN", admin_pass_hash="test",
                                 users_file_path=directory + "/users.csv"))
            def query(conn, cursor, statement, *args):
                if "data_files" in statement and "FOR UPDATE" in statement:
                    waiting.set()
            event.listen(self.session.kw["bind"], "before_cursor_execute", query)
            roster = "userid,name,password,email,group,role\nD,D,,d@example.org,DXB,Normal\n"
            with ThreadPoolExecutor() as pool, self.session() as db:
                db.query(DataFile).filter_by(id=1).with_for_update(read=True).one()
                upload = pool.submit(client.post, "/api/admin/config/users",
                                     files={"users_file": ("users.csv", roster)})
                try:
                    self.assertTrue(waiting.wait(3))
                    self.assertEqual(pool.submit(client.get, "/api/files").result(2).status_code, 200)
                finally:
                    db.rollback()
                self.assertEqual(upload.result().status_code, 200)
