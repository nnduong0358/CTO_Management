"""Run with Python 3.10+ and open the printed loopback address in Chrome."""
import argparse
import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from cto import domain as d
from cto.backups import Backups, encode_json
from cto.reports import report
from cto.store import Store

BASE = Path(__file__).resolve().parent
WEB = BASE / "web"
MAX_BODY = 128 * 1024 * 1024
FILES = {"/": "index.html", "/app.js": "app.js", "/styles.css": "styles.css"}
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, store, backups):
        self.store = store
        self.backups = backups
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.host


class Handler(BaseHTTPRequestHandler):
    server_version = "CTOWorkspace/1.0"

    def log_request(self, code="-", size="-"):
        # OAuth callbacks carry a short-lived secret in the query string.
        if str(code).startswith("5"):
            self.log_message("%s %s %s", self.command, urlsplit(self.path).path, code)

    def respond(self, status, body, mime, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; "
                         "connect-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def json(self, value, status=200, filename=None):
        self.respond(status, encode_json(value), "application/json; charset=utf-8", filename)

    def require_local(self, api=False):
        if self.headers.get("Host") != self.server.host:
            raise d.DomainError("Hãy mở công cụ tại " + self.server.origin + ".", 403)
        if api and (self.headers.get("X-CTO-Workspace") != "1"
                    or self.headers.get("Origin", self.server.origin) != self.server.origin
                    or self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"):
            raise d.DomainError("Yêu cầu phải đến từ giao diện CTO Workspace.", 403)

    def body(self):
        if self.headers.get_content_type() != "application/json":
            raise d.DomainError("Định dạng yêu cầu phải là JSON.", 415)
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError as exc:
            raise d.DomainError("Kích thước yêu cầu không hợp lệ.") from exc
        if length <= 0 or length > MAX_BODY:
            raise d.DomainError("Tệp dữ liệu vượt quá giới hạn 128 MB hoặc trống.", 413)
        try:
            parsed = json.loads(self.rfile.read(length))
        except (ValueError, RecursionError) as exc:
            raise d.DomainError("Không đọc được JSON.") from exc
        if not isinstance(parsed, dict):
            raise d.DomainError("Dữ liệu gửi lên không hợp lệ.")
        return parsed

    def handle_route(self, method):
        route = urlsplit(self.path)
        api = route.path.startswith("/api/")
        self.require_local(api=api)
        store, backups = self.server.store, self.server.backups
        if method == "GET":
            if route.path in FILES:
                file = WEB / FILES[route.path]
                mime = mimetypes.guess_type(file)[0]
                return self.respond(200, file.read_bytes(), mime + "; charset=utf-8")
            if route.path == "/oauth/callback":
                query = parse_qs(route.query)
                try:
                    backups.finish_oauth(query.get("state", [None])[0], query.get("code", [None])[0])
                    result = "connected"
                except d.DomainError:
                    result = "error"
                self.send_response(303)
                self.send_header("Location", "/?drive=" + result + "#/backup")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                return
            if route.path == "/api/state":
                return self.json(store.view())
            if route.path == "/api/backup":
                return self.json(backups.view())
            if route.path == "/api/export":
                return self.json(store.export(), filename=f"cto-{d.today()}.json")
        if method == "POST" and api:
            payload = self.body()
            revision = payload.get("revision")
            identifier = payload.get("id")
            if route.path == "/api/save":
                return self.json(store.save(payload))
            if route.path == "/api/action":
                return self.json(store.record_action(identifier, payload.get("action"), revision))
            if route.path == "/api/person/purge":
                return self.json(store.purge_person(identifier, revision, payload.get("confirmed")))
            if route.path == "/api/project/purge":
                return self.json(store.purge_project(identifier, revision, payload.get("confirmed")))
            if route.path == "/api/transfer":
                return self.json(store.transfer(payload))
            if route.path == "/api/undo":
                if not d.is_id(identifier):
                    raise d.DomainError("Mã thay đổi không hợp lệ.")
                return self.json(store.undo(identifier, revision))
            if route.path == "/api/import":
                return self.json(store.replace(payload.get("snapshot"), revision, backups.preserve))
            if route.path == "/api/backup":
                return self.json(backups.configure(payload))
            if route.path == "/api/backup/run":
                return self.json(backups.run())
            if route.path == "/api/drive/start":
                return self.json({"url": backups.start_oauth(self.server.origin)})
            if route.path == "/api/drive/disconnect":
                return self.json(backups.disconnect(revision))
            if route.path == "/api/report":
                scope = d.choice("Phạm vi báo cáo", {"all", "projects", "people"})(payload.get("scope"))
                projects = payload.get("projects", [])
                if not isinstance(projects, list) or not all(d.is_id(key) for key in projects):
                    raise d.DomainError("Dự án được chọn không hợp lệ.")
                person = d.reference("Nhân sự")(payload.get("person"))
                output = report(store.view(), scope, projects, payload.get("children") is True, person)
                return self.respond(200, output, XLSX, f"cto-bao-cao-{d.today()}.xlsx")
        raise d.DomainError("Không tìm thấy trang.", 404)

    def safe_route(self, method):
        try:
            self.handle_route(method)
        except d.DomainError as exc:
            self.json({"error": str(exc)}, exc.status)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            self.log_error("Internal error (%s)", type(exc).__name__)
            self.json({"error": "Không thể hoàn tất thao tác. Hãy kiểm tra dữ liệu và quyền ghi trên máy."}, 500)

    def do_GET(self):
        self.safe_route("GET")

    def do_POST(self):
        self.safe_route("POST")


def default_data_dir():
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "CTO Workspace"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "CTO Workspace"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "cto-workspace"


def main():
    parser = argparse.ArgumentParser(description="CTO Workspace trên máy cá nhân")
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--data-dir", type=Path, help="Thay thư mục lưu SQLite và cài đặt")
    parser.add_argument("--backup-dir", type=Path, help="Thay thư mục sao lưu mặc định")
    parser.add_argument("--demo", action="store_true", help="Dùng dữ liệu mẫu độc lập")
    args = parser.parse_args()
    data_dir = args.data_dir or (BASE / "demo-data" if args.demo else default_data_dir())
    default_backup = BASE / ("demo-backups" if args.demo else "backups")
    os.umask(0o077)
    store = Store(data_dir.resolve() / "workspace.sqlite3")
    if args.demo:
        from cto.demo import seed
        seed(store)
    backups = Backups(store, store.filename.parent / "settings.json",
                      (args.backup_dir or default_backup).resolve())
    with LocalServer(args.port, store, backups) as server:
        Thread(target=backups.worker, daemon=True).start()
        print(f"CTO Workspace: {server.origin}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            backups.stop.set()


if __name__ == "__main__":
    main()
