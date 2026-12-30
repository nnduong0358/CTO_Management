"""Portable CTO data model and project inheritance."""
from collections import defaultdict
from datetime import date, datetime, timezone
from urllib.parse import urlsplit
from uuid import UUID, uuid4

FORMAT = "cto-workspace"
VERSION = 10
REVISION_CONFLICT = "Dữ liệu đã thay đổi ở cửa sổ khác. Hãy mở lại biểu mẫu trước khi lưu."

ROLES = {
    "backend": "Dev Backend", "frontend": "Dev Frontend", "tester": "Tester",
    "si": "SI", "manager": "Manager", "other": "Khác",
}
PROJECT_STATES = {
    "planned": "Lên kế hoạch",
    "active": "Đang thực hiện",
    "stg_delivered": "Đã giao STG",
    "live_delivered": "Đã giao Live",
    "awaiting_operation": "Đã làm xong, đợi vận hành",
    "unofficial_operation": "Đang vận hành nhưng chưa chính thức",
    "operating": "Đang vận hành",
    "rejected_operating": "Đã bị Reject nhưng vẫn vận hành",
    "stopped": "Tắt server, ngưng vận hành",
    "server_removed": "Đã backup và xóa server",
}
INACTIVE_PROJECT_STATES = {"stopped", "server_removed"}
_PROJECT_STAGE_ORDER = tuple(PROJECT_STATES)
SCHEDULED_PROJECT_STATES = frozenset(_PROJECT_STAGE_ORDER[:_PROJECT_STAGE_ORDER.index("operating")])
LEGACY_PROJECT_STATES = {"pre_operating": "awaiting_operation", "hold": "stopped", "closed": "server_removed"}
PROJECT_LOADS = {1: "Thấp", 2: "Trung", 3: "Cao", 4: "Rất cao"}
DEFAULT_PROJECT_LOAD = 1
WORKLOAD_POINTS = {1: "low_points", 2: "medium_points", 3: "high_points", 4: "very_high_points"}
WORKLOAD_THRESHOLDS = {"Trung": "medium_from", "Cao": "high_from", "Quá tải": "overload_from"}
DEFAULT_WORKLOAD_SETTINGS = {
    "low_points": 1, "medium_points": 2, "high_points": 3, "very_high_points": 4,
    "medium_from": 2, "high_from": 3, "overload_from": 5,
}
GOAL_TYPES = {"delivery": "Mục tiêu dự án", "technical": "Mục tiêu kỹ thuật"}
RISK_STATES = {"open": "Đang theo dõi", "mitigating": "Đang xử lý", "resolved": "Đã xử lý"}
REVIEW_TYPES = {"project": "Dự án", "person": "Nhân sự"}
KINDS = {
    "project": "Dự án", "person": "Nhân sự", "assignment": "Phân công",
    "goal": "Mục tiêu", "risk": "Rủi ro", "review": "Đánh giá", "milestone": "Cột mốc",
    "inherited_progress": "Tiến độ kế thừa", "workload_settings": "Công thức độ bận",
}


class DomainError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def today():
    return date.today().isoformat()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def new_id():
    return str(uuid4())


def is_id(value):
    try:
        return str(UUID(value)) == value
    except (TypeError, ValueError, AttributeError):
        return False


def string(label, limit=200, required=False, *, preserve_format=False):
    def check(value):
        if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
            raise DomainError(f"{label} cần {'có 1–' if required else 'không quá '}{limit} ký tự.")
        if "\x00" in value or any(0xD800 <= ord(char) <= 0xDFFF for char in value):
            raise DomainError(f"{label} chứa ký tự không hợp lệ.")
        stripped = value.strip()
        return value if preserve_format and stripped else stripped
    return check


def integer(label, minimum, maximum):
    def check(value):
        if type(value) is not int or not minimum <= value <= maximum:
            raise DomainError(f"{label} phải là số nguyên từ {minimum} đến {maximum}.")
        return value
    return check


def choice(label, values):
    def check(value):
        if not isinstance(value, str) or value not in values:
            raise DomainError(f"{label} không hợp lệ.")
        return value
    return check


def day(label, required=False):
    def check(value):
        if value is None and not required:
            return None
        try:
            if date.fromisoformat(value).isoformat() == value:
                return value
        except (TypeError, ValueError):
            pass
        raise DomainError(f"{label} không hợp lệ.")
    return check


def reference(label, required=False):
    def check(value):
        if value is None and not required:
            return None
        if not is_id(value):
            raise DomainError(f"{label} không hợp lệ.")
        return value
    return check


def gitlab_url(value):
    value = string("Link GitLab", 2048)(value)
    if not value:
        return ""
    if not any(char.isspace() or ord(char) < 32 or ord(char) == 127 or char == "\\" for char in value):
        try:
            parts = urlsplit(value)
            port = parts.port
            if (parts.scheme in {"http", "https"} and parts.hostname and "@" not in parts.netloc
                    and (port is None or port > 0)):
                return value
        except ValueError:
            pass
    raise DomainError("Link GitLab cần là địa chỉ HTTP hoặc HTTPS hợp lệ, không kèm thông tin đăng nhập.")


def pinned(value):
    if type(value) is not bool:
        raise DomainError("Trạng thái ghim dự án không hợp lệ.")
    return value


PROJECT_LOAD = integer("Độ bận dự án", min(PROJECT_LOADS), max(PROJECT_LOADS))


def project_load(value):
    return None if value is None else PROJECT_LOAD(value)


def role_loads(value):
    if not isinstance(value, dict) or not value.keys() <= ROLES.keys():
        raise DomainError("Độ bận theo vai trò không hợp lệ.")
    return {role: PROJECT_LOAD(load) for role, load in value.items()}


def effective_project_load(project, role=None):
    return project["role_loads"].get(role, project["load"] or DEFAULT_PROJECT_LOAD)


TITLE = string("Tên", 180, True)
NOTE = string("Ghi chú", 10000)
PROGRESS = integer("Tiến độ", 0, 100)
WORKLOAD_VALUE = integer("Điểm độ bận", 1, 2**31 - 1)
FIELDS = {
    "project": {"name": TITLE, "purpose": string("Thông tin", 4000, preserve_format=True),
                "note": string("Ghi chú", 10000, preserve_format=True), "status": choice("Trạng thái", PROJECT_STATES),
                "parent_id": reference("Dự án cha"), "progress": PROGRESS, "gitlab_url": gitlab_url,
                "pinned": pinned, "load": project_load, "deadline": day("Deadline"),
                "deadline_note": string("Nội dung Deadline", 10000, preserve_format=True), "role_loads": role_loads},
    "person": {"name": TITLE, "email": string("Email", 254), "phone": string("Số điện thoại", 60),
               "address": string("Địa chỉ", 1000, preserve_format=True), "note": NOTE},
    "assignment": {"project_id": reference("Dự án", True), "person_id": reference("Nhân sự", True),
                   "role": choice("Vai trò", ROLES), "start": day("Ngày bắt đầu", True),
                   "end": day("Ngày kết thúc"), "note": NOTE},
    "goal": {"project_id": reference("Dự án", True), "name": TITLE,
             "type": choice("Loại mục tiêu", GOAL_TYPES),
             "progress": PROGRESS, "due": day("Hạn hoàn thành"), "note": NOTE},
    "risk": {"project_id": reference("Dự án", True), "name": TITLE,
             "likelihood": integer("Khả năng xảy ra", 1, 5), "impact": integer("Mức ảnh hưởng", 1, 5),
             "status": choice("Trạng thái", RISK_STATES), "owner_id": reference("Người phụ trách"),
             "mitigation": string("Phương án xử lý", 10000), "note": NOTE, "progress": PROGRESS},
    "inherited_progress": {"project_id": reference("Dự án", True),
                           "source_id": reference("Mục tiêu hoặc rủi ro gốc", True), "progress": PROGRESS},
    "review": {"type": choice("Đối tượng", REVIEW_TYPES), "project_id": reference("Dự án", True),
               "person_id": reference("Nhân sự"), "date": day("Ngày đánh giá", True),
               "score": integer("Điểm", 1, 5), "note": string("Nhận xét", 10000, True)},
    "milestone": {"project_id": reference("Dự án", True), "name": TITLE,
                  "date": day("Ngày cột mốc", True), "note": NOTE},
    "workload_settings": dict.fromkeys(DEFAULT_WORKLOAD_SETTINGS, WORKLOAD_VALUE),
}


def normalize(kind, data):
    if not isinstance(kind, str) or kind not in FIELDS:
        raise DomainError("Loại bản ghi không hợp lệ.")
    fields = FIELDS[kind]
    if not isinstance(data, dict) or data.keys() != fields.keys():
        raise DomainError(f"Thiếu hoặc thừa trường dữ liệu của {KINDS[kind].lower()}.")
    normalized = {key: validate(data[key]) for key, validate in fields.items()}
    if kind == "assignment" and normalized["end"] and normalized["end"] <= normalized["start"]:
        raise DomainError("Ngày kết thúc phân công phải sau ngày bắt đầu.")
    if kind == "review" and (normalized["type"] == "person") != bool(normalized["person_id"]):
        raise DomainError("Đối tượng đánh giá và nhân sự được chọn chưa khớp.")
    if kind == "workload_settings":
        for keys, label in [(WORKLOAD_POINTS.values(), "Điểm dự án"),
                            (WORKLOAD_THRESHOLDS.values(), "Ngưỡng độ bận nhân sự")]:
            values = [normalized[key] for key in keys]
            if sorted(set(values)) != values:
                raise DomainError(f"{label} phải tăng dần qua từng mức.")
    return normalized


def active_on(assignment, when):
    return assignment["start"] <= when and (assignment["end"] is None or when < assignment["end"])


def portfolio_stats(records, when):
    projects = {row["id"]: row for row in records if row["kind"] == "project" and not row["deleted"]}
    leaves = projects.keys() - {row["data"]["parent_id"] for row in projects.values()}
    open_leaves = {key for key in leaves if projects[key]["data"]["status"] not in INACTIVE_PROJECT_STATES}
    settings = next((row for row in records if row["kind"] == "workload_settings" and not row["deleted"]), None)
    values = settings["data"] if settings else DEFAULT_WORKLOAD_SETTINGS
    points = {level: values[key] for level, key in WORKLOAD_POINTS.items()}
    branch_scores = defaultdict(int)
    for key in open_leaves:
        score = points[effective_project_load(projects[key]["data"])]
        for parent in ancestors(key, projects):
            branch_scores[parent] += score
    branch_workloads = {}
    for key in projects.keys() - leaves:
        score = branch_scores[key]
        level = next((level for level in reversed(points) if score >= points[level]), None)
        branch_workloads[key] = {"score": score, "level": level}

    participating = defaultdict(dict)
    for row in records:
        if row["kind"] != "assignment" or row["deleted"]:
            continue
        data = row["data"]
        key = data["project_id"]
        if key in open_leaves and active_on(data, when):
            person_projects = participating[data["person_id"]]
            load = effective_project_load(projects[key]["data"], data["role"])
            person_projects[key] = max(person_projects.get(key, 0), points[load])

    people = {}
    for row in records:
        if row["kind"] != "person" or row["deleted"]:
            continue
        person_projects = participating[row["id"]]
        score = sum(person_projects.values())
        label = next((label for label, key in reversed(WORKLOAD_THRESHOLDS.items()) if score >= values[key]), "Thấp")
        people[row["id"]] = {"projects": sorted(person_projects), "score": score, "label": label}
    return {"leaf_projects": sorted(leaves), "people": people, "branch_workloads": branch_workloads, "workload_settings": {
        "id": settings["id"] if settings else None, "current": values, "defaults": DEFAULT_WORKLOAD_SETTINGS,
    }}


def check_records(records):
    active = {key: row for key, row in records.items() if not row["deleted"]}

    def require(identifier, kind):
        if identifier and (identifier not in active or active[identifier]["kind"] != kind):
            raise DomainError(f"{KINDS[kind]} liên quan không còn khả dụng. "
                              "Hãy xử lý các bản ghi đang tham chiếu trước.")

    parents = {}
    assignments = {}
    overrides = set()
    has_workload_settings = False
    for key, row in active.items():
        kind, data = row["kind"], row["data"]
        if kind == "project":
            require(data["parent_id"], "project")
            parents[key] = data["parent_id"]
        else:
            require(data.get("project_id"), "project")
        require(data.get("person_id"), "person")
        require(data.get("owner_id"), "person")
        if kind == "assignment":
            identity = (data["person_id"], data["project_id"], data["role"])
            assignments.setdefault(identity, []).append(data)
        elif kind == "inherited_progress":
            origin = records.get(data["source_id"])
            key = (data["project_id"], data["source_id"])
            if not origin or origin["kind"] not in {"goal", "risk"} or key in overrides:
                raise DomainError("Tiến độ kế thừa trùng hoặc thiếu bản ghi gốc.")
            overrides.add(key)
        elif kind == "workload_settings":
            if has_workload_settings:
                raise DomainError("Không gian làm việc chỉ có một công thức độ bận.", 409)
            has_workload_settings = True

    checked = set()
    for key in parents:
        lineage = set()
        while key is not None and key not in checked:
            if key in lineage:
                raise DomainError("Dự án cha tạo vòng lặp trong cây dự án.")
            lineage.add(key)
            key = parents[key]
        checked.update(lineage)

    for (_, _, role), periods in assignments.items():
        periods.sort(key=lambda data: data["start"])
        for first, second in zip(periods, periods[1:]):
            if first["end"] is None or second["start"] < first["end"]:
                raise DomainError(f"Phân công trùng thời gian với vai trò {ROLES[role]} của nhân sự này trong dự án.")


def label(row):
    if row is None:
        return ""
    data = row["data"]
    return data.get("name") or ROLES.get(data.get("role")) or REVIEW_TYPES.get(data.get("type")) or ""


def descendants(project_ids, records):
    children = {}
    for row in records:
        if row["kind"] == "project" and not row["deleted"]:
            children.setdefault(row["data"]["parent_id"], []).append(row["id"])
    found = set(project_ids)
    stack = list(found)
    while stack:
        for child in children.get(stack.pop(), []):
            if child not in found:
                found.add(child)
                stack.append(child)
    return found


def ancestors(project_id, projects):
    parent = projects[project_id]["data"]["parent_id"]
    while parent is not None:
        yield parent
        parent = projects[parent]["data"]["parent_id"]


def inherited_items(records):
    projects = {}
    sources = defaultdict(list)
    overrides = {}
    for row in records:
        if row["deleted"]:
            continue
        kind, data = row["kind"], row["data"]
        if kind == "project":
            projects[row["id"]] = row
        elif kind in {"goal", "risk"}:
            sources[data["project_id"]].append(row)
        elif kind == "inherited_progress":
            overrides[(data["project_id"], data["source_id"])] = row
    for key in projects:
        for parent in ancestors(key, projects):
            for source in sources[parent]:
                origin = source["id"]
                override = overrides.get((key, origin))
                progress = override["data"]["progress"] if override else 0
                data = {**source["data"], "project_id": key, "progress": progress}
                if source["kind"] == "risk":
                    data["status"] = "resolved" if progress == 100 else "mitigating" if progress else "open"
                yield {**source, "id": f"{key}:{origin}", "data": data, "source_id": origin,
                       "source_project_id": parent, "override_id": override["id"] if override else None}
