import copy
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch
from zipfile import ZipFile

from cto import domain as d
from cto.backups import Backups
from cto.reports import report
from cto.store import Store, validate_snapshot


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.store = Store(self.path / "workspace.sqlite3")

    @property
    def revision(self):
        return self.store.view()["revision"]

    def save(self, kind, identifier=None, **data):
        return self.store.save({"revision": self.revision, "id": identifier, "kind": kind, "data": data})

    def project(self, name, parent=None):
        return self.save("project", name=name, parent_id=parent, purpose="Cải thiện chất lượng",
                         note="", status="active", progress=0)["record"]

    def transfer_setup(self, end=None):
        source, target = self.project("Gốc"), self.project("Đích")
        person = self.save("person", name="Minh", email="", note="")["record"]
        assigned = self.save("assignment", project_id=source["id"], person_id=person["id"], role="backend",
                             start="2026-01-01", end=end, note="Duy trì")["record"]
        return source, target, person, assigned

    def test_deep_tree_cycle_and_close_independent(self):
        root = self.project("Gốc")
        parent = root
        for index in range(12):
            parent = self.project(f"Cấp {index}", parent["id"])
        before = self.revision
        with self.assertRaisesRegex(d.DomainError, "vòng lặp"):
            self.save("project", root["id"], **{**root["data"], "parent_id": parent["id"]})
        self.assertEqual(self.revision, before)
        closed = self.store.record_action(root["id"], "close", self.revision)["event"]
        self.assertEqual(len(closed["changes"]), 1)
        self.store.undo(closed["id"], self.revision)
        rows = self.store.view()["records"]
        self.assertEqual(len(d.descendants([root["id"]], rows)), 13)
        self.assertTrue(all(row["data"]["status"] == "active" for row in rows))

    def test_child_copies_current_assignments_and_supports_multiple_roles(self):
        parent = self.project("Gốc")
        person = self.save("person", name="Minh", email="", note="")["record"]
        for role, end in [("backend", None), ("tester", None), ("si", "2025-01-01")]:
            self.save("assignment", project_id=parent["id"], person_id=person["id"], role=role,
                      start="2024-01-01", end=end, note="")
        child = self.project("Con", parent["id"])
        rows = [row for row in self.store.view()["records"] if row["data"].get("project_id") == child["id"]]
        self.assertEqual({row["data"]["role"] for row in rows}, {"backend", "tester"})
        self.assertTrue(all(row["data"]["start"] == d.today() for row in rows))
        self.store.record_action(rows[0]["id"], "delete", self.revision)
        original = [row for row in self.store.view()["records"]
                    if row["data"].get("project_id") == parent["id"] and not row["deleted"]]
        self.assertEqual(len(original), 3)

    def test_workloads_exclude_folders_inactive_projects_and_duplicate_roles(self):
        folder = self.project("Nhóm hệ thống")
        busy = self.project("Dịch vụ nhiều việc", folder["id"])
        unknown = self.project("Dịch vụ chưa đánh giá", folder["id"])
        stopped = self.project("Hệ thống ngưng vận hành")
        self.save("project", folder["id"], **{**folder["data"], "load": 3})
        self.save("project", busy["id"], **{**busy["data"], "load": 3})
        self.save("project", stopped["id"], **{**stopped["data"], "load": 3, "status": "stopped"})
        person = self.save("person", name="Linh", email="", phone="+84 0123 4567", address="Hà Nội", note="")["record"]
        for project, roles, start, end in [
            (folder, ["manager"], "2026-01-01", None),
            (busy, ["backend", "tester"], "2026-01-01", None),
            (unknown, ["frontend"], "2026-01-01", None),
            (stopped, ["manager"], "2026-01-01", None),
            (busy, ["si"], "2026-12-09", None),
            (busy, ["manager"], "2026-01-01", "2026-12-08"),
        ]:
            self.save("assignment", project_id=project["id"], person_id=person["id"], roles=roles,
                      start=start, end=end, note="")
        with patch("cto.domain.today", return_value="2026-12-08"):
            partial = self.store.view()["portfolio"]
            self.assertNotIn(folder["id"], partial["leaf_projects"])
            self.assertEqual(partial["people"][person["id"]],
                             {"projects": sorted([busy["id"], unknown["id"]]), "score": 4, "label": "Cao"})
            self.save("project", unknown["id"], **{**unknown["data"], "load": 1, "status": "unofficial_operation"})
            self.assertEqual(self.store.view()["portfolio"]["people"][person["id"]]["label"], "Cao")
            self.save("project", busy["id"], **{**busy["data"], "load": 4})
            view = self.store.view()
            self.assertEqual(view["portfolio"]["people"][person["id"]]["label"], "Quá tải")
            workbook = report(view, "people", [], include_children=True)
            project_workbook = report(view, "projects", [folder["id"]], include_children=True)
        with ZipFile(io.BytesIO(workbook)) as book:
            roster = book.read("xl/worksheets/sheet1.xml").decode()
            self.assertIn('<c r="G2"><v>2</v></c>', roster)
            self.assertIn('<c r="H2"><v>5</v></c>', roster)
            self.assertIn("Quá tải", roster)
            self.assertNotIn("Hệ thống ngưng vận hành", roster)
        with ZipFile(io.BytesIO(project_workbook)) as book:
            project_sheet = book.read("xl/worksheets/sheet1.xml").decode()
            self.assertIn("Nhóm hệ thống", project_sheet)
            self.assertIn("Rất cao", project_sheet)
            self.assertNotIn("Thư mục", project_sheet)
            self.assertNotIn('r="G2"', project_sheet)
        self.assertEqual(validate_snapshot(self.store.export())[0][person["id"]]["data"]["address"], "Hà Nội")

    def test_workload_settings_apply_to_legacy_defaults_and_can_be_undone(self):
        source, _, person, _ = self.transfer_setup()
        spare = self.save("person", name="Linh", email="", note="")["record"]
        self.assertIsNone(source["data"]["load"])
        portfolio = self.store.view()["portfolio"]
        self.assertEqual(portfolio["people"][person["id"]], {"projects": [source["id"]], "score": 1, "label": "Thấp"})
        self.assertEqual(portfolio["people"][spare["id"]], {"projects": [], "score": 0, "label": "Thấp"})

        data = d.DEFAULT_WORKLOAD_SETTINGS | {
            "low_points": 2, "medium_points": 3, "high_points": 5, "very_high_points": 8,
            "medium_from": 2, "high_from": 6, "overload_from": 10,
        }
        for invalid in [{"medium_points": 2}, {"overload_from": 4}, {"low_points": 0}, {"medium_from": True}]:
            with self.assertRaises(d.DomainError):
                self.save("workload_settings", **(data | invalid))
        result = self.save("workload_settings", **data)
        with self.assertRaisesRegex(d.DomainError, "chỉ có một công thức"):
            self.save("workload_settings", **data)

        view = Store(self.store.filename).view()
        self.assertEqual(view["portfolio"]["workload_settings"]["current"], data)
        self.assertEqual(view["portfolio"]["people"][person["id"]]["label"], "Trung")
        workbook = report(view, "people", [], include_children=False, person_id=person["id"])
        with ZipFile(io.BytesIO(workbook)) as book:
            roster = book.read("xl/worksheets/sheet1.xml").decode()
            self.assertIn('<c r="H2"><v>2</v></c>', roster)
            self.assertIn("Trung", roster)
        validate_snapshot(self.store.export())

        updated = self.save("workload_settings", result["record"]["id"], **(data | {"medium_from": 3}))
        self.assertEqual(self.store.view()["portfolio"]["people"][person["id"]]["label"], "Thấp")
        self.store.undo(updated["event"]["id"], self.revision)
        self.assertEqual(self.store.view()["portfolio"]["workload_settings"]["current"], data)
        self.store.undo(result["event"]["id"], self.revision)
        self.assertEqual(self.store.view()["portfolio"], portfolio)
        validate_snapshot(self.store.export())

    def test_role_loads_and_branch_totals_use_open_leaf_projects(self):
        root = self.project("Danh mục")
        branch = self.project("Nhóm dịch vụ", root["id"])
        app = self.project("Ứng dụng", branch["id"])
        other = self.project("Ứng dụng phụ", root["id"])
        stopped = self.project("Ứng dụng cũ", branch["id"])
        people = {name: self.save("person", name=name, email="", note="")["record"]["id"]
                  for name in ("Tester", "Dev", "Hai vai trò")}
        self.save("project", root["id"], **(root["data"] | {"load": 4}))
        self.save("project", branch["id"], **(branch["data"] | {"load": 4}))
        self.save("project", stopped["id"], **(stopped["data"] | {"load": 4, "status": "stopped"}))
        saved = self.save("project", app["id"], **(app["data"] | {"load": 2, "role_loads": {
            "tester": 3, "backend": 1, "manager": 4,
        }}))
        for person, project, roles, start in [
            ("Tester", app, ["tester"], "2026-01-01"),
            ("Dev", app, ["backend"], "2026-01-01"),
            ("Hai vai trò", app, ["backend", "tester"], "2026-01-01"),
            ("Hai vai trò", app, ["manager"], "2026-12-09"),
            ("Hai vai trò", other, ["tester"], "2026-01-01"),
            ("Hai vai trò", stopped, ["tester"], "2026-01-01"),
        ]:
            self.save("assignment", project_id=project["id"], person_id=people[person], roles=roles,
                      start=start, end=None, note="")
        with patch("cto.domain.today", return_value="2026-12-08"):
            portfolio = self.store.view()["portfolio"]
            self.assertEqual({name: portfolio["people"][key]["score"] for name, key in people.items()},
                             {"Tester": 3, "Dev": 1, "Hai vai trò": 4})
            self.assertEqual(portfolio["branch_workloads"], {
                root["id"]: {"score": 3, "level": 3},
                branch["id"]: {"score": 2, "level": 2},
            })
            workbook = report(self.store.view(), "projects", [root["id"]], include_children=True)
            with ZipFile(io.BytesIO(workbook)) as book:
                sheet = book.read("xl/worksheets/sheet1.xml").decode()
                self.assertIn("Tester · Cao", sheet)
                self.assertIn("Dev Backend · Thấp", sheet)
                self.assertIn('<c r="Q2"><v>3</v></c>', sheet)

            current = saved["record"]["data"]
            for invalid in ({"unrecognized": 4}, {"tester": 0}, {"tester": None}):
                with self.assertRaises(d.DomainError):
                    self.save("project", app["id"], **(current | {"role_loads": invalid}))
            self.save("workload_settings", **(d.DEFAULT_WORKLOAD_SETTINGS | {
                "low_points": 2, "medium_points": 5, "high_points": 8, "very_high_points": 13,
            }))
            total = self.store.view()["portfolio"]["branch_workloads"]
            self.assertEqual(total[root["id"]], {"score": 7, "level": 2})
            self.store.undo(saved["event"]["id"], self.revision)
            self.assertEqual(self.store.view()["portfolio"]["people"][people["Tester"]]["score"], 2)
            self.save("project", app["id"], **(app["data"] | {"status": "stopped"}))
            self.assertEqual(self.store.view()["portfolio"]["branch_workloads"][branch["id"]],
                             {"score": 0, "level": None})
        validate_snapshot(self.store.export())

    def test_v9_projects_get_empty_role_loads_without_losing_history(self):
        project = self.project("Ứng dụng cũ")
        self.save("project", project["id"], **(project["data"] | {"load": 3}))
        current = self.store.export()
        previous = copy.deepcopy(current)
        previous["schema_version"] = 9
        historical = [row for event in previous["events"] for change in event["changes"]
                      for row in (change["before"], change["after"]) if row is not None]
        for row in previous["records"] + historical:
            del row["data"]["role_loads"]
        records, events = validate_snapshot(previous)
        self.assertEqual(list(records.values()), current["records"])
        self.assertEqual(events, current["events"])
        with self.store.connection(write=True) as conn:
            for row in previous["records"]:
                self.store._write_record(conn, row)
            for event in previous["events"]:
                conn.execute("UPDATE events SET payload=? WHERE id=?", (json.dumps(event), event["id"]))
            conn.execute("PRAGMA user_version=9")
        upgraded = Store(self.store.filename)
        self.assertEqual(upgraded.export()["records"], current["records"])
        self.assertEqual(upgraded.export()["events"], current["events"])

    def test_deadline_and_progress_survive_project_status_changes(self):
        draft = self.project("Dự án chuẩn bị")
        data = {key: value for key, value in draft["data"].items() if key not in {"deadline", "deadline_note"}}
        data |= {"status": "unofficial_operation", "progress": 68}
        note = "Kiểm tra staging\n  - Đối chiếu checklist"
        deadline = "2026-12-20"
        self.save("project", draft["id"], **data, deadline=deadline, deadline_note=note)
        for overrides in [{"deadline": "2026-12-32"}, {"load": 0}]:
            with self.assertRaises(d.DomainError):
                self.save("project", draft["id"], **(data | overrides))

        restored = self.save("project", draft["id"], **(data | {"status": "operating"}))["record"]
        self.assertEqual(restored["data"]["deadline"], deadline)
        self.assertEqual(restored["data"]["deadline_note"], note)
        for status in ["operating", *d.SCHEDULED_PROJECT_STATES]:
            with self.subTest(status=status):
                self.save("project", draft["id"], **(data | {"status": status}))
                workbook = report(self.store.view(), "projects", [draft["id"]], include_children=False)
                with ZipFile(io.BytesIO(workbook)) as book:
                    sheet = book.read("xl/worksheets/sheet1.xml").decode()
                    self.assertIn("Nội dung Deadline", sheet)
                    scheduled = status != "operating"
                    self.assertEqual(deadline in sheet, scheduled)
                    self.assertEqual(note in sheet, scheduled)
                    self.assertEqual("<v>0.68</v>" in sheet, scheduled)
        self.assertEqual(validate_snapshot(self.store.export())[0][draft["id"]]["data"]["deadline_note"], note)

    def test_migrates_v7_workload_rank_in_sqlite_and_history(self):
        project = self.project("Dự án cũ")
        for load in range(1, 5):
            self.save("project", project["id"], **(project["data"] | {"load": load}))
        current = self.store.export()
        previous = copy.deepcopy(current)
        previous["schema_version"] = 7
        historical = [row for event in previous["events"] for change in event["changes"]
                      for row in (change["before"], change["after"]) if row is not None]
        for row in previous["records"] + historical:
            row["data"].pop("deadline")
            row["data"].pop("deadline_note")
            if row["data"]["load"] is not None:
                row["data"]["load"] -= 1

        records, events = validate_snapshot(previous)
        self.assertEqual(list(records.values()), current["records"])
        self.assertEqual(events, current["events"])
        with self.store.connection(write=True) as conn:
            for row in previous["records"]:
                self.store._write_record(conn, row)
            for event in previous["events"]:
                conn.execute("UPDATE events SET payload=? WHERE id=?", (json.dumps(event), event["id"]))
            conn.execute("PRAGMA user_version=7")
        upgraded = Store(self.store.filename)
        self.assertEqual(upgraded.export()["records"], current["records"])
        self.assertEqual(upgraded.export()["events"], current["events"])
        upgraded.undo(events[-1]["id"], upgraded.view()["revision"])
        self.assertEqual(upgraded.view()["records"][0]["data"]["load"], 3)

    def test_v6_records_receive_contact_and_load_defaults(self):
        self.project("Dịch vụ cũ")
        self.save("person", name="Linh", email="linh@example.com", note="")["record"]
        snapshot = self.store.export()
        snapshot["schema_version"] = 6
        records = snapshot["records"] + [change["after"] for event in snapshot["events"] for change in event["changes"]]
        for row in records:
            for key in ("load", "phone", "address"):
                row["data"].pop(key, None)
        restored, _ = validate_snapshot(snapshot)
        self.assertEqual(list(restored.values()), self.store.view()["records"])

    def test_saving_multiple_roles_is_atomic_and_can_be_undone_together(self):
        project, _, person, _ = self.transfer_setup()
        shared = {"project_id": project["id"], "person_id": person["id"],
                  "start": "2026-02-01", "end": None, "note": "Cùng một đợt phân công"}
        original = self.store.view()
        with self.assertRaisesRegex(d.DomainError, "Dev Backend"):
            self.save("assignment", **shared, roles=["tester", "backend"])
        self.assertEqual(self.store.view(), original)
        with self.assertRaisesRegex(d.DomainError, "ít nhất một vai trò"):
            self.save("assignment", **shared, roles=[])

        event = self.save("assignment", **shared, roles=["tester", "frontend"])["event"]
        self.assertEqual([c["after"]["data"] for c in event["changes"]],
                         [{**shared, "role": role} for role in ["tester", "frontend"]])
        self.store.undo(event["id"], self.revision)
        rows = [row for row in self.store.view()["records"] if row["kind"] == "assignment" and not row["deleted"]]
        self.assertEqual([row["data"]["role"] for row in rows], ["backend"])
        validate_snapshot(self.store.export())

    def test_editing_roles_changes_only_assignments_with_the_same_period(self):
        _, _, _, backend = self.transfer_setup()
        shared = {key: backend["data"][key] for key in ("project_id", "person_id", "start", "end")}
        manager = self.save("assignment", **shared, role="manager", note="Ghi chú riêng")["record"]
        self.save("assignment", **{**shared, "start": "2027-02-01"}, role="si", note="")
        original = self.store.view()
        with self.assertRaisesRegex(d.DomainError, "trùng thời gian"):
            self.save("assignment", backend["id"], **shared, roles=["manager", "si"], note="Duy trì")
        self.assertEqual(self.store.view(), original)

        updated = self.save("assignment", backend["id"], **shared, roles=["manager", "tester"], note="Duy trì")
        records = {row["id"]: row for row in self.store.view()["records"]}
        self.assertTrue(records[backend["id"]]["deleted"])
        self.assertEqual(records[manager["id"]], manager)
        self.assertEqual({row["data"]["role"] for row in records.values()
                          if row["kind"] == "assignment" and not row["deleted"]}, {"manager", "si", "tester"})
        deleted = self.save("assignment", manager["id"], **shared, roles=[], note="Ghi chú riêng")
        self.assertEqual(deleted["event"]["action"], "delete")
        self.assertEqual(sum(not row["deleted"] for row in self.store.view()["records"] if row["kind"] == "assignment"), 1)
        self.store.undo(deleted["event"]["id"], self.revision)
        self.store.undo(updated["event"]["id"], self.revision)
        self.assertEqual(sum(not row["deleted"] for row in self.store.view()["records"] if row["kind"] == "assignment"), 3)
        validate_snapshot(self.store.export())

    def test_goals_and_risks_sync_across_levels_with_separate_progress(self):
        parent = self.project("Gốc")
        child = self.project("Con", parent["id"])
        grandchild = self.project("Cháu", child["id"])
        goal = self.save("goal", project_id=parent["id"], name="Mục tiêu mới", type="technical",
                         progress=100, due=None, note="")["record"]
        risk = self.save("risk", project_id=parent["id"], name="Rủi ro mới", likelihood=3, impact=5,
                         status="resolved", owner_id=None, mitigation="", note="", progress=100)["record"]
        initial = self.store.view()["inherited"]
        self.assertEqual(len(initial), 4)
        self.assertTrue(all(row["data"]["progress"] == 0 for row in initial))
        for source in (goal, risk):
            self.save("inherited_progress", project_id=child["id"], source_id=source["id"], progress=100)
        self.assertEqual([row["data"]["status"] for row in self.store.view()["inherited"] if row["kind"] == "risk"],
                         ["resolved", "open"])
        self.save("goal", goal["id"], **{**goal["data"], "name": "Mục tiêu đã đổi tên", "progress": 40})
        self.assertEqual({row["data"]["name"] for row in self.store.view()["inherited"] if row["kind"] == "goal"},
                         {"Mục tiêu đã đổi tên"})
        self.assertEqual({row["data"]["progress"] for row in self.store.view()["inherited"]
                          if row["data"]["project_id"] == grandchild["id"]}, {0})
        removed = self.store.record_action(goal["id"], "delete", self.revision)["event"]
        self.assertTrue(all(row["kind"] == "risk" for row in self.store.view()["inherited"]))
        self.store.undo(removed["id"], self.revision)
        self.assertIn(100, [row["data"]["progress"] for row in self.store.view()["inherited"] if row["kind"] == "goal"])
        validate_snapshot(self.store.export())

    def test_purge_project_keeps_other_side_of_transfer_and_rejects_a_parent(self):
        source, target, person, assigned = self.transfer_setup()
        child = self.project("Con", source["id"])
        with self.assertRaisesRegex(d.DomainError, "dự án con"):
            self.store.purge_project(source["id"], self.revision, confirmed=True)
        self.store.purge_project(child["id"], self.revision, confirmed=True)
        transfer = self.store.transfer({"revision": self.revision, "id": assigned["id"], "mode": "permanent",
                                        "project_id": target["id"], "role": "si", "start": "2026-03-01",
                                        "end": None, "note": ""})["event"]
        self.store.purge_project(source["id"], self.revision, confirmed=True)
        records, events = validate_snapshot(self.store.export())
        self.assertEqual({row["kind"] for row in records.values()}, {"project", "person", "assignment"})
        self.assertIn(person["id"], records)
        self.assertIn(target["id"], records)
        self.assertNotIn(source["id"], records)
        surviving = next(event for event in events if event["id"] == transfer["id"])
        self.assertEqual(len(surviving["changes"]), 1)
        self.store.undo(surviving["id"], self.revision)
        validate_snapshot(self.store.export())

    def test_migrates_v1_sqlite_and_snapshot_without_losing_history(self):
        project = self.project("Cũ")
        risk = self.save("risk", project_id=project["id"], name="Đã xử lý", likelihood=1, impact=1, status="resolved",
                         owner_id=None, mitigation="", note="", progress=100)["record"]
        snapshot = self.store.export()
        snapshot["schema_version"] = 1
        for row in snapshot["records"]:
            row["data"].pop("progress")
            row["data"].pop("gitlab_url", None)
            row["data"].pop("pinned", None)
        for event in snapshot["events"]:
            for change in event["changes"]:
                change["after"]["data"].pop("progress")
                change["after"]["data"].pop("gitlab_url", None)
                change["after"]["data"].pop("pinned", None)
        records, events = validate_snapshot(snapshot)
        self.assertEqual(records[project["id"]]["data"]["progress"], 0)
        self.assertEqual(records[project["id"]]["data"]["gitlab_url"], "")
        self.assertEqual(records[risk["id"]]["data"]["progress"], 100)
        with self.store.connection(write=True) as conn:
            for row in snapshot["records"]:
                self.store._write_record(conn, row)
            for event in snapshot["events"]:
                conn.execute("UPDATE events SET payload=? WHERE id=?", (json.dumps(event), event["id"]))
            conn.execute("PRAGMA user_version=1")
        updated = Store(self.store.filename)
        self.assertEqual(updated.view()["events"], events)
        with sqlite3.connect(updated.filename) as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], d.VERSION)

    def test_migrates_v2_project_history_for_import_and_undo(self):
        project = self.project("Tên cũ")
        renamed = self.save("project", project["id"], **{**project["data"], "name": "Tên mới", "progress": 37})
        snapshot = self.store.export()
        snapshot["schema_version"] = 2
        snapshot["records"][0]["data"].pop("gitlab_url")
        snapshot["records"][0]["data"].pop("pinned")
        for event in snapshot["events"]:
            for change in event["changes"]:
                for row in (change["before"], change["after"]):
                    if row:
                        row["data"].pop("gitlab_url")
                        row["data"].pop("pinned")

        self.store.replace(snapshot, self.revision, lambda before: "backup.json")
        imported = self.store.view()["records"][0]
        self.assertEqual(imported, renamed["record"])

        with self.store.connection(write=True) as conn:
            self.store._write_record(conn, snapshot["records"][0])
            for event in snapshot["events"]:
                conn.execute("UPDATE events SET payload=? WHERE id=?", (json.dumps(event), event["id"]))
            conn.execute("PRAGMA user_version=2")
        self.store = Store(self.store.filename)
        self.assertEqual(self.store.view()["records"][0], imported)
        self.store.undo(renamed["event"]["id"], self.revision)
        self.assertEqual(self.store.view()["records"][0], project)

    def test_pin_migrates_from_v3_and_survives_save_and_undo(self):
        project = self.project("Ghim ở cấp cha")
        snapshot = self.store.export()
        snapshot["schema_version"] = 3
        snapshot["records"][0]["data"].pop("pinned")
        snapshot["events"][0]["changes"][0]["after"]["data"].pop("pinned")
        with self.store.connection(write=True) as conn:
            self.store._write_record(conn, snapshot["records"][0])
            event = snapshot["events"][0]
            conn.execute("UPDATE events SET payload=? WHERE id=?", (json.dumps(event), event["id"]))
            conn.execute("PRAGMA user_version=3")
        self.store = Store(self.store.filename)
        self.assertEqual(self.store.view()["records"], [project])
        self.assertFalse(validate_snapshot(snapshot)[0][project["id"]]["data"]["pinned"])

        data = {**project["data"], "pinned": True}
        pin = self.save("project", project["id"], **data)
        self.assertTrue(validate_snapshot(self.store.export())[0][project["id"]]["data"]["pinned"])
        self.store.undo(pin["event"]["id"], self.revision)
        self.assertEqual(self.store.view()["records"], [project])
        with self.assertRaisesRegex(d.DomainError, "ghim dự án"):
            self.save("project", project["id"], **{**data, "pinned": "true"})

    def test_v5_project_statuses_migrate_in_records_and_history(self):
        project = self.project("Hệ thống cũ")
        for status in ("awaiting_operation", "operating", "stopped", "server_removed"):
            saved = self.save("project", project["id"], **{**project["data"], "status": status})
        snapshot = self.store.export()
        snapshot["schema_version"] = 5
        legacy = {current: old for old, current in d.LEGACY_PROJECT_STATES.items()}
        versions = snapshot["records"] + [
            row for event in snapshot["events"] for change in event["changes"]
            for row in (change["before"], change["after"]) if row
        ]
        for row in versions:
            data = row["data"]
            data["status"] = legacy.get(data["status"], data["status"])
        records, events = validate_snapshot(snapshot)
        self.assertEqual(records[project["id"]]["data"]["status"], "server_removed")
        self.assertEqual([event["changes"][0]["after"]["data"]["status"] for event in events],
                         ["active", "awaiting_operation", "operating", "stopped", "server_removed"])
        with self.store.connection(write=True) as conn:
            self.store._write_record(conn, snapshot["records"][0])
            for event in snapshot["events"]:
                conn.execute("UPDATE events SET payload=? WHERE id=?", (json.dumps(event), event["id"]))
            conn.execute("PRAGMA user_version=5")
        self.store = Store(self.store.filename)
        self.assertEqual(self.store.view()["events"], events)
        self.store.undo(saved["event"]["id"], self.revision)
        self.assertEqual(self.store.view()["records"][0]["data"]["status"], "stopped")
        reopened = self.store.record_action(project["id"], "reopen", self.revision)
        self.assertEqual(reopened["event"]["changes"][0]["after"]["data"]["status"], "active")

    def test_project_gitlab_url_is_optional_and_validated(self):
        project = self.project("Nền tảng")
        project_data = project["data"]
        self.assertEqual(project_data["gitlab_url"], "")
        url = "https://gitlab.intranet.example:8443/team/platform?ref=main&tab=files"
        for invalid in ("javascript:alert(1)", "//gitlab.example/team", "https://", "https://gitlab.example:abc",
                        "https://user:secret@gitlab.example/team", "https://gitlab.example/team project"):
            with self.subTest(url=invalid), self.assertRaisesRegex(d.DomainError, "Link GitLab"):
                self.save("project", project["id"], **{**project_data, "gitlab_url": invalid})

        saved = self.save("project", project["id"], **{**project_data, "gitlab_url": url})["record"]
        self.assertEqual(saved["data"]["gitlab_url"], url)
        old_client_data = {key: value for key, value in project_data.items() if key != "gitlab_url"}
        updated = self.save("project", project["id"], **{**old_client_data, "name": "Đổi tên"})["record"]
        self.assertEqual(updated["data"]["gitlab_url"], url)
        cleared = self.save("project", project["id"], **{**updated["data"], "gitlab_url": ""})
        self.store.undo(cleared["event"]["id"], self.revision)
        records, _ = validate_snapshot(self.store.export())
        self.assertEqual(records[project["id"]]["data"]["gitlab_url"], url)

    def test_project_notes_preserve_line_breaks_and_indentation(self):
        project = self.project("Ghi chú có định dạng")
        note = "\n  Việc cần làm\n\n    - Mục con\n"
        purpose = "\n  Cổng đối tác\n\n    - Vận hành\n"
        saved = self.save("project", project["id"], **{**project["data"], "note": note, "purpose": purpose,
                                                       "status": "awaiting_operation"})["record"]
        self.assertEqual(saved["data"]["note"], note)
        records, _ = validate_snapshot(self.store.export())
        self.assertEqual(records[project["id"]]["data"]["note"], note)
        self.assertEqual(records[project["id"]]["data"]["purpose"], purpose)
        self.assertEqual(records[project["id"]]["data"]["status"], "awaiting_operation")
        cleared = self.save("project", project["id"], **{**saved["data"], "note": " \n "})
        self.assertEqual(cleared["record"]["data"]["note"], "")

    def test_temporary_transfer_and_restore_as_group(self):
        source, target, person, assigned = self.transfer_setup("2026-05-01")
        event = self.store.transfer({"revision": self.revision, "id": assigned["id"], "mode": "temporary",
                                     "project_id": target["id"], "role": "si", "start": "2026-03-01",
                                     "end": "2026-04-01", "note": "Hỗ trợ"})["event"]
        periods = [change["after"]["data"] for change in event["changes"]]
        self.assertEqual([a["project_id"] for a in periods], [source["id"], target["id"], source["id"]])
        self.assertEqual([a["end"] for a in periods], ["2026-03-01", "2026-04-01", "2026-05-01"])
        self.assertEqual(sum(d.active_on(a, "2026-04-01") for a in periods), 1)
        self.assertTrue(all(a["person_id"] == person["id"] for a in periods))
        undo = self.store.undo(event["id"], self.revision)["event"]
        self.assertEqual(sum(not r["deleted"] for r in self.store.view()["records"] if r["kind"] == "assignment"), 1)
        self.store.undo(undo["id"], self.revision)
        self.assertEqual(sum(not r["deleted"] for r in self.store.view()["records"] if r["kind"] == "assignment"), 3)

    def test_transfer_conflict_does_not_split_source(self):
        _, target, person, assigned = self.transfer_setup()
        self.save("assignment", project_id=target["id"], person_id=person["id"], role="si",
                  start="2026-03-15", end=None, note="")
        before = self.store.view()
        with self.assertRaisesRegex(d.DomainError, "trùng thời gian"):
            self.store.transfer({"revision": self.revision, "id": assigned["id"], "mode": "permanent",
                                 "project_id": target["id"], "role": "si", "start": "2026-03-01", "end": None, "note": ""})
        self.assertEqual(before, self.store.view())
        self.store.transfer({"revision": self.revision, "id": assigned["id"], "mode": "permanent",
                             "project_id": target["id"], "role": "tester", "start": "2026-01-01", "end": None, "note": ""})
        self.assertTrue(next(row for row in self.store.view()["records"] if row["id"] == assigned["id"])["deleted"])

    def test_history_rejects_stale_and_restores_soft_deleted_item(self):
        project = self.project("Một")
        goal = self.save("goal", project_id=project["id"], name="A", type="technical",
                         progress=0, due=None, note="")
        changed = self.save("goal", goal["record"]["id"], **{**goal["record"]["data"], "progress": 100})
        with self.assertRaises(d.DomainError) as stale:
            self.store.undo(changed["event"]["id"], goal["revision"])
        self.assertEqual(stale.exception.status, 409)
        removed = self.store.record_action(goal["record"]["id"], "delete", self.revision)["event"]
        with self.assertRaises(d.DomainError):
            self.store.undo(changed["event"]["id"], self.revision)
        self.store.undo(removed["id"], self.revision)
        self.store.undo(changed["event"]["id"], self.revision)
        self.assertEqual(self.store.view()["records"][-1]["data"]["progress"], 0)

    def test_purge_person_removes_profile_and_history_from_portable_snapshot(self):
        keep = self.project("Dự án cần giữ")
        created = self.save("person", name="Hồ sơ nhập nhầm", email="", note="")
        person_id = created["record"]["id"]
        self.save("person", person_id, name="Hồ sơ đã sửa", email="", note="")
        deleted = self.store.record_action(person_id, "delete", self.revision)
        self.store.undo(deleted["event"]["id"], self.revision)
        self.store.record_action(person_id, "delete", self.revision)
        previous = self.revision
        result = self.store.purge_person(person_id, previous, confirmed=True)
        self.assertNotEqual(result["revision"], previous)
        with self.assertRaisesRegex(d.DomainError, "Không tìm thấy thay đổi"):
            self.store.undo(deleted["event"]["id"], self.revision)
        records, events = validate_snapshot(self.store.export())
        self.assertEqual(records, {keep["id"]: keep})
        self.assertEqual(len(events), 1)

    def test_purge_person_checks_confirmation_revision_and_kind(self):
        project = self.project("Dự án")
        old_revision = self.revision
        person = self.save("person", name="Minh", email="", note="")["record"]
        snapshot = self.store.view()
        for identifier, revision, confirmed, status in [
            (person["id"], self.revision, False, 400),
            (person["id"], old_revision, True, 409),
            (project["id"], self.revision, True, 404),
        ]:
            with self.assertRaises(d.DomainError) as problem:
                self.store.purge_person(identifier, revision, confirmed)
            self.assertEqual(problem.exception.status, status)
            self.assertEqual(self.store.view(), snapshot)
        self.store.purge_person(person["id"], self.revision, confirmed=True)
        self.assertEqual(self.store.view()["records"], [project])

    def test_purge_person_preserves_current_and_historical_references(self):
        source, _, person, assignment = self.transfer_setup()
        risk = self.save("risk", project_id=source["id"], name="Rủi ro", likelihood=3, impact=4, status="open",
                         owner_id=person["id"], mitigation="", note="", progress=0)["record"]
        with self.assertRaisesRegex(d.DomainError, "phân công"):
            self.store.purge_person(person["id"], self.revision, confirmed=True)
        self.store.record_action(assignment["id"], "delete", self.revision)
        self.save("risk", risk["id"], **{**risk["data"], "owner_id": None})
        self.store.record_action(person["id"], "delete", self.revision)
        snapshot = self.store.view()
        with self.assertRaisesRegex(d.DomainError, "rủi ro"):
            self.store.purge_person(person["id"], self.revision, confirmed=True)
        self.assertEqual(self.store.view(), snapshot)

    def test_import_validates_replay_and_preserves_before_overwrite(self):
        self.project("Bản đầu")
        snapshot = self.store.export()
        self.project("Bản thêm sau")
        backups = Backups(self.store, self.path / "settings.json", self.path / "backups")
        invalid = copy.deepcopy(snapshot)
        invalid["records"][0]["data"]["name"] = "Dữ liệu đã sửa ngoài quy trình"
        with self.assertRaisesRegex(d.DomainError, "không khớp"):
            self.store.replace(invalid, self.revision, backups.preserve)
        self.assertFalse((self.path / "backups").exists())
        old = self.revision
        replaced = self.store.replace(snapshot, old, backups.preserve)
        self.assertNotEqual(old, replaced["revision"])
        self.assertIn("Bản thêm sau", Path(replaced["preserved"]).read_text())
        self.assertEqual(self.store.view()["events"], snapshot["events"])

    def test_daily_backup_destination_and_oauth_without_real_account(self):
        self.project("Bản sao")
        target = self.path / "other"
        backups = Backups(self.store, self.path / "settings.json", self.path / "backups")
        self.assertTrue(Path(backups.run(automatic=True)["location"]).is_file())
        self.assertIsNone(backups.run(automatic=True))
        backups.configure({"revision": backups.view()["revision"], "enabled": True, "destination": "folder", "folder": str(target)})
        self.assertTrue(Path(backups.run(automatic=True)["location"]).is_relative_to(target))
        backups.configure({"revision": backups.view()["revision"], "enabled": True, "destination": "drive",
                           "client": {"installed": {"client_id": "test.apps.googleusercontent.com", "client_secret": "mock"}}})
        url = backups.start_oauth("http://127.0.0.1:8765")
        query = parse_qs(urlsplit(url).query)
        self.assertEqual(query["code_challenge_method"], ["S256"])
        with patch("cto.backups.request_json", side_effect=[
            {"refresh_token": "test-refresh"}, {"access_token": "test-access"}, {"files": []}, {"id": "file"},
        ]) as remote:
            backups.finish_oauth(query["state"][0], "test-code")
            self.assertTrue(backups.view()["drive_connected"])
            self.assertNotIn("test-refresh", str(backups.view()))
            self.assertIn("Google Drive", backups.run(automatic=True)["location"])
            self.assertIn(b"ctoWorkspaceBackup", remote.call_args.kwargs["content"])

    def test_report_includes_descendants_and_keeps_user_strings_as_text(self):
        root = self.project("=1+1")
        self.project("Dự án con", root["id"])
        data = report(self.store.view(), "projects", [root["id"]], include_children=True)
        with ZipFile(io.BytesIO(data)) as book:
            self.assertIsNone(book.testzip())
            sheet = book.read("xl/worksheets/sheet1.xml").decode()
            self.assertIn("=1+1 / Dự án con", sheet)
            self.assertNotIn("<f>", sheet)
            self.assertIn('state="frozen"', sheet)


if __name__ == "__main__":
    unittest.main()
