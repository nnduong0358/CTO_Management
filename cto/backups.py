"""Daily backups, machine-local settings and optional Google Drive authorization."""
import base64
import hashlib
import json
import os
import secrets
import tempfile
import threading
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import domain as d

TOKEN_URL = "https://oauth2.googleapis.com/token"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
FILES = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
SCOPE = "https://www.googleapis.com/auth/drive.file"


def encode_json(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def atomic_write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        name = temporary.name
        with temporary:
            temporary.write(content)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(temporary.name):
            os.unlink(temporary.name)


def request_json(url, form=None, content=None, headers=None):
    if form is not None:
        content = urlencode(form).encode("ascii")
    request = Request(url, data=content, headers=headers or {})
    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        try:
            error = json.load(exc).get("error")
            code = error.get("status") if isinstance(error, dict) else error
        except (ValueError, AttributeError):
            code = None
        name = code if isinstance(code, str) and code.replace("_", "").isalnum() else exc.code
        hint = " Hãy kết nối lại tài khoản Google Drive." if code in ("invalid_grant", "invalid_client") else ""
        raise d.DomainError(f"Google Drive báo lỗi ({name}).{hint}", 502) from exc
    except (URLError, TimeoutError, ValueError) as exc:
        raise d.DomainError("Không kết nối được với Google Drive. Hãy kiểm tra mạng.", 502) from exc


class Backups:
    def __init__(self, service, config_file, default_folder):
        self.store = service
        self.path = Path(config_file)
        self.default_folder = Path(default_folder)
        self.lock = threading.RLock()
        self.running = threading.Lock()
        self.stop = threading.Event()
        self.pending_oauth = None
        self.public_error = None
        self.oauth_error = None
        self.next_retry = 0
        default = {"enabled": True, "destination": "folder", "folder": "", "drive": None,
                   "last": None, "last_daily": None, "instance": d.new_id(), "revision": d.new_id()}
        if self.path.is_file():
            with self.path.open(encoding="utf-8") as config:
                self.config = {**default, **json.load(config)}
        else:
            self.config = default
            self._save(self.config)

    def _save(self, config):
        atomic_write(self.path, encode_json(config))
        self.config = config

    def view(self):
        with self.lock:
            cfg = self.config
            drive = cfg["drive"] or {}
            return {"enabled": cfg["enabled"], "destination": cfg["destination"], "folder": cfg["folder"],
                    "default_folder": str(self.default_folder), "last": cfg["last"], "error": self.public_error,
                    "drive_configured": bool(drive), "drive_connected": bool(drive.get("refresh_token")),
                    "oauth_error": self.oauth_error, "revision": cfg["revision"],
                    "data_file": str(self.store.filename)}

    def configure(self, payload):
        with self.running, self.lock:
            previous = self.config
            if previous["revision"] != payload.get("revision"):
                raise d.DomainError("Cài đặt đã thay đổi. Hãy tải lại để tiếp tục.", 409)
            destination = d.choice("Nơi lưu", {"folder", "drive"})(payload.get("destination"))
            enabled = payload.get("enabled")
            if type(enabled) is not bool:
                raise d.DomainError("Cài đặt sao lưu không hợp lệ.")
            folder = d.string("Đường dẫn thư mục", 2000)(payload.get("folder", ""))
            if folder:
                if "\x00" in folder or not Path(folder).expanduser().is_absolute():
                    raise d.DomainError("Hãy nhập đường dẫn tuyệt đối đến thư mục sao lưu.")
                folder = str(Path(folder).expanduser())
                if destination == "folder":
                    try:
                        Path(folder).mkdir(parents=True, exist_ok=True, mode=0o700)
                    except OSError as exc:
                        raise d.DomainError("Không thể mở hoặc tạo thư mục sao lưu đã chọn.") from exc
            drive = previous["drive"]
            raw_client = payload.get("client")
            if raw_client is not None:
                if not isinstance(raw_client, dict) or not isinstance(raw_client.get("installed"), dict):
                    raise d.DomainError("Hãy chọn tệp JSON của OAuth client loại Desktop app.")
                installed = raw_client["installed"]
                client_id = d.string("Client ID", 512, True)(installed.get("client_id"))
                client_secret = d.string("Client secret", 512, True)(installed.get("client_secret"))
                if not client_id.endswith(".apps.googleusercontent.com"):
                    raise d.DomainError("Client ID Google không hợp lệ.")
                if not drive or (drive["client_id"], drive["client_secret"]) != (client_id, client_secret):
                    drive = {"client_id": client_id, "client_secret": client_secret}
                    self.pending_oauth = None
                    self.oauth_error = None
            next_config = {**previous, "destination": destination, "folder": folder,
                           "enabled": enabled, "drive": drive, "revision": d.new_id()}
            self._save(next_config)
            self.next_retry = 0
            self.public_error = None
            return self.view()

    def start_oauth(self, origin):
        with self.lock:
            drive = self.config["drive"]
            if not drive:
                raise d.DomainError("Hãy nạp và lưu tệp OAuth Desktop app trước.")
            state = secrets.token_urlsafe(32)
            verifier = secrets.token_urlsafe(64)
            challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
            redirect = f"{origin}/oauth/callback"
            self.pending_oauth = (state, verifier, redirect, dict(drive), time.monotonic() + 600)
            self.oauth_error = None
            return AUTH_URL + "?" + urlencode({
                "client_id": drive["client_id"], "redirect_uri": redirect, "response_type": "code",
                "scope": SCOPE, "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
                "access_type": "offline", "prompt": "consent",
            })

    def finish_oauth(self, state, code):
        with self.lock:
            pending = self.pending_oauth
            if not isinstance(state, str) or not pending or not secrets.compare_digest(state, pending[0]):
                raise d.DomainError("Phiên liên kết Drive không hợp lệ.")
            self.pending_oauth = None
        _, verifier, redirect, drive, expires = pending
        try:
            if not code or time.monotonic() > expires:
                raise d.DomainError("Phiên liên kết đã hết hạn hoặc quyền truy cập chưa được cấp.")
            result = request_json(TOKEN_URL, form={
                "client_id": drive["client_id"], "client_secret": drive["client_secret"],
                "code": code, "code_verifier": verifier, "redirect_uri": redirect,
                "grant_type": "authorization_code",
            })
            if not result.get("refresh_token"):
                raise d.DomainError("Google chưa cấp quyền sao lưu tự động. Hãy kết nối lại.")
            with self.running, self.lock:
                if self.config["drive"] != drive:
                    raise d.DomainError("Thông tin OAuth đã thay đổi. Hãy kết nối lại.")
                linked = {"client_id": drive["client_id"], "client_secret": drive["client_secret"],
                          "refresh_token": result["refresh_token"]}
                # A fresh authorization may be for a different Drive account.
                self._save({**self.config, "drive": linked, "revision": d.new_id()})
                self.oauth_error = None
                self.next_retry = 0
                self.public_error = None
        except d.DomainError as exc:
            with self.lock:
                self.oauth_error = str(exc)
            raise

    def disconnect(self, revision):
        with self.running, self.lock:
            if self.config["revision"] != revision:
                raise d.DomainError("Cài đặt đã thay đổi. Hãy tải lại để tiếp tục.", 409)
            self.pending_oauth = None
            self.oauth_error = None
            self._save({**self.config, "drive": None, "revision": d.new_id()})
            return self.view()

    def preserve(self, snapshot):
        path = self.default_folder / f"truoc-nhap-{d.today()}-{d.new_id()[:8]}.json"
        atomic_write(path, encode_json(snapshot))
        return path

    @staticmethod
    def _drive_headers(drive):
        if not drive or not drive.get("refresh_token"):
            raise d.DomainError("Chưa kết nối Google Drive. Mở Sao lưu & dữ liệu để thiết lập.")
        result = request_json(TOKEN_URL, form={
            "client_id": drive["client_id"], "client_secret": drive["client_secret"],
            "refresh_token": drive["refresh_token"], "grant_type": "refresh_token",
        })
        return {"Authorization": "Bearer " + result["access_token"]}

    @staticmethod
    def _drive_upload(config, filename, content, key):
        auth = Backups._drive_headers(config["drive"])
        query = "trashed = false and appProperties has { key='ctoWorkspaceBackup' and value='" + key + "' }"
        existing = request_json(FILES + "?" + urlencode({"q": query, "fields": "files(id)"}), headers=auth)
        if existing.get("files"):
            return
        boundary = secrets.token_hex(24)
        metadata = {"name": filename, "appProperties": {"ctoWorkspaceBackup": key}}
        parts = [
            f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode(),
            encode_json(metadata),
            f"\r\n--{boundary}\r\nContent-Type: application/json\r\n\r\n".encode(), content,
            f"\r\n--{boundary}--\r\n".encode(),
        ]
        request_json(UPLOAD + "?uploadType=multipart&fields=id", content=b"".join(parts),
                     headers={**auth, "Content-Type": f"multipart/related; boundary={boundary}"})

    def run(self, automatic=False):
        with self.running:
            with self.lock:
                config = self.config
            day = d.today()
            destination = config["destination"]
            folder = Path(config["folder"] or self.default_folder)
            drive = config["drive"] or {}
            target = str(folder) if destination == "folder" else drive.get("refresh_token")
            fingerprint = hashlib.sha256(str(target).encode()).hexdigest()
            daily = [day, destination, fingerprint]
            if automatic and (not config["enabled"] or config["last_daily"] == daily):
                return None
            suffix = "" if automatic else f"-{d.new_id()[:8]}"
            filename = f"cto-{day}{suffix}.json"
            if destination == "drive":
                filename = f"cto-{config['instance'][:8]}-{day}{suffix}.json"
            try:
                snapshot = self.store.export()
                if automatic and not snapshot["events"]:
                    return None
                content = encode_json(snapshot)
                if destination == "drive":
                    key = f"{config['instance']}-{day}{suffix}"
                    self._drive_upload(config, filename, content, key)
                    location = f"Google Drive / {filename}"
                else:
                    path = folder / filename
                    atomic_write(path, content)
                    location = str(path)
                result = {"at": d.now(), "location": location}
                with self.lock:
                    self._save({**self.config, "last": result,
                                "last_daily": daily if automatic else self.config["last_daily"]})
                    self.public_error = None
                return result
            except (d.DomainError, OSError) as exc:
                message = str(exc) if isinstance(exc, d.DomainError) else "Không thể ghi tệp sao lưu. Hãy kiểm tra thư mục và quyền ghi."
                with self.lock:
                    self.public_error = message
                    self.next_retry = time.monotonic() + 300
                raise d.DomainError(message, 502) from exc

    def worker(self):
        while not self.stop.is_set():
            try:
                if time.monotonic() >= self.next_retry:
                    self.run(automatic=True)
            except d.DomainError:
                pass
            self.stop.wait(30)
