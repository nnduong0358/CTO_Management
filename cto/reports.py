"""Generate a multi-sheet XLSX with inline strings and no runtime dependencies."""
import io
import re
from collections import defaultdict
from xml.etree import ElementTree as XML
from zipfile import ZIP_DEFLATED, ZipFile

from . import domain as d

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
DOC_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT = "http://schemas.openxmlformats.org/package/2006/content-types"
INVALID_XML = re.compile(r"[^\u0009\u000a\u000d\u0020-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")

STYLES = f"""<styleSheet xmlns="{MAIN}">
  <fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>
  <font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts>
  <fills count="3"><fill><patternFill patternType="none"/></fill>
  <fill><patternFill patternType="gray125"/></fill>
  <fill><patternFill patternType="solid"><fgColor rgb="FF28398E"/><bgColor indexed="64"/></patternFill></fill></fills>
  <borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
  <xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>
  <xf numFmtId="9" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>
  <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""


def column(number):
    result = ""
    while number:
        number, letter = divmod(number - 1, 26)
        result = chr(65 + letter) + result
    return result


def xml(element):
    return XML.tostring(element, encoding="utf-8", xml_declaration=True)


def sheet(rows, percent=()):
    root = XML.Element("worksheet", xmlns=MAIN)
    views = XML.SubElement(root, "sheetViews")
    view = XML.SubElement(views, "sheetView", workbookViewId="0")
    XML.SubElement(view, "pane", ySplit="1", topLeftCell="A2", activePane="bottomLeft", state="frozen")
    cols = XML.SubElement(root, "cols")
    for index, values in enumerate(zip(*rows), 1):
        width = min(55, max(14, max(len(str(value or "").split("\n")[0]) for value in values) + 3))
        XML.SubElement(cols, "col", min=str(index), max=str(index), width=str(width), customWidth="1")
    data = XML.SubElement(root, "sheetData")
    for index, values in enumerate(rows, 1):
        row = XML.SubElement(data, "row", r=str(index))
        for position, value in enumerate(values, 1):
            if value is None:
                continue
            attributes = {"r": f"{column(position)}{index}"}
            if index == 1:
                attributes["s"] = "1"
            if isinstance(value, (int, float)):
                if position in percent:
                    attributes["s"] = "2"
                cell = XML.SubElement(row, "c", attributes)
                XML.SubElement(cell, "v").text = str(value)
            else:
                cell = XML.SubElement(row, "c", {**attributes, "t": "inlineStr"})
                inline = XML.SubElement(cell, "is")
                XML.SubElement(inline, "t", {"xml:space": "preserve"}).text = INVALID_XML.sub("", str(value))[:32767]
    XML.SubElement(root, "autoFilter", ref=f"A1:{column(len(rows[0]))}{len(rows)}")
    return xml(root)


def build_workbook(sheets):
    workbook = XML.Element("workbook", {"xmlns": MAIN, "xmlns:r": DOC_REL})
    workbook_sheets = XML.SubElement(workbook, "sheets")
    relationships = XML.Element("Relationships", xmlns=PKG_REL)
    content = XML.Element("Types", xmlns=CONTENT)
    for extension, mime in [("rels", "application/vnd.openxmlformats-package.relationships+xml"),
                            ("xml", "application/xml")]:
        XML.SubElement(content, "Default", Extension=extension, ContentType=mime)
    type_base = "application/vnd.openxmlformats-officedocument.spreadsheetml."
    XML.SubElement(content, "Override", PartName="/xl/workbook.xml", ContentType=type_base + "sheet.main+xml")
    XML.SubElement(content, "Override", PartName="/xl/styles.xml", ContentType=type_base + "styles+xml")
    XML.SubElement(relationships, "Relationship", Id="rIdStyles", Type=DOC_REL + "/styles", Target="styles.xml")
    root = XML.Element("Relationships", xmlns=PKG_REL)
    XML.SubElement(root, "Relationship", Id="rId1", Type=DOC_REL + "/officeDocument", Target="xl/workbook.xml")
    output = io.BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for index, (name, rows, percents) in enumerate(sheets, 1):
            identifier = f"rId{index}"
            target = f"worksheets/sheet{index}.xml"
            XML.SubElement(workbook_sheets, "sheet", name=name, sheetId=str(index), attrib={"r:id": identifier})
            XML.SubElement(relationships, "Relationship", Id=identifier, Type=DOC_REL + "/worksheet", Target=target)
            XML.SubElement(content, "Override", PartName=f"/xl/{target}", ContentType=type_base + "worksheet+xml")
            archive.writestr(f"xl/{target}", sheet(rows, percents))
        archive.writestr("[Content_Types].xml", xml(content))
        archive.writestr("_rels/.rels", xml(root))
        archive.writestr("xl/workbook.xml", xml(workbook))
        archive.writestr("xl/_rels/workbook.xml.rels", xml(relationships))
        archive.writestr("xl/styles.xml", STYLES)
    return output.getvalue()


def report(view, scope, requested, include_children, person_id=None):
    records = {row["id"]: row for row in view["records"] if not row["deleted"]}
    groups = defaultdict(list)
    by_project = defaultdict(lambda: defaultdict(list))
    for row in records.values():
        groups[row["kind"]].append(row)
        if row["data"].get("project_id"):
            by_project[row["data"]["project_id"]][row["kind"]].append(row)
    for row in view["inherited"]:
        by_project[row["data"]["project_id"]][row["kind"]].append(row)

    def name(identifier):
        return d.label(records.get(identifier))

    def path(identifier):
        parts = []
        while identifier:
            row = records[identifier]
            parts.append(row["data"]["name"])
            identifier = row["data"]["parent_id"]
        return " / ".join(reversed(parts))

    keys = {row["id"] for row in groups["project"]}
    if scope == "projects":
        if not requested or not set(requested) <= keys:
            raise d.DomainError("Hãy chọn ít nhất một dự án hợp lệ.")
        keys = d.descendants(requested, records.values()) if include_children else set(requested)
    if person_id and (scope != "people" or person_id not in {row["id"] for row in groups["person"]}):
        raise d.DomainError("Nhân sự được chọn không hợp lệ.")
    when = view["today"]
    stats = view["portfolio"]
    leaves = set(stats["leaf_projects"])
    projects = sorted(keys, key=lambda key: path(key).casefold())
    display_paths = {key: path(key) for key in {row["id"] for row in groups["project"]}}
    sheets = []
    if scope != "people":
        rows = [["Dự án", "Dự án cha", "Thông tin", "Ghi chú", "Trạng thái", "Tiến độ",
                 "Nhân sự hiện tại", "Mục tiêu quá hạn", "Rủi ro ≥ 15", "Đánh giá mới nhất (1–5)", "Ngày đánh giá",
                 "Link GitLab", "Độ bận dự án", "Deadline", "Nội dung Deadline",
                 "Độ bận theo vai trò", "Điểm độ bận tổng hợp"]]
        for key in projects:
            data = records[key]["data"]
            related = by_project[key]
            goals = related["goal"]
            leaf = key in leaves
            branch = stats["branch_workloads"].get(key)
            load = d.effective_project_load(data) if leaf else branch["level"]
            role_loads = ", ".join(f"{label} · {d.PROJECT_LOADS[data['role_loads'][role]]}"
                                   for role, label in d.ROLES.items() if role in data["role_loads"]) if leaf else None
            scheduled = data["status"] in d.SCHEDULED_PROJECT_STATES
            progress = data["progress"] / 100 if scheduled else None
            reviews = [r["data"] for r in related["review"] if r["data"]["type"] == "project"]
            latest = max(reversed(reviews), key=lambda item: item["date"], default={})
            metrics = [
                len({a["data"]["person_id"] for a in related["assignment"] if d.active_on(a["data"], when)}),
                sum(bool(g["data"]["due"] and g["data"]["due"] < when and g["data"]["progress"] < 100) for g in goals),
                sum(r["data"]["status"] != "resolved" and r["data"]["progress"] < 100
                    and r["data"]["impact"] * r["data"]["likelihood"] >= 15 for r in related["risk"]),
            ] if leaf else [None, None, None]
            rows.append([display_paths[key], name(data["parent_id"]), data["purpose"], data["note"],
                         d.PROJECT_STATES[data["status"]], progress,
                         *metrics, latest.get("score") if leaf else None, latest.get("date") if leaf else None,
                         data["gitlab_url"], d.PROJECT_LOADS.get(load),
                         data["deadline"] if scheduled else None, data["deadline_note"] if scheduled else None,
                         role_loads, branch["score"] if branch else None])
        sheets.append(("Dự án", rows, (6,)))
        details = [
            ("goal", "Mục tiêu", ["Mục tiêu", "Loại", "Tiến độ", "Hạn", "Ghi chú"],
             lambda x: [x["name"], d.GOAL_TYPES[x["type"]], x["progress"] / 100, x["due"], x["note"]], (4,)),
            ("risk", "Rủi ro", ["Rủi ro", "Khả năng", "Ảnh hưởng", "Điểm", "Trạng thái", "Tiến độ", "Phụ trách", "Phương án", "Ghi chú"],
             lambda x: [x["name"], x["likelihood"], x["impact"], x["likelihood"] * x["impact"],
                        d.RISK_STATES[x["status"]], x["progress"] / 100, name(x["owner_id"]), x["mitigation"], x["note"]], (7,)),
            ("milestone", "Cột mốc", ["Cột mốc", "Ngày", "Ghi chú"],
             lambda x: [x["name"], x["date"], x["note"]], ()),
        ]
        for kind, title, fields, extract, percent in details:
            source_column = kind in {"goal", "risk"}
            rows = [["Dự án", *fields] + (["Kế thừa từ"] if source_column else [])]
            for key in projects:
                for row in by_project[key][kind]:
                    values = [display_paths[key], *extract(row["data"])]
                    if source_column:
                        values.append(display_paths.get(row.get("source_project_id")))
                    rows.append(values)
            sheets.append((title, rows, percent))

    people = {row["id"] for row in groups["person"]} if not person_id else {person_id}
    assignments = [a["data"] for a in groups["assignment"] if a["data"]["project_id"] in keys and a["data"]["person_id"] in people]
    reviews = [r["data"] for r in groups["review"] if r["data"]["project_id"] in keys and (
        (r["data"]["type"] == "project" and scope != "people") or r["data"]["person_id"] in people)]
    if scope in {"people", "all"}:
        roster = [["Nhân sự", "Email", "Dự án hiện tại", "Đánh giá mới nhất (1–5)", "Ngày đánh giá", "Ghi chú",
                   "Số dự án đang tham gia", "Điểm độ bận", "Độ bận"]]
        for key in sorted(people, key=lambda item: name(item).casefold()):
            load = stats["people"][key]
            current = sorted(display_paths[project] for project in load["projects"])
            latest = max((r for r in reversed(reviews) if r["person_id"] == key), key=lambda item: item["date"], default={})
            data = records[key]["data"]
            roster.append([data["name"], data["email"], ", ".join(current), latest.get("score"), latest.get("date"), data["note"],
                           len(current), load["score"], load["label"]])
        sheets.append(("Nhân sự", roster, ()))
    assignment_rows = [["Dự án", "Nhân sự", "Vai trò", "Bắt đầu", "Kết thúc", "Hiệu lực", "Ghi chú"]]
    assignment_rows.extend([display_paths[a["project_id"]], name(a["person_id"]), d.ROLES[a["role"]], a["start"],
                            a["end"], ("Hiện tại" if d.active_on(a, when) else ("Sắp tới" if a["start"] > when else "Đã kết thúc")),
                            a["note"]] for a in sorted(assignments, key=lambda item: item["start"], reverse=True))
    review_rows = [["Dự án", "Đối tượng", "Nhân sự", "Ngày", "Điểm (1–5)", "Nhận xét"]]
    review_rows.extend([display_paths[r["project_id"]], d.REVIEW_TYPES[r["type"]], name(r["person_id"]), r["date"],
                        r["score"], r["note"]] for r in sorted(reviews, key=lambda item: item["date"], reverse=True))
    sheets.extend([("Phân công", assignment_rows, ()), ("Đánh giá", review_rows, ())])
    return build_workbook(sheets)
