"""Optional sample data for an isolated trial workspace."""
from datetime import date, timedelta

from .domain import today


def seed(store):
    if store.view()["records"]:
        return

    def day(offset):
        return (date.fromisoformat(today()) + timedelta(days=offset)).isoformat()

    revision = store.view()["revision"]

    def add(kind, **data):
        nonlocal revision
        result = store.save({"kind": kind, "data": data, "revision": revision})
        revision = result["revision"]
        return result["record"]["id"]

    def project(name, purpose, status, parent_id=None, note="", load=None):
        return add("project", name=name, purpose=purpose, status=status, parent_id=parent_id, note=note,
                   progress=55 if status == "active" else 0, load=load)

    core = project("Nền tảng thanh toán", "Chuẩn hóa xử lý giao dịch và đối soát tự động.", "active",
                note="Ưu tiên ổn định luồng giao dịch trước đợt mở rộng đối tác.")
    gateway = project("Cổng tích hợp đối tác", "Xây dựng API và quy trình onboarding đối tác.", "active", core)
    project("Bộ kiểm thử hợp đồng API", "Kiểm soát tương thích giữa API và đối tác.", "planned", gateway)
    internal = project("Cổng vận hành nội bộ", "Tập trung quy trình hỗ trợ và giám sát dịch vụ.", "active", load=2)
    data = project("Kho dữ liệu phân tích", "Tạo dữ liệu chuẩn để đối chiếu các chỉ số kinh doanh.", "stopped")
    project("Chuẩn hóa SSO", "Thống nhất đăng nhập và phân quyền các hệ thống nội bộ.", "server_removed")

    ids = [add("person", name=name, email="", note="") for name in [
        "Nguyễn Minh Anh", "Trần Quốc Huy", "Lê Thu Hà", "Phạm Anh Tuấn", "Đỗ Ngọc Linh", "Vũ Hoàng Nam",
    ]]
    for person, target, role in zip(ids, [core, gateway, core, internal, internal, data],
                                    ["backend", "backend", "tester", "frontend", "manager", "si"]):
        add("assignment", person_id=person, project_id=target, role=role, start=day(-26), end=None, note="")
    for target, name, kind, progress, offset in [
        (core, "Tự động đối soát theo ngày", "delivery", 80, 12),
        (core, "Chuẩn hóa nhật ký giao dịch", "technical", 64, 19),
        (gateway, "Hoàn tất luồng cấp khóa API", "technical", 60, 9),
        (internal, "Triển khai luồng duyệt yêu cầu", "delivery", 48, 21),
        (data, "Đối chiếu dữ liệu từ nguồn cũ", "technical", 25, -3),
    ]:
        add("goal", project_id=target, name=name, type=kind, progress=progress, due=day(offset), note="")
    add("review", type="project", project_id=core, person_id=None, date=day(-3), score=4,
        note="Các luồng giao dịch chính đã ổn định. Theo dõi thêm khi tăng tải.")
    add("review", type="person", project_id=core, person_id=ids[0], date=day(-3), score=5,
        note="Chủ động điều phối rà soát chất lượng dịch vụ.")
    add("risk", project_id=gateway, name="Giới hạn lưu lượng từ đối tác", likelihood=4, impact=4,
        status="mitigating", owner_id=ids[1], mitigation="Thử nghiệm hạn mức và thêm hàng đợi.", note="", progress=45)
    add("risk", project_id=internal, name="Chậm đồng bộ quyền truy cập", likelihood=3, impact=5,
        status="open", owner_id=ids[4], mitigation="Chốt lịch rà soát nhóm quyền với vận hành.", note="", progress=0)
    add("milestone", project_id=core, name="Chạy thử đối soát trên môi trường kiểm thử", date=day(6), note="")
    add("milestone", project_id=gateway, name="Kiểm thử tích hợp với đối tác đầu tiên", date=day(11), note="")
