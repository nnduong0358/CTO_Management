"""Cloudflare Worker entry point for the online workspace."""
import base64
import hmac
import json
from urllib.parse import urlsplit

from workers import Response, WorkerEntrypoint

from cto import domain as d
from cto.api import XLSX, workspace_report, write_workspace
from cto.cloud_store import CloudStore, cloud_today

MAX_BODY = 8 * 1024 * 1024
SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        "img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    ),
}


def respond(body, status=200, mime="application/json; charset=utf-8", filename=None, headers=None):
    response_headers = {**SECURITY_HEADERS, "Content-Type": mime, **(headers or {})}
    if filename:
        response_headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return Response(body, status=status, headers=response_headers)


def json_response(value, status=200, filename=None, headers=None):
    return respond(json.dumps(value, ensure_ascii=False, separators=(",", ":")),
                   status, filename=filename, headers=headers)


async def read_body(request):
    if (request.headers.get("Content-Type") or "").split(";", 1)[0].lower() != "application/json":
        raise d.DomainError("Định dạng yêu cầu phải là JSON.", 415)
    if request.body is None:
        raise d.DomainError("Yêu cầu trống.")
    reader = request.body.getReader()
    body = bytearray()
    try:
        while True:
            chunk = await reader.read()
            if chunk.done:
                break
            if len(body) + chunk.value.byteLength > MAX_BODY:
                await reader.cancel()
                raise d.DomainError("Tệp vượt quá giới hạn nhập 8 MiB trên Cloudflare.", 413)
            body.extend(chunk.value.to_bytes())
    finally:
        reader.releaseLock()
    try:
        payload = json.loads(body)
    except (ValueError, RecursionError) as exc:
        raise d.DomainError("Không đọc được JSON.") from exc
    if not isinstance(payload, dict):
        raise d.DomainError("Dữ liệu gửi lên không hợp lệ.")
    return payload


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        password = getattr(self.env, "CTO_PASSWORD", None)
        if not isinstance(password, str) or len(password) < 24:
            return json_response({"error": "Hãy đặt mật khẩu CTO_PASSWORD từ 24 ký tự trở lên."}, 503)
        expected = b"Basic " + base64.b64encode(f"cto:{password}".encode())
        supplied = (request.headers.get("Authorization") or "").encode()
        if not hmac.compare_digest(supplied, expected):
            return json_response({"error": "Hãy đăng nhập để mở CTO Workspace."}, 401, headers={
                "WWW-Authenticate": 'Basic realm="CTO Workspace", charset="UTF-8"',
            })

        url = urlsplit(request.url)
        if not url.path.startswith("/api/"):
            asset = await self.env.ASSETS.fetch(request)
            response = asset.replace_body(asset.body)
            for key, value in SECURITY_HEADERS.items():
                response.js_object.headers.set(key, value)
            return response

        try:
            origin = f"{url.scheme}://{url.netloc}"
            headers = request.headers
            if (headers.get("X-CTO-Workspace") != "1"
                    or (headers.get("Origin") or origin) != origin
                    or (headers.get("Sec-Fetch-Site") or "same-origin") != "same-origin"):
                raise d.DomainError("Yêu cầu phải đến từ giao diện CTO Workspace.", 403)
            cloud = CloudStore(self.env.DB)
            if request.method == "GET":
                return await self.get_workspace(cloud, url.path)
            if request.method == "POST":
                return await self.post_workspace(cloud, url.path, await read_body(request))
            raise d.DomainError("Phương thức không hợp lệ.", 405)
        except d.DomainError as exc:
            return json_response({"error": str(exc)}, exc.status)
        except Exception as exc:
            print(f"Workspace request failed: {type(exc).__name__}")
            return json_response({"error": "Không thể hoàn tất thao tác. Hãy kiểm tra cấu hình D1 và log của Worker."}, 500)

    async def get_workspace(self, cloud, path):
        if path == "/api/backup":
            return json_response({"cloud": True, "has_backup": await cloud.backup_exists()})
        if path == "/api/state":
            return json_response((await cloud.load()).view())
        if path == "/api/export":
            return json_response((await cloud.load()).export(), filename=f"cto-{cloud_today()}.json")
        if path == "/api/backup/export":
            workspace = await cloud.load(backup=True)
            snapshot = {**workspace.export(), "exported_at": workspace.revision}
            return json_response(snapshot, filename=f"truoc-nhap-{workspace.revision[:10]}.json")
        raise d.DomainError("Không tìm thấy trang.", 404)

    async def post_workspace(self, cloud, path, payload):
        workspace = await cloud.load()
        if path == "/api/report":
            return respond(workspace_report(workspace, payload), mime=XLSX,
                           filename=f"cto-bao-cao-{cloud_today()}.xlsx")

        old_revision = workspace.revision
        old_records = dict(workspace.records)
        old_events = {key: (index, event) for index, (key, event) in enumerate(workspace.events.items(), 1)}
        result = write_workspace(workspace, path, payload, lambda _: "mục Bản sao trước khi nhập")
        await cloud.save(workspace, old_revision, old_records, old_events, backup=path == "/api/import")
        return json_response(result)
