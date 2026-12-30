"""Workspace transactions, audit history and local SQLite persistence."""
import json
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from . import domain as d

SCHEMA = """
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE records (
    id TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE events (
    seq INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    payload TEXT NOT NULL
);
"""
ACTIONS = {"create", "update", "delete", "close", "reopen", "transfer", "undo"}
OPTIONAL_FIELDS = {"project": {"gitlab_url": "", "pinned": False, "load": None, "deadline": None, "deadline_note": "",
                               "role_loads": {}},
                   "person": {"phone": "", "address": ""}}


class Workspace:
    @staticmethod
    def today():
        return d.today()

    def _guard(self, conn, revision):
        if revision != self._revision(conn):
            raise d.DomainError(d.REVISION_CONFLICT, 409)

    def view(self):
        with self.connection() as conn:
            records = list(self._records(conn).values())
            when = self.today()
            return {"revision": self._revision(conn), "today": when, "schema_version": d.VERSION,
                    "multi_role_assignments": True,
                    "records": records, "inherited": list(d.inherited_items(records)), "events": self._events(conn),
                    "portfolio": d.portfolio_stats(records, when)}

    @staticmethod
    def _find(records, identifier, kind=None):
        if not isinstance(identifier, str) or identifier not in records:
            raise d.DomainError("Không tìm thấy bản ghi.", 404)
        row = records[identifier]
        if row["deleted"] or (kind and row["kind"] != kind):
            raise d.DomainError("Bản ghi không còn khả dụng.", 404)
        return row

    @staticmethod
    def _row(kind, data):
        return {"id": d.new_id(), "kind": kind, "data": d.normalize(kind, data), "deleted": False}

    def _apply(self, conn, records, after, action, undo_of=None):
        changes = []
        for row in after:
            before = records.get(row["id"])
            if before != row:
                changes.append({"before": before, "after": row})
                records[row["id"]] = row
        if not changes:
            return {"revision": self._revision(conn), "event": None}
        d.check_records(records)
        event = {"id": d.new_id(), "at": d.now(), "action": action, "undo_of": undo_of, "changes": changes}
        for change in changes:
            self._write_record(conn, change["after"])
        self._write_event(conn, event)
        return {"revision": self._bump_revision(conn), "event": event}

    def _save_assignment_roles(self, conn, records, data, identifier):
        current = self._find(records, identifier, "assignment") if identifier is not None else None
        roles = data["roles"]
        if not isinstance(roles, list) or len(roles) > len(d.ROLES) or "role" in data:
            raise d.DomainError("Danh sách vai trò không hợp lệ.")
        if not roles and not current:
            raise d.DomainError("Hãy chọn ít nhất một vai trò khi tạo phân công.")
        roles = [d.choice("Vai trò", d.ROLES)(role) for role in roles]
        if len(set(roles)) != len(roles):
            raise d.DomainError("Mỗi vai trò chỉ được chọn một lần.")

        previous = current["data"] if current else None
        group = {}
        if previous:
            keys = ("project_id", "person_id", "start", "end")
            group = {row["data"]["role"]: row for row in records.values()
                     if row["kind"] == "assignment" and not row["deleted"]
                     and all(row["data"][key] == previous[key] for key in keys)}
        shared = {key: value for key, value in data.items() if key != "roles"}
        keep_notes = previous is not None and shared.get("note") == previous["note"]
        assigned = []
        for role in roles:
            existing = group.pop(role, None)
            fields = {**shared, "role": role}
            if existing:
                if keep_notes:
                    fields["note"] = existing["data"]["note"]
                assigned.append({**existing, "data": d.normalize("assignment", fields)})
            else:
                assigned.append(self._row("assignment", fields))

        changes = assigned + [{**row, "deleted": True} for row in group.values()]
        action = "create" if not current else "update" if assigned else "delete"
        result = self._apply(conn, records, changes, action)
        return {**result, "record": assigned[0] if assigned else None}

    def save(self, payload):
        with self.connection(write=True) as conn:
            self._guard(conn, payload.get("revision"))
            records = self._records(conn)
            kind, data = payload.get("kind"), payload.get("data")
            identifier = payload.get("id")
            if kind == "assignment" and isinstance(data, dict) and "roles" in data:
                return self._save_assignment_roles(conn, records, data, identifier)
            if identifier is None:
                if isinstance(kind, str) and kind in OPTIONAL_FIELDS and isinstance(data, dict):
                    data = OPTIONAL_FIELDS[kind] | data
                row = self._row(kind, data)
                action = "create"
            else:
                current = self._find(records, identifier)
                if current["kind"] != kind:
                    raise d.DomainError("Loại bản ghi không hợp lệ.")
                if kind in OPTIONAL_FIELDS and isinstance(data, dict):
                    data = {key: current["data"][key] for key in OPTIONAL_FIELDS[kind]} | data
                row = {**current, "data": d.normalize(kind, data)}
                action = "update"
                if kind == "project":
                    was_inactive = current["data"]["status"] in d.INACTIVE_PROJECT_STATES
                    is_inactive = row["data"]["status"] in d.INACTIVE_PROJECT_STATES
                    if was_inactive != is_inactive:
                        action = "close" if is_inactive else "reopen"
            changes = [row]
            if kind == "project" and identifier is None and row["data"]["parent_id"]:
                when = self.today()
                for assigned in records.values():
                    if assigned["kind"] != "assignment" or assigned["deleted"]:
                        continue
                    assignment = assigned["data"]
                    if assignment["project_id"] == row["data"]["parent_id"] and d.active_on(assignment, when):
                        changes.append(self._row("assignment", {**assignment, "project_id": row["id"], "start": when}))
            elif kind == "inherited_progress":
                data = row["data"]
                project = self._find(records, data["project_id"], "project")
                source = self._find(records, data["source_id"])
                projects = {key: item for key, item in records.items()
                            if item["kind"] == "project" and not item["deleted"]}
                if source["kind"] not in {"goal", "risk"} or source["data"]["project_id"] not in d.ancestors(project["id"], projects):
                    raise d.DomainError("Dự án không còn kế thừa mục tiêu hoặc rủi ro này.", 409)
                if identifier is not None and any(current["data"][key] != data[key] for key in ("project_id", "source_id")):
                    raise d.DomainError("Tiến độ kế thừa phải gắn với dự án và bản ghi gốc ban đầu.")
            result = self._apply(conn, records, changes, action)
            return {**result, "record": row}

    def record_action(self, identifier, action, revision):
        with self.connection(write=True) as conn:
            self._guard(conn, revision)
            records = self._records(conn)
            row = self._find(records, identifier)
            if action == "delete":
                if row["kind"] == "project":
                    raise d.DomainError("Hãy đánh dấu ngưng vận hành để lưu lại dữ liệu dự án.")
                changed = {**row, "deleted": True}
            elif row["kind"] == "project" and action in {"close", "reopen"}:
                inactive = row["data"]["status"] in d.INACTIVE_PROJECT_STATES
                if inactive == (action == "close"):
                    return {"revision": self._revision(conn), "event": None}
                next_status = "stopped" if action == "close" else "active"
                changed = {**row, "data": {**row["data"], "status": next_status}}
            else:
                raise d.DomainError("Thao tác không hợp lệ.")
            return self._apply(conn, records, [changed], action)

    def purge_person(self, identifier, revision, confirmed):
        if confirmed is not True:
            raise d.DomainError("Hãy xác nhận xóa hẳn hồ sơ nhân sự.")
        with self.connection(write=True) as conn:
            self._guard(conn, revision)
            records = self._records(conn)
            row = records.get(identifier) if d.is_id(identifier) else None
            if not row or row["kind"] != "person":
                raise d.DomainError("Không tìm thấy hồ sơ nhân sự.", 404)

            events = self._events(conn)
            person_events = set()
            linked_kinds = set()
            for event in events:
                changes = event["changes"]
                if any(change["after"]["id"] == identifier for change in changes):
                    if len(changes) != 1:
                        raise d.DomainError("Hồ sơ này có mốc lịch sử chung với bản ghi khác.", 409)
                    person_events.add(event["id"])
                for change in changes:
                    for version in (change["before"], change["after"]):
                        if version and identifier in (version["data"].get("person_id"), version["data"].get("owner_id")):
                            linked_kinds.add(d.KINDS[version["kind"]].lower())
            if linked_kinds:
                details = ", ".join(sorted(linked_kinds))
                raise d.DomainError(f"Hồ sơ này có liên kết trong dữ liệu hoặc lịch sử ({details}). "
                                    "Hãy dùng xóa mềm khi hồ sơ đủ điều kiện.", 409)
            if any(event["id"] not in person_events and event["undo_of"] in person_events for event in events):
                raise d.DomainError("Mốc lịch sử của hồ sơ được bản ghi khác tham chiếu.", 409)

            self._purge(conn, {identifier}, person_events, [])
            return {"revision": self._bump_revision(conn)}

    def purge_project(self, identifier, revision, confirmed):
        if confirmed is not True:
            raise d.DomainError("Hãy xác nhận xóa hẳn dự án.")
        with self.connection(write=True) as conn:
            self._guard(conn, revision)
            records = self._records(conn)
            self._find(records, identifier, "project")
            if any(row["kind"] == "project" and not row["deleted"] and row["data"]["parent_id"] == identifier
                   for row in records.values()):
                raise d.DomainError("Hãy chuyển hoặc xóa các dự án con trước khi xóa hẳn dự án này.", 409)

            removed = {row["id"] for row in records.values() if row["data"].get("project_id") == identifier}
            removed.add(identifier)
            removed.update(row["id"] for row in records.values()
                           if row["kind"] == "inherited_progress" and row["data"]["source_id"] in removed)
            d.check_records({key: row for key, row in records.items() if key not in removed})

            events = self._events(conn)
            changed, erased = [], set()
            for event in events:
                changes = [change for change in event["changes"] if change["after"]["id"] not in removed]
                if not changes:
                    erased.add(event["id"])
                elif changes != event["changes"]:
                    changed.append({**event, "changes": changes})
            if any(event["id"] not in erased and event["undo_of"] in erased for event in events):
                raise d.DomainError("Lịch sử của dự án có mốc dùng chung với dữ liệu khác.", 409)

            self._purge(conn, removed, erased, changed)
            return {"revision": self._bump_revision(conn)}

    def transfer(self, payload):
        start = d.day("Ngày chuyển", True)(payload.get("start"))
        end = d.day("Ngày quay lại")(payload.get("end"))
        mode = d.choice("Hình thức điều chuyển", {"temporary", "permanent"})(payload.get("mode"))
        target = d.reference("Dự án đích", True)(payload.get("project_id"))
        role = d.choice("Vai trò", d.ROLES)(payload.get("role"))
        note = d.NOTE(payload.get("note", ""))
        if mode == "temporary" and (end is None or end <= start):
            raise d.DomainError("Ngày quay lại phải sau ngày chuyển.")
        if mode == "permanent" and end is not None:
            raise d.DomainError("Điều chuyển lâu dài không có ngày quay lại.")
        with self.connection(write=True) as conn:
            self._guard(conn, payload.get("revision"))
            records = self._records(conn)
            source = self._find(records, payload.get("id"), "assignment")
            destination = self._find(records, target, "project")
            source_data = source["data"]
            if target == source_data["project_id"] or destination["data"]["status"] in d.INACTIVE_PROJECT_STATES:
                raise d.DomainError("Hãy chọn một dự án khác đang mở.")
            if not d.active_on(source_data, start):
                raise d.DomainError("Ngày chuyển phải nằm trong thời gian phân công hiện tại.")
            original_end = source_data["end"]
            if end and original_end and end >= original_end:
                raise d.DomainError("Ngày quay lại phải trước ngày kết thúc phân công ban đầu.")
            if source_data["start"] == start:
                previous = {**source, "deleted": True}
            else:
                previous = {**source, "data": {**source_data, "end": start}}
            moved = self._row("assignment", {**source_data, "project_id": target, "role": role,
                                             "start": start, "end": end, "note": note})
            changed = [previous, moved]
            if end:
                changed.append(self._row("assignment", {**source_data, "start": end}))
            return self._apply(conn, records, changed, "transfer")

    def undo(self, identifier, revision):
        with self.connection(write=True) as conn:
            self._guard(conn, revision)
            event = self._event(conn, identifier)
            if event is None:
                raise d.DomainError("Không tìm thấy thay đổi.", 404)
            records = self._records(conn)
            after = []
            for change in event["changes"]:
                current = change["after"]
                if records.get(current["id"]) != current:
                    raise d.DomainError("Bản ghi đã được chỉnh sửa sau mốc này. Hãy hoàn tác các thay đổi mới hơn trước.", 409)
                after.append(change["before"] or {**current, "deleted": True})
            return self._apply(conn, records, after, "undo", identifier)

    def _export(self, conn):
        return {"format": d.FORMAT, "schema_version": d.VERSION, "exported_at": d.now(),
                "records": list(self._records(conn).values()), "events": self._events(conn)}

    def export(self):
        with self.connection() as conn:
            return self._export(conn)

    def replace(self, snapshot, revision, preserve):
        records, events = validate_snapshot(snapshot)
        with self.connection(write=True) as conn:
            self._guard(conn, revision)
            preserved = preserve(self._export(conn))
            self._clear(conn)
            for row in records.values():
                self._write_record(conn, row)
            for event in events:
                self._write_event(conn, event)
            return {"revision": self._bump_revision(conn), "preserved": str(preserved)}



class Store(Workspace):
    def __init__(self, filename):
        self.filename = Path(filename)
        self.filename.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self.connection(write=True) as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                for statement in SCHEMA.strip().split(";"):
                    if statement.strip():
                        conn.execute(statement)
                conn.execute("INSERT INTO metadata VALUES ('revision', ?)", (d.new_id(),))
                conn.execute(f"PRAGMA user_version = {d.VERSION}")
            elif 1 <= version < d.VERSION:
                records, events = validate_snapshot({**self._export(conn), "schema_version": version})
                for row in records.values():
                    self._write_record(conn, row)
                conn.executemany("UPDATE events SET payload=? WHERE id=?",
                                 ((json.dumps(event, ensure_ascii=False), event["id"]) for event in events))
                self._bump_revision(conn)
                conn.execute(f"PRAGMA user_version = {d.VERSION}")
            elif version != d.VERSION:
                raise RuntimeError(f"Phiên bản SQLite {version} chưa được hỗ trợ.")

    @contextmanager
    def connection(self, write=False):
        import sqlite3

        conn = sqlite3.connect(self.filename, timeout=15, isolation_level=None)
        try:
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _records(conn):
        return {key: json.loads(payload) for key, payload in conn.execute("SELECT id, payload FROM records")}

    @staticmethod
    def _events(conn):
        return [json.loads(row[0]) for row in conn.execute("SELECT payload FROM events ORDER BY seq")]

    @staticmethod
    def _revision(conn):
        return conn.execute("SELECT value FROM metadata WHERE key='revision'").fetchone()[0]

    @staticmethod
    def _bump_revision(conn):
        revision = d.new_id()
        conn.execute("UPDATE metadata SET value=? WHERE key='revision'", (revision,))
        return revision

    @staticmethod
    def _write_record(conn, row):
        conn.execute("INSERT INTO records VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                     (row["id"], json.dumps(row, ensure_ascii=False)))

    @staticmethod
    def _write_event(conn, event):
        conn.execute("INSERT INTO events(id, payload) VALUES (?, ?)",
                     (event["id"], json.dumps(event, ensure_ascii=False)))

    @staticmethod
    def _event(conn, identifier):
        found = conn.execute("SELECT payload FROM events WHERE id=?", (identifier,)).fetchone()
        return json.loads(found[0]) if found is not None else None

    @staticmethod
    def _purge(conn, records, events, changed):
        conn.execute("PRAGMA secure_delete = ON")
        conn.executemany("DELETE FROM records WHERE id=?", ((key,) for key in records))
        conn.executemany("DELETE FROM events WHERE id=?", ((key,) for key in events))
        conn.executemany("UPDATE events SET payload=? WHERE id=?",
                         ((json.dumps(event, ensure_ascii=False), event["id"]) for event in changed))

    @staticmethod
    def _clear(conn):
        conn.execute("DELETE FROM records")
        conn.execute("DELETE FROM events")

def _timestamp(value):
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except (ValueError, TypeError):
        return False


def _row_shape(row, version):
    if (not isinstance(row, dict) or row.keys() != {"id", "kind", "data", "deleted"}
            or not d.is_id(row["id"]) or type(row["deleted"]) is not bool or not isinstance(row["data"], dict)):
        raise d.DomainError("Bản ghi trong bản sao lưu không hợp lệ.")
    if version == 1 and row["kind"] in ("project", "risk") and "progress" not in row["data"]:
        progress = 100 if row["kind"] == "risk" and row["data"].get("status") == "resolved" else 0
        row = {**row, "data": {**row["data"], "progress": progress}}
    if version < 3 and row["kind"] == "project" and "gitlab_url" not in row["data"]:
        row = {**row, "data": {**row["data"], "gitlab_url": ""}}
    if version < 4 and row["kind"] == "project" and "pinned" not in row["data"]:
        row = {**row, "data": {**row["data"], "pinned": False}}
    if version < 6 and row["kind"] == "project":
        status = row["data"].get("status")
        if isinstance(status, str) and status in d.LEGACY_PROJECT_STATES:
            row = {**row, "data": {**row["data"], "status": d.LEGACY_PROJECT_STATES[status]}}
    if version < 7 and row["kind"] == "project":
        row = {**row, "data": {"load": None, **row["data"]}}
    if version < 7 and row["kind"] == "person":
        row = {**row, "data": {"phone": "", "address": "", **row["data"]}}
    if version < 8 and row["kind"] == "project":
        data = {"deadline": None, "deadline_note": "", **row["data"]}
        if data.get("load") is not None:
            data["load"] = d.integer("Độ bận dự án", 0, 3)(data["load"]) + 1
        row = {**row, "data": data}
    if version < 10 and row["kind"] == "project":
        row = {**row, "data": {"role_loads": {}, **row["data"]}}
    if d.normalize(row["kind"], row["data"]) != row["data"]:
        raise d.DomainError("Bản ghi trong bản sao lưu không hợp lệ.")
    return row


def validate_snapshot(snapshot):
    if (not isinstance(snapshot, dict) or snapshot.get("format") != d.FORMAT
            or type(snapshot.get("schema_version")) is not int or not 1 <= snapshot["schema_version"] <= d.VERSION):
        raise d.DomainError("Tệp không đúng định dạng CTO Workspace hoặc phiên bản chưa được hỗ trợ.")
    if (not _timestamp(snapshot.get("exported_at"))
            or not isinstance(snapshot.get("records"), list) or not isinstance(snapshot.get("events"), list)):
        raise d.DomainError("Bản sao lưu thiếu dữ liệu hoặc lịch sử.")
    version = snapshot["schema_version"]
    records = {}
    for raw in snapshot["records"]:
        row = _row_shape(raw, version)
        if row["id"] in records:
            raise d.DomainError("Bản sao lưu chứa mã bản ghi trùng lặp.")
        records[row["id"]] = row
    replay = {}
    event_ids = set()
    events = []
    for event in snapshot["events"]:
        if (not isinstance(event, dict) or event.keys() != {"id", "at", "action", "undo_of", "changes"}
                or not d.is_id(event["id"]) or event["id"] in event_ids
                or not isinstance(event["action"], str) or event["action"] not in ACTIONS
                or not _timestamp(event["at"]) or not isinstance(event["changes"], list) or not event["changes"]):
            raise d.DomainError("Bản sao lưu chứa sự kiện không hợp lệ.")
        if event["action"] == "undo":
            if not d.is_id(event["undo_of"]) or event["undo_of"] not in event_ids:
                raise d.DomainError("Bản sao lưu chứa liên kết hoàn tác không hợp lệ.")
        elif event["undo_of"] is not None:
            raise d.DomainError("Bản sao lưu chứa liên kết lịch sử không hợp lệ.")
        event_ids.add(event["id"])
        changed_ids = set()
        changes = []
        for change in event["changes"]:
            if not isinstance(change, dict) or change.keys() != {"before", "after"}:
                raise d.DomainError("Bản sao lưu chứa thay đổi không hợp lệ.")
            before = _row_shape(change["before"], version) if change["before"] is not None else None
            after = _row_shape(change["after"], version)
            identifier = after["id"]
            if (identifier in changed_ids or replay.get(identifier) != before or before == after
                    or (before and before["kind"] != after["kind"]) or (before is None and after["deleted"])):
                raise d.DomainError("Chuỗi thay đổi trong bản sao lưu không nhất quán.")
            changed_ids.add(identifier)
            replay[identifier] = after
            changes.append({"before": before, "after": after})
        events.append({**event, "changes": changes})
    if replay != records:
        raise d.DomainError("Dữ liệu hiện tại không khớp với lịch sử trong bản sao lưu.")
    d.check_records(records)
    return records, events
