"""Run the shared workspace rules against records and history stored in D1."""
import json
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from . import domain as d
from .store import Workspace

REVISION_SQL = "SELECT value FROM metadata WHERE key='revision'"
MATCH_REVISION = f"({REVISION_SQL}) = ?"
MAX_ROW_BYTES = 1_500_000
BATCH_BYTES = 750_000
VIETNAM_TIME = timezone(timedelta(hours=7))


def cloud_today():
    return datetime.now(VIETNAM_TIME).date().isoformat()


class RequestWorkspace(Workspace):
    """A request-local working copy. The Worker persists it after validation."""

    today = staticmethod(cloud_today)

    def __init__(self, revision, records, events):
        self.revision = revision
        self.records = {row["id"]: row for row in records}
        self.events = {event["id"]: event for event in events}

    @contextmanager
    def connection(self, write=False):
        yield self

    @staticmethod
    def _records(conn):
        return dict(conn.records)

    @staticmethod
    def _events(conn):
        return list(conn.events.values())

    @staticmethod
    def _event(conn, identifier):
        return conn.events.get(identifier)

    @staticmethod
    def _revision(conn):
        return conn.revision

    @staticmethod
    def _bump_revision(conn):
        conn.revision = d.new_id()
        return conn.revision

    @staticmethod
    def _write_record(conn, row):
        conn.records[row["id"]] = row

    @staticmethod
    def _write_event(conn, event):
        conn.events[event["id"]] = event

    @staticmethod
    def _purge(conn, records, events, changed):
        for key in records:
            del conn.records[key]
        for key in events:
            del conn.events[key]
        for event in changed:
            conn.events[event["id"]] = event

    @staticmethod
    def _clear(conn):
        conn.records.clear()
        conn.events.clear()


def json_groups(rows):
    """Keep grouped bind parameters and individual D1 rows within size limits."""
    group, size = [], 2
    for row in rows:
        encoded = json.dumps(row, ensure_ascii=False, separators=(",", ":"))
        length = len(encoded.encode("utf-8")) + 1
        if length > MAX_ROW_BYTES:
            raise d.DomainError("Một mục dữ liệu quá lớn để lưu trên Cloudflare.", 413)
        if group and size + length > BATCH_BYTES:
            yield f"[{','.join(group)}]"
            group, size = [], 2
        group.append(encoded)
        size += length
    if group:
        yield f"[{','.join(group)}]"


class CloudStore:
    def __init__(self, database):
        self.database = database

    async def _batch(self, commands):
        statements = []
        for sql, args in commands:
            statement = self.database.prepare(sql)
            statements.append(statement.bind(*args) if args else statement)
        return await self.database.batch(statements)

    async def load(self, backup=False):
        if backup:
            marker = "SELECT value FROM metadata WHERE key='backup_at'"
            prefix = "backup_"
        else:
            marker, prefix = REVISION_SQL, ""
        metadata, records, events = await self._batch([
            (marker, ()),
            (f"SELECT payload FROM {prefix}records", ()),
            (f"SELECT payload FROM {prefix}events ORDER BY seq", ()),
        ])
        revision = next((row.value for row in metadata.results), None)
        if revision is None:
            if backup:
                raise d.DomainError("Chưa có bản sao trước khi nhập.", 404)
            raise RuntimeError("Missing D1 workspace revision")
        workspace = RequestWorkspace(revision,
                                     (json.loads(row.payload) for row in records.results),
                                     (json.loads(row.payload) for row in events.results))
        return workspace

    async def backup_exists(self):
        statement = self.database.prepare("SELECT value FROM metadata WHERE key='backup_at'")
        return bool(await statement.first("value"))

    async def save(self, workspace, previous_revision, previous_records, previous_events, backup=False):
        if workspace.revision == previous_revision:
            return
        commands = []

        def add(sql, *args):
            commands.append((sql, (*args, previous_revision)))

        # D1 executes the whole batch atomically. Every write checks the old
        # revision, and the revision changes only after the final data write.
        if backup:
            for table, columns in [("records", "id,payload"), ("events", "id,seq,payload")]:
                add(f"DELETE FROM backup_{table} WHERE {MATCH_REVISION}")
                add(f"INSERT INTO backup_{table} ({columns}) SELECT {columns} FROM {table} WHERE {MATCH_REVISION}")
            add(f"""INSERT INTO metadata (key,value) SELECT 'backup_at', ? WHERE {MATCH_REVISION}
                    ON CONFLICT(key) DO UPDATE SET value=excluded.value""", d.now())

        for table, old_ids, new_ids in [
            ("records", previous_records.keys(), workspace.records.keys()),
            ("events", previous_events.keys(), workspace.events.keys()),
        ]:
            for ids in json_groups(sorted(old_ids - new_ids)):
                add(f"DELETE FROM {table} WHERE id IN (SELECT value FROM json_each(?)) AND {MATCH_REVISION}", ids)

        records = (row for key, row in workspace.records.items() if previous_records.get(key) != row)
        for rows in json_groups(records):
            add(f"""INSERT INTO records (id,payload)
                    SELECT json_extract(value,'$.id'), value FROM json_each(?) WHERE {MATCH_REVISION}
                    ON CONFLICT(id) DO UPDATE SET payload=excluded.payload""", rows)

        events = ((index, event) for index, (key, event) in enumerate(workspace.events.items(), 1)
                  if previous_events.get(key) != (index, event))
        for rows in json_groups(events):
            add(f"""INSERT INTO events (id,seq,payload)
                    SELECT json_extract(value,'$[1].id'), json_extract(value,'$[0]'),
                           json_extract(value,'$[1]') FROM json_each(?) WHERE {MATCH_REVISION}
                    ON CONFLICT(id) DO UPDATE SET seq=excluded.seq,payload=excluded.payload""", rows)

        add("UPDATE metadata SET value=? WHERE key='revision' AND value=?", workspace.revision)
        results = await self._batch(commands)
        if results[len(commands) - 1].meta.changes != 1:
            raise d.DomainError(d.REVISION_CONFLICT, 409)
