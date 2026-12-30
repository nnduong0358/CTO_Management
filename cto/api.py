"""Workspace API operations shared by the local server and Cloudflare Worker."""
from . import domain as d
from .reports import report

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def write_workspace(store, route, payload, preserve):
    revision = payload.get("revision")
    identifier = payload.get("id")
    if route == "/api/save":
        return store.save(payload)
    if route == "/api/action":
        return store.record_action(identifier, payload.get("action"), revision)
    if route == "/api/person/purge":
        return store.purge_person(identifier, revision, payload.get("confirmed"))
    if route == "/api/project/purge":
        return store.purge_project(identifier, revision, payload.get("confirmed"))
    if route == "/api/transfer":
        return store.transfer(payload)
    if route == "/api/undo":
        if not d.is_id(identifier):
            raise d.DomainError("Mã thay đổi không hợp lệ.")
        return store.undo(identifier, revision)
    if route == "/api/import":
        return store.replace(payload.get("snapshot"), revision, preserve)
    raise d.DomainError("Không tìm thấy trang.", 404)


def workspace_report(store, payload):
    scope = d.choice("Phạm vi báo cáo", {"all", "projects", "people"})(payload.get("scope"))
    projects = payload.get("projects", [])
    if not isinstance(projects, list) or not all(d.is_id(key) for key in projects):
        raise d.DomainError("Dự án được chọn không hợp lệ.")
    person = d.reference("Nhân sự")(payload.get("person"))
    return report(store.view(), scope, projects, payload.get("children") is True, person)
