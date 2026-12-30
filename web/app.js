"use strict";

const $ = (selector, root = document) => root.querySelector(selector);
const content = $("#content");
const dialog = $("#dialog");
const dialogForm = $("#dialog-form");
const discardDialog = $("#discard-dialog");
const previewDialog = $("#project-preview");
const previewTooltip = $("#project-preview-tooltip");
const labels = {
  project: "Dự án", person: "Nhân sự", goal: "Mục tiêu", assignment: "Phân công",
  risk: "Rủi ro", review: "Đánh giá", milestone: "Cột mốc", inherited_progress: "Tiến độ kế thừa",
  workload_settings: "Công thức độ bận",
};
const states = {
  planned: "Lên kế hoạch", active: "Đang thực hiện",
  stg_delivered: "Đã giao STG", live_delivered: "Đã giao Live",
  awaiting_operation: "Đã làm xong, đợi vận hành", unofficial_operation: "Đang vận hành nhưng chưa chính thức",
  operating: "Đang vận hành",
  rejected_operating: "Đã bị Reject nhưng vẫn vận hành",
  stopped: "Tắt server, ngưng vận hành", server_removed: "Đã backup và xóa server",
};
const inactiveProjectStates = new Set(["stopped", "server_removed"]);
const projectStages = Object.keys(states);
const scheduledProjectStates = new Set(projectStages.slice(0, projectStages.indexOf("operating")));
const projectLoads = { 1: "Thấp", 2: "Trung", 3: "Cao", 4: "Rất cao" };
const defaultProjectLoad = 1;
const workloadTones = { "Thấp": "success", "Trung": "info", "Cao": "warn", "Rất cao": "high", "Quá tải": "high" };
const workloadPointLabels = { low_points: "Thấp", medium_points: "Trung", high_points: "Cao", very_high_points: "Rất cao" };
const workloadThresholdFields = ["medium_from", "high_from", "overload_from"];
const roles = { backend: "Dev Backend", frontend: "Dev Frontend", tester: "Tester", si: "SI", manager: "Manager", other: "Khác" };
const goalTypes = { delivery: "Mục tiêu dự án", technical: "Mục tiêu kỹ thuật" };
const riskStates = { open: "Đang theo dõi", mitigating: "Đang xử lý", resolved: "Đã xử lý" };
const reviewTypes = { project: "Dự án", person: "Nhân sự" };
const actionNames = { create: "Thêm", update: "Chỉnh sửa", delete: "Xóa mềm", close: "Đóng", reopen: "Mở lại", transfer: "Điều chuyển", undo: "Hoàn tác" };
const fieldNames = {
  name: "Tên", status: "Trạng thái", note: "Ghi chú / nhận xét", purpose: "Thông tin",
  parent_id: "Dự án cha", project_id: "Dự án", person_id: "Nhân sự", owner_id: "Phụ trách",
  role: "Vai trò", start: "Bắt đầu", end: "Kết thúc", progress: "Tiến độ", due: "Hạn",
  type: "Loại", date: "Ngày", score: "Điểm", likelihood: "Khả năng", impact: "Ảnh hưởng",
  mitigation: "Phương án xử lý", email: "Email", phone: "Số điện thoại", address: "Địa chỉ", load: "Độ bận dự án",
  role_loads: "Độ bận theo vai trò",
  source_id: "Mục gốc", gitlab_url: "Link GitLab", pinned: "Ghim dự án",
  deadline: "Deadline", deadline_note: "Nội dung Deadline",
  low_points: "Điểm dự án mức Thấp", medium_points: "Điểm dự án mức Trung",
  high_points: "Điểm dự án mức Cao", very_high_points: "Điểm dự án mức Rất cao",
  medium_from: "Ngưỡng Trung", high_from: "Ngưỡng Cao", overload_from: "Ngưỡng Quá tải",
};
const titles = { home: "Tổng quan", projects: "Dự án", people: "Nhân sự", log: "Log",
  reports: "Báo cáo Excel", backup: "Sao lưu & dữ liệu" };
const tabs = { overview: "Tổng quan", goals: "Mục tiêu", team: "Nhân sự", risks: "Rủi ro",
  reviews: "Đánh giá", timeline: "Dòng thời gian", log: "Log" };
const projectFilter = { query: "", status: "open" };
const expandedProjects = new Set();
const historyFilter = { project: "", action: "", period: "important" };
let state;
let byId = new Map();
let grouped = {};
let byProject = new Map();
let glance = new Map();
let leafProjects = new Set();
let descendantLeaves = new Map();
let dialogAction;
let dialogInitialFields;
let afterDiscard;
let toastTimer;
let backupSettings;
let backupLoading = false;
let draggedProjectId = null;
let projectDropTarget = null;
const projectNoteObserver = new ResizeObserver((entries) => entries.forEach(({ target }) => syncProjectNote(target)));
let previewTrigger = null;
let previewHideTimer;

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
}
const dateLabel = (day) => day ? new Intl.DateTimeFormat("vi-VN", { dateStyle: "medium", timeZone: "UTC" }).format(new Date(`${day}T00:00:00Z`)) : "—";
const dayNumber = (day) => Date.parse(`${day}T00:00:00Z`) / 86400000;
const timeLabel = (timestamp) => new Date(timestamp).toLocaleString("vi-VN", { dateStyle: "short", timeStyle: "short" });
const text = (value) => esc(value || "—");
const name = (id) => byId.get(id)?.data.name || "—";
const personLink = (id) => `<a href="#/people/${esc(id)}">${esc(name(id))}</a>`;
const projectLink = (id, tab = "") => `<a href="#/projects/${esc(id)}${tab ? "/" + tab : ""}">${esc(name(id))}</a>`;
const sorted = (rows) => [...rows].sort((a, b) => a.data.name.localeCompare(b.data.name, "vi"));
const dateSorted = (rows) => [...rows].reverse().sort((a, b) => (b.data.date || b.data.start).localeCompare(a.data.date || a.data.start));
const relevant = (id, kind) => byProject.get(id)?.get(kind) || [];
const isCurrent = (a) => a.start <= state.today && (!a.end || state.today < a.end);
const isLate = (g) => g.due && g.due < state.today && g.progress < 100;
const severity = (r) => r.impact * r.likelihood;
const isHigh = (r) => r.status !== "resolved" && r.progress < 100 && severity(r) >= 15;
const badge = (value, tone = "") => `<span class="pill ${tone}">${esc(value)}</span>`;
const countLabel = (number) => `Số lượng · ${number}`;
const statusBadge = (status) => badge(states[status], status);
const projectDeadline = (row) => scheduledProjectStates.has(row.data.status) ? row.data.deadline : null;

function deadlineBadge(day) {
  if (!day) return badge("Chưa đặt deadline");
  const left = dayNumber(day) - dayNumber(state.today);
  const tone = left < 0 ? "high" : left <= 3 ? "deadline-urgent" : left <= 7 ? "warn" : "";
  const remaining = left < 0 ? "Quá hạn" : left === 0 ? "Hôm nay" : `Còn ${left} ngày`;
  return badge(`${dateLabel(day)} · ${remaining}`, tone);
}

function projectOrder(a, b) {
  if (a.data.pinned !== b.data.pinned) return a.data.pinned ? -1 : 1;
  const first = projectDeadline(a);
  const second = projectDeadline(b);
  if (first && second) return first.localeCompare(second);
  if (first) return -1;
  if (second) return 1;
  return Number(scheduledProjectStates.has(b.data.status)) - Number(scheduledProjectStates.has(a.data.status));
}
const button = (caption, command, args = {}, style = "secondary") => {
  const attributes = Object.entries(args).map(([key, value]) => ` data-${key}="${esc(value)}"`).join("");
  return `<button type="button" class="button ${style}" data-command="${command}"${attributes}>${esc(caption)}</button>`;
};
const panel = (title, body, actions = "", subtitle = "") => `<section class="panel">
  <div class="panel-head"><div><h2>${esc(title)}</h2>${subtitle ? `<p>${esc(subtitle)}</p>` : ""}</div>${actions}</div>
  ${body}</section>`;
const empty = (caption, info = "", action = "") => `<div class="empty"><p class="empty-title">${esc(caption)}</p>
  ${info ? `<p>${esc(info)}</p>` : ""}${action}</div>`;
const section = (html) => `<div class="panel-body">${html}</div>`;
const list = (rows) => `<ul class="list">${rows.join("")}</ul>`;
const listRow = (body, actions = "", done = false) => `<li class="list-row${done ? " completed" : ""}"><div class="stack">${body}</div>${actions ? `<div class="actions">${actions}</div>` : ""}</li>`;
const progress = (value) => value === null ? "" :
  `<span class="progress"><progress max="100" value="${value}" aria-label="Tiến độ"></progress><strong>${value}%</strong>
    ${value === 100 ? badge("DONE", "done") : ""}</span>`;
const restartMessage = "Phiên bản giao diện và máy chủ không khớp. Hãy cập nhật ứng dụng rồi tải lại trang.";

async function api(path, data, download = false) {
  const headers = { "X-CTO-Workspace": "1" };
  const options = { headers };
  if (data !== undefined) {
    options.method = "POST";
    options.body = JSON.stringify(data);
    headers["Content-Type"] = "application/json";
  }
  const response = await fetch(`/api/${path}`, options);
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw new Error(problem.error || "Không thể hoàn tất thao tác.");
  }
  return download ? response : response.json();
}

async function refresh() {
  const snapshot = await api("state");
  if (snapshot.schema_version !== 10) throw new Error(restartMessage);
  state = snapshot;
  leafProjects = new Set(snapshot.portfolio.leaf_projects);
  byId = new Map(state.records.map((row) => [row.id, row]));
  grouped = Object.fromEntries(Object.keys(labels).map((kind) => [kind, []]));
  byProject = new Map();
  glance = new Map();
  descendantLeaves = new Map();
  for (const row of [...state.records, ...state.inherited]) {
    if (row.deleted) continue;
    grouped[row.kind].push(row);
    const project = row.data.project_id;
    if (!project) continue;
    if (!byProject.has(project)) byProject.set(project, new Map());
    const group = byProject.get(project);
    if (!group.has(row.kind)) group.set(row.kind, []);
    group.get(row.kind).push(row);
  }
  for (const row of grouped.project) {
    if (leafProjects.has(row.id)) {
      for (const ancestor of lineage(row.data.parent_id)) {
        if (!descendantLeaves.has(ancestor.id)) descendantLeaves.set(ancestor.id, []);
        descendantLeaves.get(ancestor.id).push(row);
      }
    }
    glance.set(row.id, {
      progress: scheduledProjectStates.has(row.data.status) ? row.data.progress : null,
      personCount: new Set(relevant(row.id, "assignment").filter((a) => isCurrent(a.data)).map((a) => a.data.person_id)).size,
      riskCount: relevant(row.id, "risk").filter((r) => isHigh(r.data)).length,
    });
  }
}

function heading(title, description, actions = "", hero = false, titleLink = "") {
  const titleMarkup = titleLink ? `<div class="project-title"><h1>${esc(title)}</h1>${titleLink}</div>` : `<h1>${esc(title)}</h1>`;
  return `<div class="page-title${hero ? " hero" : ""}"><div>${titleMarkup}
    ${description ? `<p class="record-text">${esc(description)}</p>` : ""}</div>
    ${actions ? `<div class="title-actions">${actions}</div>` : ""}</div>`;
}

function lineage(id) {
  const rows = [];
  while (id) {
    const row = byId.get(id);
    if (!row) break;
    rows.unshift(row);
    id = row.data.parent_id;
  }
  return rows;
}

function gitlabLink({ gitlab_url }) {
  return gitlab_url ? `<a class="gitlab-link" href="${esc(gitlab_url)}" target="_blank" rel="noopener noreferrer"
    aria-label="Mở GitLab trong tab mới" title="Mở GitLab trong tab mới"><span aria-hidden="true">↗</span></a>` : "";
}

function branchLabel(project, expanded) {
  return `${expanded ? "Thu gọn" : "Mở rộng"} dự án con của ${project}`;
}

function projectControls(row, manage) {
  return `<div class="tree-actions">
    <button type="button" class="project-action document-action" data-command="preview-project" data-id="${row.id}"
      aria-label="Xem nhanh ${esc(row.data.name)}"><span class="nav-symbol report" aria-hidden="true"></span></button>
    ${manage ? `<button type="button" class="project-action star-action" data-command="pin-project" data-id="${row.id}"
      aria-label="Ghim ${esc(row.data.name)}" aria-pressed="${row.data.pinned}" title="${row.data.pinned ? "Bỏ ghim" : "Ghim dự án"}"
      ><span aria-hidden="true">${row.data.pinned ? "★" : "☆"}</span></button>
    <button type="button" class="button secondary compact tree-quick-edit" data-command="quick-edit-project"
      data-id="${row.id}" aria-label="Sửa ${esc(row.data.name)}">Sửa</button>` : ""}
    </div>`;
}

function projectWorkloadText(row) {
  if (leafProjects.has(row.id)) return `Độ bận · ${projectLoads[row.data.load ?? defaultProjectLoad]}`;
  const { level, score } = state.portfolio.branch_workloads[row.id];
  return level === null ? "Không có dự án con đang mở" : `Độ bận tổng hợp · ${projectLoads[level]} · ${score} điểm`;
}

function tree(rows, { root = null, match = () => true, maxDepth = Infinity, manage = false, readOnly = false } = {}) {
  const children = new Map();
  for (const row of sorted(rows).sort(projectOrder)) {
    const key = row.data.parent_id;
    if (!children.has(key)) children.set(key, []);
    children.get(key).push(row);
  }
  const visible = new Set();
  for (const row of rows) {
    if (!match(row)) continue;
    for (const parent of lineage(row.id).reverse()) {
      if (visible.has(parent.id)) break;
      visible.add(parent.id);
    }
  }
  const branch = (parent, depth, attributes = "") => {
    if (depth >= maxDepth) return "";
    const listItems = (children.get(parent) || []).filter((row) => visible.has(row.id));
    if (!listItems.length) return "";
    return `<ul${depth === 0 ? ' class="tree"' : attributes}>${listItems.map((row) => {
      const expanded = expandedProjects.has(row.id);
      const branchId = `project-children-${row.id}`;
      const subtree = branch(row.id, depth + 1, manage ? ` id="${branchId}"${expanded ? "" : " hidden"}` : "");
      const label = esc(branchLabel(row.data.name, expanded));
      const toggle = manage && subtree ? `<button type="button" class="branch-toggle" data-project-branch="${row.id}"
        data-project-name="${esc(row.data.name)}" aria-expanded="${expanded}" aria-controls="${branchId}" aria-label="${label}" title="${label}"></button>` : "";
      const count = children.get(row.id)?.length || 0;
      const { progress: percent } = glance.get(row.id);
      const drag = manage ? `<span class="project-drag-handle" draggable="true" data-project-drag="${row.id}"
        title="Kéo để đổi dự án cha" aria-hidden="true">⠿</span>` : "";
      return `<li>
      <div class="tree-row${readOnly ? "" : " tree-row-actions"}${percent === 100 ? " completed" : ""}"
        ${manage ? `data-project-row="${row.id}"` : ""}>
        <div class="tree-info">${toggle || '<span class="nav-symbol folder" aria-hidden="true"></span>'}<div>
          <div class="project-title">${drag}<a class="link-strong" href="#/projects/${row.id}" draggable="false">${esc(row.data.name)}</a>
            ${gitlabLink(row.data)}${count ? `<span class="tree-count">${count} mục con, ${descendantLeaves.get(row.id).length} dự án</span>` : ""}</div>
          ${(manage || depth === 0) && row.data.purpose ? `<span class="tree-subtitle record-text">${esc(row.data.purpose)}</span>` : ""}
          ${percent === null ? "" : `<div class="tree-deadline">${deadlineBadge(row.data.deadline)}
            ${row.data.deadline_note ? `<p class="record-text muted deadline-note">${esc(row.data.deadline_note)}</p>` : ""}</div>`}
        </div></div>
        <div>${statusBadge(row.data.status)}</div><div>${progress(percent)}
          <small class="muted project-load">${projectWorkloadText(row)}</small></div>
        ${readOnly ? "" : projectControls(row, manage)}
      </div>${subtree}</li>`;
    }).join("")}</ul>`;
  };
  const html = branch(root, 0);
  const rootDrop = manage && rows.some((row) => visible.has(row.id) && row.data.parent_id) ?
    '<div class="project-root-drop text-small" data-project-root-drop>Thả vào đây để đưa dự án lên cấp cao nhất</div>' : "";
  return html ? `<div class="tree-area">${rootDrop}${html}</div>` : empty("Không có dự án trong danh sách");
}

function metric(title, number, caption, symbol, color = "") {
  return `<article class="card metric"><div class="metric-top"><span class="metric-icon ${color}" aria-hidden="true">${symbol}</span>${title}</div>
    <strong>${number}</strong><small>${caption}</small></article>`;
}

function attention(title, rows, tab, tone, info) {
  return `<div class="attention"><div class="status-line"><span class="attention-label">${title}</span>${badge(rows.length, tone)}</div>
    ${rows.length ? `<ul class="attention-list">${rows.slice(0, 5).map((row) => `<li>
      <strong>${esc(row.data.name)}</strong><span>${projectLink(row.data.project_id, tab)}</span></li>`).join("")}</ul>`
      : `<span class="muted text-small">${info}</span>`}</div>`;
}

function projectCountsByStatus(projects = grouped.project) {
  const counts = Object.fromEntries(Object.keys(states).map((status) => [status, 0]));
  for (const { id, data } of projects) {
    if (leafProjects.has(id)) counts[data.status]++;
  }
  return counts;
}

function statusCounts(counts) {
  return `<dl class="project-status-counts" aria-label="Số dự án theo trạng thái">${Object.entries(counts).map(([status, count]) =>
    `<div><dt>${statusBadge(status)}</dt><dd>${count}</dd></div>`).join("")}</dl>`;
}

function dashboard() {
  const open = grouped.project.filter((row) => leafProjects.has(row.id) && !inactiveProjectStates.has(row.data.status));
  const openIds = new Set(open.map((row) => row.id));
  const late = grouped.goal.filter((row) => openIds.has(row.data.project_id) && isLate(row.data))
    .sort((a, b) => a.data.due.localeCompare(b.data.due));
  const risks = grouped.risk.filter((row) => openIds.has(row.data.project_id) && isHigh(row.data))
    .sort((a, b) => severity(b.data) - severity(a.data));
  const counts = projectCountsByStatus();
  const assigned = Object.keys(state.portfolio.people).length;
  const projectBody = open.length ? tree(grouped.project, { match: (row) => openIds.has(row.id), maxDepth: 3 }) :
    empty("Chưa có dự án đang mở", "Thêm dự án để theo dõi mục tiêu, tiến độ và nhân sự.",
      button("+ Dự án mới", "edit", { kind: "project" }));
  return heading("Tổng quan điều hành", "Theo dõi dự án, nhân sự và rủi ro kỹ thuật trong một không gian.", button("+ Dự án mới", "edit", { kind: "project" }, "primary"), true) +
    `<div class="metrics">
      ${metric("Dự án đang mở", open.length, `${counts.active} đang thực hiện`, "▤")}
      ${metric("Nhân sự đang tham gia", assigned, `${grouped.person.length} trong danh bạ`, "♙", "green")}
      ${metric("Mục tiêu quá hạn", late.length, "Thuộc dự án đang mở", "◷", "orange")}
      ${metric("Rủi ro cao", risks.length, "Điểm ≥ 15 · chưa xử lý xong", "!", "red")}
    </div>
    <div class="dashboard-grid"><div>
      ${panel("Danh mục dự án", projectBody, '<a class="link-strong text-small" href="#/projects">Tất cả dự án</a>')}
      ${panel("Thay đổi gần đây", timeline(state.events.filter(importantEvent).slice(-3), false), '<a class="link-strong text-small" href="#/log">Mở Log</a>')}
    </div><div>
      ${panel("Dự án theo trạng thái", statusCounts(counts))}
      ${panel("Cần theo dõi", attention("Mục tiêu quá hạn", late, "warn", "Không có mục tiêu quá hạn.") +
        attention("Rủi ro cao", risks, "high", "Không có rủi ro ở mức cao."))}
      ${panel("Cột mốc sắp tới", upcoming(openIds))}
    </div></div>`;
}

function upcoming(openIds) {
  const rows = grouped.milestone.filter((row) => openIds.has(row.data.project_id) && row.data.date >= state.today)
    .sort((a, b) => a.data.date.localeCompare(b.data.date)).slice(0, 4);
  return rows.length ? list(rows.map((row) => listRow(`<h3>${esc(row.data.name)}</h3>
    <p class="muted text-small">${dateLabel(row.data.date)} · ${projectLink(row.data.project_id, "timeline")}</p>`))) :
    empty("Chưa có cột mốc sắp tới");
}

function projectsPage() {
  const counts = projectCountsByStatus();
  const statusOptions = Object.fromEntries(Object.entries(counts)
    .map(([status, count]) => [status, `${states[status]} (${count})`]));
  return heading("Dự án", "Quản lý danh mục dự án theo cấu trúc cha – con.",
    button("+ Dự án mới", "edit", { kind: "project" }, "primary")) +
    `<section class="panel"><div class="toolbar">
      <label class="control">Tìm dự án<input id="project-query" type="search" value="${esc(projectFilter.query)}" placeholder="Tên hoặc thông tin"></label>
      <label class="control">Trạng thái<select id="project-status" aria-label="Trạng thái">${options({ all: "Tất cả", open: "Đang mở", ...statusOptions }, projectFilter.status)}</select></label>
    </div>${statusCounts(counts)}<div id="project-tree">${filteredTree()}</div></section>`;
}

function filteredTree(revealMatches = false) {
  const query = projectFilter.query.trim().toLocaleLowerCase("vi");
  const status = projectFilter.status;
  const matches = grouped.project.filter(({ id, data }) => {
    return (status === "all" || (status === "open" ? !inactiveProjectStates.has(data.status) :
      leafProjects.has(id) && data.status === status)) &&
      `${data.name} ${data.purpose}`.toLocaleLowerCase("vi").includes(query);
  });
  if (revealMatches && (query || status in states)) {
    for (const row of matches) {
      for (const ancestor of lineage(row.data.parent_id)) expandedProjects.add(ancestor.id);
    }
  }
  const visibleIds = new Set(matches.map(({ id }) => id));
  return `<div class="project-tree-tools"><div>
    <p class="muted text-small" role="status">${countLabel(matches.filter(({ id }) => leafProjects.has(id)).length)} dự án</p>
    ${matches.length > 1 ? '<p class="tree-drag-help muted text-small">Dùng tay nắm cạnh tên để kéo sang dự án cha mới.</p>' : ""}</div>
    <button type="button" class="button secondary compact" id="toggle-all-projects" hidden></button></div>` +
    tree(grouped.project, { match: ({ id }) => visibleIds.has(id), manage: true });
}

function setProjectBranch(toggle, expanded) {
  const id = toggle.dataset.projectBranch;
  const label = branchLabel(toggle.dataset.projectName, expanded);
  if (expanded) expandedProjects.add(id);
  else expandedProjects.delete(id);
  toggle.setAttribute("aria-expanded", String(expanded));
  toggle.setAttribute("aria-label", label);
  toggle.title = label;
  const branch = document.getElementById(toggle.getAttribute("aria-controls"));
  if (branch.hidden === expanded) {
    branch.hidden = !expanded;
    branch.classList.toggle("branch-reveal", expanded);
  }
}

function syncProjectTreeToggle() {
  const toggle = $("#toggle-all-projects");
  if (!toggle) return;
  toggle.hidden = !$("[data-project-branch]");
  const expanded = [...content.querySelectorAll('[data-project-branch][aria-expanded="true"]')]
    .some((branch) => !branch.closest("[hidden]"));
  toggle.dataset.expand = String(!expanded);
  toggle.textContent = expanded ? "Thu gọn tất cả" : "Mở rộng tất cả";
}

function updateProjectTree() {
  clearProjectDrag();
  expandedProjects.clear();
  $("#project-tree").innerHTML = filteredTree(true);
  syncProjectTreeToggle();
}

function setProjectDropTarget(row) {
  if (projectDropTarget === row) return;
  projectDropTarget?.classList.remove("project-drop-target");
  projectDropTarget = row;
  projectDropTarget?.classList.add("project-drop-target");
}

function clearProjectDrag() {
  draggedProjectId = null;
  setProjectDropTarget(null);
}

function projectDropZone(target) {
  const zone = target.closest("[data-project-row], [data-project-root-drop]");
  if (!zone) return null;
  const previousParent = byId.get(draggedProjectId)?.data.parent_id;
  const id = zone.dataset.projectRow || null;
  if (id === previousParent || lineage(id).some((project) => project.id === draggedProjectId)) return null;
  return zone;
}

function editActions(row) {
  return button("Sửa", "edit", { id: row.id }, "secondary compact") +
    button("Xóa mềm", "record-action", { id: row.id, action: "delete" }, "danger compact");
}

function newIn(kind, project, title) {
  return button(title, "edit", { kind, project }, "primary");
}

function detailProject(row, tab) {
  const id = row.id;
  const data = row.data;
  const selected = Object.hasOwn(tabs, tab) ? tab : "overview";
  const tabBar = Object.entries(tabs).map(([key, label]) => `<a href="#/projects/${id}/${key}"
    ${key === selected ? 'aria-current="page"' : ""}>${label}</a>`).join("");
  const crumbs = lineage(data.parent_id).map((parent) => `<span>/</span> ${projectLink(parent.id)}`).join("");
  const edit = button("Sửa dự án", "edit", { id }) + (inactiveProjectStates.has(data.status) ?
    button("Mở lại", "record-action", { id, action: "reopen" }) :
    button("Đánh dấu ngưng vận hành", "record-action", { id, action: "close" })) +
    button("Xóa hẳn", "purge-project", { id }, "danger");
  const bodies = {
    overview: () => projectOverview(row),
    goals: () => projectGoals(id),
    team: () => projectTeam(id),
    risks: () => projectRisks(id),
    reviews: () => projectReviews(id),
    timeline: () => projectTimeline(id),
    log: () => projectLog(id),
  };
  return `<div class="link-breadcrumbs"><a href="#/projects">Dự án</a>${crumbs}</div>` +
    heading(data.name, data.purpose, edit, false, gitlabLink(data)) +
    `<nav class="tabs" aria-label="Nội dung dự án">${tabBar}</nav>` + bodies[selected]();
}

function projectOverview(row, readOnly = false) {
  const id = row.id;
  const noteId = readOnly ? "preview-project-note" : "project-note";
  const metrics = glance.get(id);
  const review = dateSorted(relevant(id, "review").filter((item) => item.data.type === "project"))[0];
  const children = grouped.project.filter((project) => project.data.parent_id === id);
  const descendants = descendantLeaves.get(id) ?? [];
  const folder = !leafProjects.has(id);
  const overrides = Object.entries(roles).filter(([role]) => Object.hasOwn(row.data.role_loads, role));
  return `<div${folder ? "" : ' class="dual"'}><div>
    ${panel("Hồ sơ dự án", section(`<div class="summary-block"><h3>Thông tin</h3><p class="record-text">${text(row.data.purpose)}</p></div>
      <div class="summary-block"><h3>Ghi chú</h3>
        <p id="${noteId}" class="record-text muted project-note">${text(row.data.note)}</p>
        <button type="button" class="button secondary compact project-note-toggle" data-note-toggle
          aria-controls="${noteId}" aria-expanded="false" hidden>Xem thêm</button>
      </div>
      ${folder ? `<div class="summary-block"><p>${projectWorkloadText(row)}</p></div>` : ""}
      ${metrics.progress === null ? "" : `<div class="summary-block"><h3>Deadline</h3>${deadlineBadge(row.data.deadline)}
        ${row.data.deadline_note ? `<p class="record-text deadline-note">${esc(row.data.deadline_note)}</p>` : ""}</div>
        <div class="summary-block"><h3>Tiến độ dự án</h3>${progress(metrics.progress)}</div>`}`), statusBadge(row.data.status))}
    ${panel("Dự án con", statusCounts(projectCountsByStatus(descendants)) +
      (children.length ? tree(grouped.project, { root: id, manage: !readOnly, readOnly }) : empty("Chưa có dự án con")),
      readOnly ? "" : button("+ Dự án con", "edit", { kind: "project", project: id }), `${descendants.length} dự án trong nhánh`)}
  </div>${folder ? "" : `<div>${panel("Theo dõi dự án", section(`<div class="summary-block"><h3>Độ bận dự án</h3><p>${projectLoads[row.data.load ?? defaultProjectLoad]}</p></div>
      ${overrides.length ? `<div class="summary-block"><h3>Độ bận theo vai trò</h3><div class="status-line">${overrides.map(([role]) =>
        projectRoleLoadBadge(row.data, role)).join("")}</div></div>` : ""}
      <div class="summary-block"><a href="#/projects/${id}/team">Nhân sự đang phân công</a><p>${metrics.personCount}</p></div>
      <div class="summary-block"><a href="#/projects/${id}/risks">Rủi ro cao chưa xử lý xong</a><p>${metrics.riskCount}</p></div>
      <div class="summary-block"><a href="#/projects/${id}/reviews">Đánh giá dự án gần nhất</a><p>${review ? `${review.data.score}/5 · ${dateLabel(review.data.date)}` : "Chưa có đánh giá"}</p></div>`))}</div>`}</div>`;
}

function syncProjectNote(note) {
  const toggle = note.nextElementSibling;
  if (toggle.getAttribute("aria-expanded") === "true") return;
  toggle.hidden = note.scrollHeight <= note.clientHeight + 1;
}

function observeProjectNote(id) {
  const note = document.getElementById(id);
  if (!note) return;
  syncProjectNote(note);
  projectNoteObserver.observe(note);
}

function showProjectPreview(id) {
  const row = byId.get(id);
  if (row?.kind !== "project" || row.deleted) return;
  hideProjectPreviewTooltip();
  const title = $("#project-preview-link");
  title.href = `#/projects/${id}`;
  title.textContent = row.data.name;
  $("#project-preview-body").innerHTML = projectOverview(row, true);
  previewDialog.scrollTop = 0;
  previewDialog.showModal();
  observeProjectNote("preview-project-note");
}

function hideProjectPreviewTooltip() {
  clearTimeout(previewHideTimer);
  previewTrigger?.removeAttribute("aria-describedby");
  previewTrigger = null;
  previewTooltip.hidden = true;
}

function hasPreviewSelection() {
  const selection = window.getSelection();
  return selection && !selection.isCollapsed &&
    (previewTooltip.contains(selection.anchorNode) || previewTooltip.contains(selection.focusNode));
}

function schedulePreviewTooltipHide(nextTarget) {
  if (!previewTrigger || previewTrigger.contains(nextTarget) || previewTooltip.contains(nextTarget)) return;
  clearTimeout(previewHideTimer);
  previewHideTimer = setTimeout(() => {
    if (!hasPreviewSelection()) hideProjectPreviewTooltip();
  }, 300);
}

function showProjectPreviewTooltip(trigger) {
  if (previewDialog.open || dialog.open || draggedProjectId) return;
  if (trigger === previewTrigger) {
    clearTimeout(previewHideTimer);
    return;
  }
  const row = byId.get(trigger.dataset.id);
  if (!row) return;
  hideProjectPreviewTooltip();
  previewTrigger = trigger;
  trigger.setAttribute("aria-describedby", previewTooltip.id);
  $("p", previewTooltip).textContent = row.data.note || "None";
  previewTooltip.style.maxHeight = "";
  previewTooltip.hidden = false;
  const anchor = trigger.getBoundingClientRect();
  const margin = 8;
  const left = Math.max(margin, Math.min(anchor.left, document.documentElement.clientWidth - previewTooltip.offsetWidth - margin));
  const below = window.innerHeight - anchor.bottom - margin * 2;
  const above = anchor.top - margin * 2;
  const showBelow = previewTooltip.offsetHeight <= below || below >= above;
  previewTooltip.style.maxHeight = `${Math.max(0, showBelow ? below : above)}px`;
  const top = showBelow ? anchor.bottom + margin : anchor.top - margin - previewTooltip.offsetHeight;
  previewTooltip.style.left = `${left}px`;
  previewTooltip.style.top = `${top}px`;
}

function inheritedFrom(row, tab) {
  return row.source_id ? `<p class="muted text-small">Kế thừa từ ${projectLink(row.source_project_id, tab)}</p>` : "";
}

function itemActions(row) {
  return row.source_id ? button("Sửa tiến độ", "edit-inherited", { id: row.id }, "secondary compact") : editActions(row);
}

function projectGoals(id) {
  const rows = relevant(id, "goal");
  return panel("Mục tiêu dự án và kỹ thuật", rows.length ? list(rows.map((row) => {
    const g = row.data;
    return listRow(`<div class="status-line"><h3>${esc(g.name)}</h3>${badge(goalTypes[g.type], "info")}${isLate(g) ? badge("Quá hạn", "warn") : ""}</div>
      ${inheritedFrom(row, "goals")}${progress(g.progress)}<p class="muted text-small">Hạn hoàn thành · ${dateLabel(g.due)}</p>
      ${g.note ? `<p class="record-text">${esc(g.note)}</p>` : ""}`, itemActions(row), g.progress === 100);
  })) : empty("Chưa có mục tiêu", "Thêm mục tiêu lớn hoặc mục tiêu kỹ thuật để theo dõi tiến độ."),
  newIn("goal", id, "+ Mục tiêu"), countLabel(rows.length));
}

const assignmentPhases = ["Hiện tại", "Sắp tới", "Đã kết thúc"];

function assignmentPhase(data) {
  return isCurrent(data) ? 0 : data.start > state.today ? 1 : 2;
}

function assignmentActions(row) {
  const transfer = assignmentPhase(row.data) < 2 ? button("Điều chuyển", "transfer", { id: row.id }, "secondary compact") : "";
  return transfer + editActions(row);
}

function assignmentPeriod(a) {
  return `${dateLabel(a.start)} → ${a.end ? dateLabel(a.end) : "Không giới hạn"}`;
}

function assignmentDescription(a) {
  return `<p class="muted text-small">${assignmentPeriod(a)}</p>
    ${a.note ? `<p class="record-text">${esc(a.note)}</p>` : ""}`;
}

function projectRoleLoadBadge(data, role) {
  const level = projectLoads[data.role_loads[role] ?? data.load ?? defaultProjectLoad];
  return badge(`${roles[role]} · ${level}`, workloadTones[level]);
}

function assignmentRoleBadge(project, role, phase, showPhase = false) {
  const { data } = byId.get(project);
  if (phase === 0 && leafProjects.has(project) && !inactiveProjectStates.has(data.status)) {
    return projectRoleLoadBadge(data, role);
  }
  return badge(showPhase && phase !== 0 ? `${roles[role]} · ${assignmentPhases[phase]}` : roles[role], phase === 0 ? "info" : "");
}

function assignmentRow(row, title = "", workload = "") {
  const a = row.data;
  const phase = assignmentPhase(a);
  return listRow(`<div class="status-line">${title ? `<h3>${title}</h3>` : ""}${workload}
    ${assignmentRoleBadge(a.project_id, a.role, phase)}${badge(assignmentPhases[phase], phase === 0 ? "success" : "")}</div>
    ${assignmentDescription(a)}`, assignmentActions(row));
}

function assignmentList(rows) {
  return rows.length ? list(dateSorted(rows).map((row) => assignmentRow(row, projectLink(row.data.project_id)))) :
    empty("Chưa có phân công");
}

function projectAssignmentList(rows) {
  if (!rows.length) return empty("Chưa có phân công");
  const people = new Map();
  for (const row of dateSorted(rows)) {
    const person = row.data.person_id;
    if (!people.has(person)) people.set(person, []);
    people.get(person).push(row);
  }
  return list([...people].map(([person, assignments]) => {
    const workload = personWorkloadBadge(person);
    if (assignments.length === 1) return assignmentRow(assignments[0], personLink(person), workload);
    const first = assignments[0];
    const phases = new Map();
    for (const { data } of assignments) {
      const phase = assignmentPhase(data);
      phases.set(data.role, Math.min(phase, phases.get(data.role) ?? phase));
    }
    const tags = [...phases].sort((a, b) => a[1] - b[1]).map(([role, phase]) =>
      assignmentRoleBadge(first.data.project_id, role, phase, true)).join("");
    const target = { person, project: first.data.project_id };
    const edit = button("Sửa", "choose-assignment", { ...target, action: "edit" }, "secondary compact");
    const transfer = assignments.some(({ data }) => assignmentPhase(data) < 2) ?
      button("Điều chuyển", "choose-assignment", { ...target, action: "transfer" }, "secondary compact") : "";
    return listRow(`<div class="status-line"><h3>${personLink(person)}</h3>${workload}${tags}</div>`, transfer + edit);
  }));
}

function projectTeam(id) {
  const rows = relevant(id, "assignment");
  return panel("Phân công nhân sự", projectAssignmentList(rows), newIn("assignment", id, "+ Phân công"),
    `${countLabel(new Set(rows.map((row) => row.data.person_id)).size)} nhân sự trong danh sách phân công`);
}

function projectRisks(id) {
  const finished = (r) => r.status === "resolved" || r.progress === 100;
  const rows = [...relevant(id, "risk")].sort((a, b) => Number(finished(a.data)) -
    Number(finished(b.data)) || severity(b.data) - severity(a.data));
  return panel("Rủi ro hệ thống", rows.length ? list(rows.map((row) => {
    const r = row.data;
    return listRow(`<div class="status-line"><h3>${esc(r.name)}</h3>${badge(`${severity(r)}/25`, isHigh(r) ? "high" : "")}${badge(riskStates[r.status])}</div>
      ${inheritedFrom(row, "risks")}${progress(r.progress)}
      <p class="muted text-small">Khả năng ${r.likelihood} × Ảnh hưởng ${r.impact}${r.owner_id ? ` · ${personLink(r.owner_id)}` : ""}</p>
      ${r.mitigation ? `<p class="record-text">${esc(r.mitigation)}</p>` : ""}
      ${r.note ? `<p class="record-text muted">${esc(r.note)}</p>` : ""}`, itemActions(row), r.progress === 100);
  })) : empty("Chưa ghi nhận rủi ro"), newIn("risk", id, "+ Rủi ro"),
  `${countLabel(rows.length)}. Điểm bằng khả năng xảy ra nhân mức ảnh hưởng. Điểm từ 15 là mức cao.`);
}

function reviewList(rows, showProject = false) {
  return rows.length ? list(dateSorted(rows).map((row) => {
    const r = row.data;
    return listRow(`<div class="status-line"><h3>${r.person_id && !showProject ? personLink(r.person_id) : showProject ? projectLink(r.project_id, "reviews") : "Đánh giá dự án"}</h3>
      ${badge(`${r.score}/5`, "info")}</div><p class="muted text-small">${dateLabel(r.date)}</p>
      <p class="record-text">${esc(r.note)}</p>`, editActions(row));
  })) : empty("Chưa có đánh giá");
}

function projectReviews(id) {
  const rows = relevant(id, "review");
  const project = rows.filter((row) => row.data.type === "project");
  const people = rows.filter((row) => row.data.type === "person");
  return panel("Đánh giá dự án", reviewList(project),
    button("+ Đánh giá dự án", "edit", { kind: "review", project: id, type: "project" }, "primary"), countLabel(project.length)) +
    panel("Đánh giá nhân sự", reviewList(people),
    button("+ Đánh giá nhân sự", "edit", { kind: "review", project: id, type: "person" }, "primary"), countLabel(people.length));
}

function milestoneChart(rows) {
  const ordered = dateSorted(rows).reverse();
  const first = dayNumber(ordered[0].data.date);
  const last = dayNumber(ordered.at(-1).data.date);
  const start = first === last ? first - 1 : first;
  const end = first === last ? last + 1 : last;
  const position = (day) => (day - start) / (end - start) * 100;
  const now = dayNumber(state.today);
  const todayMarker = now >= start && now <= end ? `<span class="milestone-today" data-time-position="${position(now)}"></span>` : "";
  const ticks = [...new Set([start, Math.round((start + end) / 2), end])];
  return `<div class="milestone-chart">
    <div class="milestone-row" aria-hidden="true"><div class="milestone-axis">${ticks.map((day) =>
      `<span data-time-position="${position(day)}">${dateLabel(new Date(day * 86400000).toISOString().slice(0, 10))}</span>`).join("")}</div></div>
    <ol>${ordered.map((row) => {
      const date = row.data.date;
      return `<li class="milestone-row">
        <div><h3>${esc(row.data.name)}</h3><time class="muted text-small" datetime="${date}">${dateLabel(date)}</time>
        ${row.data.note ? `<p class="record-text">${esc(row.data.note)}</p>` : ""}</div>
        <div class="milestone-track" aria-hidden="true">${todayMarker}
          <span class="milestone-point" data-time-position="${position(dayNumber(date))}"></span></div>
        <div class="actions">${editActions(row)}</div></li>`;
    }).join("")}</ol>
    ${todayMarker ? '<p class="muted text-small">Nét đứt · Hôm nay</p>' : ""}</div>`;
}

function projectTimeline(id) {
  const rows = relevant(id, "milestone");
  return panel("Cột mốc dự án", rows.length ? milestoneChart(rows) : empty("Chưa có cột mốc"),
    newIn("milestone", id, "+ Cột mốc"), countLabel(rows.length));
}

function projectLog(id) {
  const events = state.events.filter((event) => importantEvent(event) && relatedProjects(event).has(id));
  return panel("Thay đổi quan trọng", timeline(events), `<a href="#/log/${id}">Xem mục hoàn tác</a>`, countLabel(events.length));
}

function personWorkloadBadge(id) {
  const { label } = state.portfolio.people[id];
  return badge(label, `person-workload ${workloadTones[label]}`);
}

function workloadFormula() {
  const { current } = state.portfolio.workload_settings;
  const pointText = Object.entries(workloadPointLabels).map(([key, label]) => `${label} = ${current[key]}`).join(", ");
  const range = (first, last) => first === last ? `${first}` : `${first}–${last}`;
  return `<p>Điểm theo mức dự án · ${pointText}.</p>
    <p>Cộng điểm theo vai trò đang hiệu lực ở các dự án lá đang mở. Vai trò dùng mức chung của dự án nếu chưa đặt riêng.
      Với nhiều vai trò trong một dự án, chỉ tính mức cao nhất.</p>
    <p>Xếp loại theo tổng điểm · Thấp ${range(0, current.medium_from - 1)}, Trung ${range(current.medium_from, current.high_from - 1)},
      Cao ${range(current.high_from, current.overload_from - 1)}, Quá tải từ ${current.overload_from}.</p>`;
}

function peoplePage() {
  const rows = sorted(grouped.person);
  return heading("Nhân sự", "Danh bạ, phân công theo dự án và kết quả đánh giá.",
    button("Sửa công thức", "edit-workload") + button("+ Nhân sự", "edit", { kind: "person" }, "primary")) +
    panel("Danh bạ nhân sự", rows.length ? list(rows.map((row) => {
      const initials = row.data.name.split(/\s+/).slice(-2).map((part) => part[0]).join("").toLocaleUpperCase("vi");
      const load = state.portfolio.people[row.id];
      return listRow(`<div class="person-row"><span class="avatar" aria-hidden="true">${esc(initials)}</span>
        <div><div class="status-line"><h3>${personLink(row.id)}</h3>${personWorkloadBadge(row.id)}</div>
        <p class="muted text-small">${esc(row.data.email || "Chưa có email")} · ${load.projects.length} dự án đang tham gia</p></div></div>`,
      `<a class="button secondary compact" href="#/people/${row.id}">Xem hồ sơ</a>`);
    })) : empty("Danh bạ đang trống", "Thêm nhân sự để phân công theo vai trò và thời gian."), "", `${rows.length} hồ sơ nhân sự`);
}

function detailPerson(row) {
  const data = row.data;
  const id = row.id;
  const load = state.portfolio.people[id];
  const assignments = grouped.assignment.filter((a) => a.data.person_id === id);
  const reviews = grouped.review.filter((r) => r.data.person_id === id);
  const events = state.events.filter((event) => importantEvent(event) &&
    event.changes.some(({ before, after }) => [before, after]
      .some((item) => item && (item.data.person_id === id || item.data.owner_id === id))));
  return '<div class="link-breadcrumbs"><a href="#/people">Nhân sự</a></div>' +
    heading(data.name, data.email, editActions(row) + button("Xóa hẳn", "purge-person", { id }, "danger compact"),
      false, personWorkloadBadge(id)) +
    panel("Thông tin liên hệ", section(`<div class="stack"><p>Số điện thoại · ${text(data.phone)}</p>
      <p class="record-text">Địa chỉ · ${text(data.address)}</p></div>`)) +
    panel("Độ bận nhân sự", section(`<h3>${load.score} điểm</h3>
      <p>${load.projects.length} dự án đang tham gia</p>
      <details class="workload-formula"><summary>Cách tính</summary>${workloadFormula()}</details>`),
      button("Sửa công thức", "edit-workload", {}, "secondary compact")) +
    panel("Ghi chú", section(`<p class="record-text">${text(data.note)}</p>`)) +
    panel("Phân công hiện tại và trước đây", assignmentList(assignments),
      button("+ Phân công", "edit", { kind: "assignment", person: id }, "primary")) +
    panel("Đánh giá nhân sự", reviewList(reviews, true),
      button("+ Đánh giá", "edit", { kind: "review", type: "person", person: id }, "primary")) +
    panel("Log liên quan", timeline(events));
}

function relatedProjects(event) {
  return new Set(event.changes.flatMap(({ before, after }) => [before, after].flatMap((row) => {
    if (!row) return [];
    return row.kind === "project" ? [row.id, row.data.parent_id].filter(Boolean) : [row.data.project_id].filter(Boolean);
  })));
}

function sameFieldValue(key, first, second) {
  if (key === "role_loads") return Object.keys(roles).every((role) => first?.[role] === second?.[role]);
  return first === second;
}

function importantEvent(event) {
  if (event.action === "transfer") return true;
  return event.changes.some(({ before, after }) => {
    const previous = before?.data;
    const current = after.data;
    const addedOrRemoved = !before || before.deleted !== after.deleted;
    const reachedDone = (previous?.progress === 100) !== (current.progress === 100);
    switch (after.kind) {
      case "project":
        return addedOrRemoved || previous.status !== current.status || previous.parent_id !== current.parent_id || reachedDone ||
          !sameFieldValue("load", previous.load ?? defaultProjectLoad, current.load ?? defaultProjectLoad) ||
          !sameFieldValue("role_loads", previous.role_loads, current.role_loads);
      case "milestone":
      case "workload_settings":
        return true;
      case "goal":
        return addedOrRemoved || reachedDone || previous.due !== current.due;
      case "risk":
        return addedOrRemoved || reachedDone || previous.status !== current.status || isHigh(previous) !== isHigh(current);
      case "review":
        return current.type === "project" && (addedOrRemoved || previous.score !== current.score);
      case "inherited_progress":
        return reachedDone;
      default:
        return false;
    }
  });
}

function displayValue(key, row) {
  const value = row?.data[key];
  if (key === "load" && row) return projectLoads[value ?? defaultProjectLoad];
  if (value === null || value === undefined || value === "") return "—";
  if (key === "role_loads") return Object.entries(roles).filter(([role]) => Object.hasOwn(value, role))
    .map(([role, label]) => `${label} · ${projectLoads[value[role]]}`).join("\n") || "Theo mức dự án";
  if (key.endsWith("_id")) return name(value);
  if (key === "role") return roles[value];
  if (key === "status") return (row.kind === "project" ? states : riskStates)[value];
  if (key === "type") return (row.kind === "goal" ? goalTypes : reviewTypes)[value];
  if (key === "pinned") return value ? "Đã ghim" : "Chưa ghim";
  if (["date", "due", "start", "end", "deadline"].includes(key)) return dateLabel(value);
  return key === "progress" ? `${value}%` : value;
}

function recordName(row) {
  if (row.kind === "inherited_progress") return name(row.data.source_id);
  return row.data.name || (row.kind === "assignment" ? `${name(row.data.person_id)} · ${roles[row.data.role]}` :
    row.kind === "review" ? (row.data.person_id ? name(row.data.person_id) : name(row.data.project_id)) : labels[row.kind]);
}

function diff(change) {
  const { before, after } = change;
  const diffs = Object.keys(after.data).filter((key) => !sameFieldValue(key, before?.data[key], after.data[key])).map((key) =>
    `<dt>${fieldNames[key]}</dt><dd class="before">${esc(displayValue(key, before))}</dd><dd class="after">${esc(displayValue(key, after))}</dd>`);
  if (!before || before.deleted !== after.deleted) {
    diffs.unshift(`<dt>Bản ghi</dt><dd class="before">${before ? before.deleted ? "Đã xóa mềm" : "Đang lưu" : "Chưa có"}</dd>
      <dd class="after">${after.deleted ? "Đã xóa mềm" : "Đang lưu"}</dd>`);
  }
  return `<div class="diff"><h3>${esc(recordName(after))}</h3><dl>${diffs.join("")}</dl></div>`;
}

function timeline(events, detailed = true) {
  if (!events.length) return empty("Chưa có thay đổi được ghi nhận");
  return `<ol class="timeline">${[...events].reverse().map((event) => {
    const first = event.changes[0].after;
    const availableProjects = [...relatedProjects(event)].filter((id) => byId.has(id) && !byId.get(id).deleted && id !== first.id);
    const currentlyApplicable = event.changes.every(({ after }) => {
      const current = byId.get(after.id);
      return current && current.deleted === after.deleted &&
        Object.keys(after.data).every((key) => sameFieldValue(key, current.data[key], after.data[key]));
    });
    const title = `${actionNames[event.action]} ${event.action === "transfer" ? "nhân sự" : labels[first.kind].toLocaleLowerCase("vi")}`;
    return `<li class="timeline-item"><div class="timeline-head"><div><div class="timeline-title">${esc(title)} · ${esc(recordName(first))}</div>
      <p><time datetime="${esc(event.at)}">${esc(timeLabel(event.at))}</time>${availableProjects.length ? ` · ${availableProjects.map((id) => projectLink(id, "log")).join(", ")}` : ""}</p></div></div>
      ${detailed ? `<details><summary>Chi tiết thay đổi</summary>${event.changes.map(diff).join("")}
        ${currentlyApplicable ? `<div class="actions">${button(event.action === "delete" ? "Khôi phục" : "Hoàn tác mốc này", "undo", { id: event.id }, "secondary compact")}
          ${first.kind === "person" && first.deleted ? button("Xóa hẳn", "purge-person", { id: first.id }, "danger compact") : ""}</div>` :
         '<p>Bản ghi có thay đổi mới hơn.</p>'}</details>` : ""}</li>`;
  }).join("")}</ol>`;
}

function historyPage(id) {
  const project = byId.get(id);
  const scope = project?.kind === "project" && !project.deleted ? id : "";
  return heading(scope ? "Hoàn tác chỉnh sửa" : "Log thay đổi", scope ? project.data.name : "",
    scope ? `<a class="button secondary" href="#/projects/${scope}/log">Về Log dự án</a>` : "") +
    `<section class="panel"><div class="toolbar">
      ${scope ? "" : `<label class="control">Nội dung<select id="history-period" aria-label="Nội dung">${options({
        important: "Mốc quan trọng", routine: "Hoàn tác chỉnh sửa thường ngày",
      }, historyFilter.period)}</select></label>
      <label class="control">Dự án<select id="history-project" aria-label="Dự án">${options(projectOptions(), historyFilter.project, "Tất cả dự án")}</select></label>`}
      <label class="control">Thao tác<select id="history-action" aria-label="Thao tác">${options({ "": "Tất cả thao tác", ...actionNames }, historyFilter.action)}</select></label>
    </div><div id="history-items" data-project="${scope}">${filteredHistory(scope)}</div></section>`;
}

function filteredHistory(scope) {
  const project = scope || historyFilter.project;
  const important = !scope && historyFilter.period === "important";
  return timeline(state.events.filter((event) => (!historyFilter.action || event.action === historyFilter.action) &&
    (!project || relatedProjects(event).has(project)) && importantEvent(event) === important));
}

function options(values, selected, placeholder) {
  return (placeholder !== undefined ? `<option value="">${esc(placeholder)}</option>` : "") +
    Object.entries(values).map(([value, label]) => `<option value="${esc(value)}"${String(selected ?? "") === value ? " selected" : ""}>${esc(label)}</option>`).join("");
}

function projectOptions(filter = () => true) {
  return Object.fromEntries(sorted(grouped.project).filter(filter).map((row) => [row.id,
    lineage(row.id).map((parent) => parent.data.name).join(" / ")]));
}
function personOptions() {
  return Object.fromEntries(sorted(grouped.person).map((row) => [row.id, row.data.name]));
}

function reportsPage() {
  const projects = Object.entries(projectOptions());
  return heading("Báo cáo Excel", "Xuất báo cáo tổng hợp, theo dự án hoặc theo nhân sự.") +
    `<div class="settings-grid">${panel("Phạm vi báo cáo", section(`<form id="report-form" class="form-stack">
      <label class="control">Loại báo cáo<select name="scope" aria-label="Loại báo cáo">${options({ all: "Tổng hợp toàn bộ", projects: "Một hoặc nhiều dự án", people: "Nhân sự" }, "all")}</select></label>
      <fieldset id="report-projects" hidden><legend>Chọn dự án</legend>
        <div class="stack">${projects.length ? projects.map(([id, project]) =>
          `<label class="check"><input type="checkbox" name="projects" value="${id}">${esc(project)}</label>`).join("") : '<p class="muted">Chưa có dự án để chọn.</p>'}</div>
        <label class="check"><input type="checkbox" name="children" checked>Gồm toàn bộ dự án con</label>
      </fieldset>
      <label id="report-person" class="control" hidden>Nhân sự<select name="person" aria-label="Nhân sự">${options(personOptions(), "", "Tất cả nhân sự")}</select></label>
      <p class="form-error" id="report-error" hidden role="alert"></p>
      <div class="actions"><button class="button primary">Tải báo cáo .xlsx</button></div>
    </form>`))}
    ${panel("Nội dung báo cáo", section(`<div class="summary-block"><h3>Dự án</h3><p class="muted">Thông tin, ghi chú, tiến độ, mục tiêu, rủi ro và cột mốc.</p></div>
      <div class="summary-block"><h3>Nhân sự</h3><p class="muted">Danh bạ, phân công theo thời gian và kết quả đánh giá.</p></div>
      <div class="summary-block"><h3>Dữ liệu báo cáo</h3><p class="muted">Gồm dự án đã đóng, phân công đã kết thúc và mục tiêu, rủi ro kế thừa. Tiến độ dự án do người dùng nhập.</p></div>`))}
    </div>`;
}

function driveGuide() {
  return `<details ${backupSettings.drive_configured ? "" : "open"}>
    <summary class="link-strong">Hướng dẫn thiết lập Google Drive</summary>
    <ol class="guide">
      <li>Vào <a href="https://console.cloud.google.com/" target="_blank" rel="noreferrer">Google Cloud Console</a> và tạo một dự án hoặc chọn dự án bạn quản lý.</li>
      <li>Trong <strong>APIs &amp; Services → Library</strong>, tìm <strong>Google Drive API</strong> và bật API.</li>
      <li>Mở <strong>Google Auth Platform</strong>, thiết lập Branding và Audience. Nếu chọn External và còn ở Testing, thêm tài khoản Google của bạn vào Test users.</li>
      <li>Ở mục <strong>Data Access</strong>, thêm phạm vi <code>https://www.googleapis.com/auth/drive.file</code>. Trong <strong>Clients</strong>, tạo OAuth client loại <strong>Desktop app</strong> rồi tải JSON.</li>
      <li>Chọn tệp JSON ở dưới và bấm <strong>Lưu cài đặt</strong>. Sau đó bấm <strong>Kết nối Google Drive</strong> và chấp thuận quyền truy cập.</li>
      <li>Bấm <strong>Sao lưu ngay</strong> để kiểm tra. Tệp <code>cto-*.json</code> sẽ xuất hiện ở My Drive. Google có thể yêu cầu kết nối lại sau 7 ngày khi ứng dụng External còn ở chế độ Testing.</li>
    </ol>
  </details>`;
}

function backupPage() {
  if (backupLoading) return heading("Sao lưu & dữ liệu", "") + '<p class="loading">Đang đọc cài đặt…</p>';
  if (!backupSettings) return heading("Sao lưu & dữ liệu", "") + empty("Không đọc được cài đặt sao lưu", "", button("Thử lại", "reload-backup"));
  const config = backupSettings;
  if (config.cloud) {
    return heading("Sao lưu & dữ liệu", "Dữ liệu online lưu trên Cloudflare D1.") +
      panel("Xuất và nhập dữ liệu", section(`<div class="form-stack">
        <div class="actions">${button("Xuất dữ liệu JSON", "export-data")}${button("Nhập và ghi đè", "import-data", {}, "danger")}
        ${config.has_backup ? button("Bản sao trước khi nhập", "export-previous-data") : ""}</div>
        <p class="muted">Tệp nhập tối đa 8 MiB. Công cụ giữ một bản sao trước lần nhập gần nhất.</p></div>`));
  }
  return heading("Sao lưu & dữ liệu", "Di chuyển dữ liệu hoặc thiết lập sao lưu hằng ngày.") +
    `<div class="settings-grid"><div>
      ${panel("Sao lưu hằng ngày", section(`<form id="backup-form" class="form-stack">
        <label class="check"><input type="checkbox" name="enabled"${config.enabled ? " checked" : ""}>Tự động sao lưu hằng ngày khi công cụ chạy</label>
        <label class="control">Nơi lưu<select name="destination" aria-label="Nơi lưu">${options({ folder: "Thư mục trên máy", drive: "Google Drive" }, config.destination)}</select></label>
        <div id="backup-folder" ${config.destination === "folder" ? "" : "hidden"}><label class="control">Đường dẫn thư mục
          <input name="folder" value="${esc(config.folder)}" placeholder="Để trống để dùng thư mục mặc định">
          <span class="help">Thư mục mặc định</span><code class="path">${esc(config.default_folder)}</code></label></div>
        <div id="backup-drive" class="form-stack" ${config.destination === "drive" ? "" : "hidden"}>
          <div class="status-line">${badge(config.drive_connected ? "Đã kết nối" : "Chưa kết nối", config.drive_connected ? "success" : "warn")}
          ${config.drive_configured ? button(config.drive_connected ? "Kết nối lại" : "Kết nối Google Drive", "connect-drive", {}, "secondary compact") : ""}
          ${config.drive_configured ? button("Gỡ cấu hình Drive", "disconnect-drive", {}, "secondary compact") : ""}</div>
          ${config.oauth_error ? `<p class="error-box">${esc(config.oauth_error)}</p>` : ""}
          ${driveGuide()}
          <label class="control">${config.drive_configured ? "Thay tệp OAuth Desktop app" : "Tệp OAuth Desktop app"}<input name="client" type="file" accept="application/json,.json"></label>
        </div>
        <p id="backup-error" class="form-error" role="alert" hidden></p>
        <div class="actions"><button class="button primary">Lưu cài đặt</button>${button("Sao lưu ngay", "run-backup")}</div>
      </form>`) + section(`<div class="summary-block"><div class="status-line"><h3>Sao lưu gần nhất</h3>
        ${button("Làm mới trạng thái", "reload-backup", {}, "secondary compact")}</div>
        ${config.last ? `<p class="muted">${esc(timeLabel(config.last.at))}</p><code class="path">${esc(config.last.location)}</code>` :
          '<p class="muted">Chưa có bản sao lưu.</p>'}
        ${config.error ? `<p class="error-box">${esc(config.error)}</p>` : ""}</div>`))}
    </div><div>
      ${panel("Xuất và nhập dữ liệu", section(`<div class="form-stack"><p class="muted">Tệp JSON chứa toàn bộ dữ liệu, lịch sử và các mục đã xóa mềm.</p>
        <div class="actions">${button("Xuất dữ liệu JSON", "export-data")}${button("Nhập và ghi đè", "import-data", {}, "danger")}</div>
        <p class="muted text-small">Công cụ lưu một bản sao của dữ liệu hiện tại trước khi ghi đè.</p></div>`))}
      ${panel("Tệp dữ liệu trên máy", section(`<code class="path">${esc(config.data_file)}</code>`))}
    </div></div>`;
}

async function loadBackup() {
  if (backupLoading) return;
  backupLoading = true;
  try {
    backupSettings = await api("backup");
  } catch (error) {
    toast(error.message, true);
  } finally {
    backupLoading = false;
    if (location.hash === "#/backup") render();
  }
}

function render() {
  if (!state) return;
  const [area = "", id, tab] = location.hash.slice(1).split("/").slice(1);
  const row = byId.get(id);
  const active = area === "history" ? "log" : area || "home";
  for (const link of document.querySelectorAll("[data-nav]")) {
    if (link.dataset.nav === active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  $("#crumb").textContent = Object.hasOwn(titles, active) ? titles[active] : "CTO Workspace";
  $("#today").textContent = dateLabel(state.today);
  $("#today").dateTime = state.today;
  const detailMissing = () => empty("Không tìm thấy bản ghi", "Bản ghi có thể đã được xóa mềm.");
  const pages = {
    home: dashboard,
    projects: () => id ? (row?.kind === "project" && !row.deleted ? detailProject(row, tab) : detailMissing()) : projectsPage(),
    people: () => id ? (row?.kind === "person" && !row.deleted ? detailPerson(row) : detailMissing()) : peoplePage(),
    log: () => historyPage(id),
    reports: reportsPage,
    backup: backupPage,
  };
  clearProjectDrag();
  hideProjectPreviewTooltip();
  projectNoteObserver.disconnect();
  content.innerHTML = Object.hasOwn(pages, active) ? pages[active]() : detailMissing();
  for (const mark of content.querySelectorAll("[data-time-position]")) mark.style.left = `${mark.dataset.timePosition}%`;
  syncProjectTreeToggle();
  observeProjectNote("project-note");
}

function toast(message, failure = false) {
  const alert = $("#toast");
  alert.textContent = message;
  alert.classList.toggle("error", failure);
  alert.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { alert.hidden = true; }, failure ? 8500 : 5200);
}

function input(label, key, value = "", attributes = {}, help = "") {
  const props = Object.entries(attributes).map(([name, item]) => item === true ? ` ${name}` :
    item === false ? "" : ` ${name}="${esc(item)}"`).join("");
  return `<label class="control">${label}<input name="${key}" value="${esc(value)}"${props}>
    ${help ? `<span class="help">${esc(help)}</span>` : ""}</label>`;
}

function textarea(label, key, value, maxlength, required = false) {
  return `<label class="control wide">${label}<textarea name="${key}" maxlength="${maxlength}"${required ? " required" : ""}>
${esc(value)}</textarea></label>`;
}

function select(label, key, data, value, placeholder, required = false) {
  return `<label class="control">${label}<select name="${key}" aria-label="${esc(label)}"${required ? " required" : ""}>
    ${options(data, value, placeholder)}</select></label>`;
}

function openDialog(title, fields, action, saveLabel = "Lưu", destructive = false) {
  $("#dialog-title").textContent = title;
  $("#dialog-fields").innerHTML = fields;
  $("#dialog-error").hidden = true;
  const submit = $("#dialog-submit");
  submit.textContent = saveLabel;
  submit.classList.toggle("primary", !destructive);
  submit.classList.toggle("danger", destructive);
  dialogAction = action;
  dialogInitialFields = editorFields();
  dialog.showModal();
}

function editorFields() {
  return JSON.stringify([...dialogForm.querySelectorAll("input, select, textarea")].map((field) => {
    if (field.type === "checkbox" || field.type === "radio") return field.checked;
    if (field.type === "file") return [...field.files].map((file) => [file.name, file.size, file.lastModified]);
    return field.value;
  }));
}

function requestEditorClose(then) {
  if (!dialog.open || discardDialog.open || $("#dialog-submit").disabled) return;
  if (editorFields() === dialogInitialFields) {
    dialog.close();
    then?.();
    return;
  }
  afterDiscard = then;
  discardDialog.returnValue = "";
  discardDialog.showModal();
}

function formValue(data, key) {
  return data.get(key)?.toString().trim() || "";
}

function highlightProject(id) {
  $(`[data-project-row="${id}"]`, content)?.classList.add("project-updated");
}

function quickEditProject(id) {
  const project = byId.get(id);
  if (project?.kind !== "project" || project.deleted) return;
  const revision = state.revision;
  openDialog("Sửa nhanh dự án",
    `<div class="form-stack">
      ${input("Tên dự án", "name", project.data.name, { required: true, maxlength: 180 })}
      ${projectStatusField(project.data)}
      ${projectLoadFields(project)}
      ${projectScheduleFields(project.data)}
      ${textarea("Thông tin", "purpose", project.data.purpose, 4000)}
      ${textarea("Ghi chú", "note", project.data.note, 10000)}
    </div>`, async (form) => {
      const data = { ...project.data, name: formValue(form, "name"), purpose: form.get("purpose"),
        note: form.get("note"), status: formValue(form, "status"), ...projectLoadValues(form),
        ...projectScheduleValues(form, project.data) };
      const result = await api("save", { revision, id, kind: "project", data });
      return { message: "Đã lưu thông tin dự án.", refresh: true, highlight: result.event ? id : null };
    });
  toggleProjectSchedule(project.data.status);
}

async function toggleProjectPin(id) {
  const row = byId.get(id);
  if (row?.kind !== "project" || row.deleted) return;
  const pinned = !row.data.pinned;
  await api("save", { revision: state.revision, id, kind: "project", data: { ...row.data, pinned } });
  await refresh();
  render();
  highlightProject(id);
  $(`[data-command="pin-project"][data-id="${id}"]`)?.focus({ preventScroll: true });
  toast(pinned ? "Đã ghim dự án." : "Đã bỏ ghim dự án.");
}

function confirmProjectMove(id, parentId) {
  const project = byId.get(id);
  const parent = byId.get(parentId);
  const revision = state.revision;
  const destination = parent ? `thành dự án con của <strong>${esc(parent.data.name)}</strong>` : "lên cấp cao nhất";
  openDialog("Đổi dự án cha", `<p>Chuyển <strong>${esc(project.data.name)}</strong> ${destination}?</p>`, async () => {
      const data = { ...project.data, parent_id: parentId };
      await api("save", { revision, id, kind: "project", data });
      if (parentId) expandedProjects.add(parentId);
      return { message: "Đã đổi dự án cha.", refresh: true, highlight: id };
    }, "Xác nhận");
}

function assignmentRoles(assignment) {
  const selected = new Set(assignment ? relevant(assignment.project_id, "assignment")
    .filter(({ data }) => data.person_id === assignment.person_id && data.start === assignment.start && data.end === assignment.end)
    .map(({ data }) => data.role) : []);
  return `<fieldset class="wide"><legend>Vai trò · Chọn một hoặc nhiều</legend><div class="role-options">
    ${Object.entries(roles).map(([value, label]) => `<label class="check">
      <input type="checkbox" name="roles" value="${value}"${selected.has(value) ? " checked" : ""}>${label}</label>`).join("")}
    </div>${assignment ? '<p class="help">Bỏ chọn vai trò để xóa mềm trong cùng khoảng thời gian khi lưu.</p>' : ""}</fieldset>`;
}

function assignmentEndField(value) {
  return `<div class="control">
    <div class="field-label"><label for="assignment-end">Ngày kết thúc</label>
      <span class="field-help"><button type="button" aria-label="Giải thích ngày kết thúc" aria-describedby="assignment-end-help">?</button>
        <span id="assignment-end-help" role="tooltip">Phân công kết thúc ngay khi sang ngày này.</span>
      </span></div>
    <input id="assignment-end" name="end" type="date" value="${esc(value)}">
  </div>`;
}

function progressInput(value) {
  return `<div class="control">
    <label for="progress-range">Tiến độ (%)</label>
    <div class="progress-inputs">
      <input id="progress-range" type="range" min="0" max="100" step="1" value="${esc(value ?? 0)}">
      <input aria-label="Giá trị tiến độ (%)" type="number" name="progress" min="0" max="100" step="1" value="${esc(value ?? 0)}" required>
    </div></div>`;
}

function projectStatusField(data) {
  const selected = data.status || "planned";
  const items = Object.keys(states).map((status) =>
    `<option value="${status}"${status === selected ? " selected" : ""}>${statusBadge(status)}</option>`).join("");
  return `<label class="control">Trạng thái<select class="project-status-picker" name="status" aria-label="Trạng thái">
    <button type="button"><selectedcontent></selectedcontent></button>${items}</select></label>`;
}

function projectScheduleFields(data) {
  return `<div id="project-schedule" class="form-grid wide">
    ${input("Deadline", "deadline", data.deadline, { type: "date", max: "9999-12-31" })}
    ${progressInput(data.progress)}
    ${textarea("Nội dung Deadline", "deadline_note", data.deadline_note, 10000)}
  </div>`;
}

function projectScheduleValues(form, previous) {
  return {
    progress: Number(form.get("progress") ?? previous.progress ?? 0),
    deadline: form.has("deadline") ? form.get("deadline") || null : previous.deadline ?? null,
    deadline_note: form.get("deadline_note") ?? previous.deadline_note ?? "",
  };
}

function projectLoadFields(row) {
  if (row && !leafProjects.has(row.id)) return `<p class="wide muted text-small">${projectWorkloadText(row)}</p>`;
  const data = row?.data ?? {};
  const current = data.load ?? defaultProjectLoad;
  return `<fieldset class="wide"><legend>Độ bận dự án</legend><div class="project-load-options">
    ${Object.entries(projectLoads).map(([level, label]) => `<label class="pill ${workloadTones[label]}">
      <input type="radio" name="load" value="${level}"${Number(level) === current ? " checked" : ""} required>${label}</label>`).join("")}
    </div><details class="workload-formula"><summary>Độ bận theo vai trò</summary>
      <div class="form-grid role-load-fields">${Object.entries(roles).map(([role, label]) =>
        select(label, `role_load_${role}`, projectLoads, data.role_loads?.[role], "Theo mức dự án")).join("")}</div>
    </details></fieldset>`;
}

function projectLoadValues(form) {
  if (!form.has("load")) return {};
  const roleLoads = {};
  for (const role of Object.keys(roles)) {
    const level = formValue(form, `role_load_${role}`);
    if (level) roleLoads[role] = Number(level);
  }
  return { load: Number(form.get("load")), role_loads: roleLoads };
}

function editWorkloadSettings() {
  const { id, current } = state.portfolio.workload_settings;
  const revision = state.revision;
  const fields = (keys) => keys.map((key) => input(fieldNames[key], key, current[key],
    { type: "number", min: 1, max: 2147483647, step: 1, required: true })).join("");
  openDialog("Sửa công thức độ bận", `<div class="form-stack">
    <p>Mỗi dự án đang tham gia đóng góp điểm theo mức độ bận. Ứng dụng cộng điểm rồi xếp loại theo ngưỡng bên dưới.</p>
    <fieldset><legend>Điểm theo mức dự án</legend><div class="form-grid">${fields(Object.keys(workloadPointLabels))}</div></fieldset>
    <fieldset><legend>Điểm tối thiểu để đạt từng mức nhân sự</legend><div class="form-grid">${fields(workloadThresholdFields)}</div>
      <p class="help">Dưới ngưỡng Trung được xếp mức Thấp.</p></fieldset>
    <div>${button("Khôi phục giá trị mặc định", "reset-workload-fields", {}, "secondary compact")}</div>
  </div>`, async (form) => {
    const data = Object.fromEntries(Object.keys(current).map((key) => [key, Number(formValue(form, key))]));
    await api("save", { revision, id, kind: "workload_settings", data });
    return { message: "Đã lưu công thức độ bận.", refresh: true };
  });
}

function searchableName(value) {
  return value.toLocaleLowerCase("vi").normalize("NFD").replace(/\p{M}/gu, "")
    .replace(/đ/g, "d").replace(/\s+/g, " ").trim();
}

function showPersonMatches(value) {
  const container = $("#person-name-matches", dialogForm);
  if (!container) return;
  const query = searchableName(value);
  const terms = query ? query.split(" ") : [];
  const matches = terms.length ? sorted(grouped.person).map((row) => ({
    row, key: searchableName(row.data.name),
  })).filter(({ key }) => terms.every((term) => key.includes(term))) : [];
  const rank = (key) => key === query ? 0 : key.startsWith(query) ? 1 : 2;
  matches.sort((a, b) => rank(a.key) - rank(b.key));
  container.hidden = !matches.length;
  $("#person-match-status", container).textContent = matches.length ?
    (matches[0].key === query ? "Có hồ sơ trùng tên. Kiểm tra hồ sơ trước khi lưu." :
      "Hồ sơ có tên tương tự trong danh bạ") : "";
  $(".person-match-list", container).innerHTML = matches.slice(0, 5).map(({ row }) =>
    `<li><a href="#/people/${row.id}" data-person-match><strong>${esc(row.data.name)}</strong>
      <small>${esc(row.data.email || "Chưa có email")}</small></a></li>`).join("");
  const more = $("#person-match-more", container);
  more.textContent = matches.length > 5 ? `Hiển thị 5 trong ${matches.length} hồ sơ. Nhập thêm tên để thu hẹp kết quả.` : "";
  more.hidden = matches.length <= 5;
}

function recordForm(args) {
  const row = byId.get(args.id);
  const kind = row?.kind || args.kind;
  const d = row?.data || {};
  const project = d.project_id || args.project;
  const person = d.person_id || args.person;
  const requiredProject = () => select("Dự án", "project_id", projectOptions(), project, "Chọn dự án", true);
  const requiredPerson = () => select("Nhân sự", "person_id", personOptions(), person, "Chọn nhân sự", true);
  const nameInput = (title) => input(title, "name", d.name, { required: true, maxlength: 180 });
  const note = textarea("Ghi chú", "note", d.note, 10000);
  const fields = {
    project: () => nameInput("Tên dự án") + projectStatusField(d) + projectLoadFields(row) +
      select("Dự án cha", "parent_id", projectOptions((item) => !row || !lineage(item.id).some((item) => item.id === row.id)),
        row ? d.parent_id : args.project, "Dự án cấp cao nhất") +
      projectScheduleFields(d) +
      input("Link GitLab", "gitlab_url", d.gitlab_url, { type: "url", maxlength: 2048, placeholder: "https://gitlab.example.com/nhom/du-an" }) +
      textarea("Thông tin", "purpose", d.purpose, 4000) + note,
    person: () => nameInput("Họ và tên") +
      input("Email", "email", d.email, { type: "email", maxlength: 254 }) +
      (row ? "" : `<div id="person-name-matches" class="person-matches wide" hidden>
        <p id="person-match-status" role="status"></p>
        <ul class="person-match-list"></ul><p id="person-match-more" class="help" hidden></p>
      </div>`) + input("Số điện thoại", "phone", d.phone, { type: "tel", maxlength: 60 }) +
      textarea("Địa chỉ", "address", d.address, 1000) + note,
    goal: () => requiredProject() + select("Loại mục tiêu", "type", goalTypes, d.type || "delivery") +
      nameInput("Tên mục tiêu") + progressInput(d.progress) +
      input("Hạn hoàn thành", "due", d.due, { type: "date" }) + note,
    risk: () => requiredProject() + nameInput("Tên rủi ro") +
      input("Khả năng xảy ra (1–5)", "likelihood", d.likelihood ?? 3, { type: "number", min: 1, max: 5, required: true }) +
      input("Mức ảnh hưởng (1–5)", "impact", d.impact ?? 3, { type: "number", min: 1, max: 5, required: true }) +
      select("Trạng thái", "status", riskStates, d.status || "open") +
      select("Người phụ trách", "owner_id", personOptions(), d.owner_id, "Chưa phân công") +
      progressInput(d.progress) + textarea("Phương án xử lý", "mitigation", d.mitigation, 10000) + note,
    assignment: () => requiredProject() + requiredPerson() + assignmentRoles(row?.data) +
      input("Ngày bắt đầu", "start", d.start || state.today, { type: "date", required: true }) +
      assignmentEndField(d.end) + note,
    review: () => {
      const type = d.type || args.type || "project";
      return requiredProject() + `<input type="hidden" name="type" value="${type}">` +
        (type === "person" ? requiredPerson() : "") +
        input("Ngày đánh giá", "date", d.date || state.today, { type: "date", required: true }) +
        input("Điểm (1–5)", "score", d.score ?? 3, { type: "number", min: 1, max: 5, required: true },
          "1 · Cần cải thiện nhiều. 5 · Hoàn thành xuất sắc.") + textarea("Nhận xét", "note", d.note, 10000, true);
    },
    milestone: () => requiredProject() + nameInput("Tên cột mốc") +
      input("Ngày cột mốc", "date", d.date || state.today, { type: "date", required: true }) + note,
  };
  if (!Object.hasOwn(fields, kind)) return;
  const needsProject = !row && !["project", "person"].includes(kind) && !grouped.project.length;
  const needsPerson = !row && (kind === "assignment" || kind === "review" && args.type === "person") && !grouped.person.length;
  if (needsProject || needsPerson) {
    toast(needsProject ? "Hãy tạo dự án trước khi thêm bản ghi." : "Hãy thêm nhân sự vào danh bạ trước.", true);
    return;
  }
  const revision = state.revision;
  openDialog(`${row ? "Sửa" : "Thêm"} ${labels[kind].toLocaleLowerCase("vi")}`,
    `<div class="form-grid">${fields[kind]()}</div>`, async (form) => {
      const keys = [...form.keys()].filter((key) => !key.startsWith("role_load_"));
      const data = Object.fromEntries(keys.map((key) => [key, formValue(form, key)]));
      if (kind === "project") {
        data.note = form.get("note");
        data.purpose = form.get("purpose");
        Object.assign(data, projectLoadValues(form), projectScheduleValues(form, d));
      }
      if (kind === "person") data.address = form.get("address");
      for (const key of ["progress", "likelihood", "impact", "score"]) {
        if (key in data) data[key] = Number(data[key]);
      }
      for (const key of ["parent_id", "person_id", "owner_id", "due", "end"]) {
        if (key in data && !data[key]) data[key] = null;
      }
      if (kind === "review" && data.type === "project") data.person_id = null;
      if (kind === "assignment") {
        data.roles = form.getAll("roles");
        if (!row && !data.roles.length) throw new Error("Hãy chọn ít nhất một vai trò.");
      }
      const result = await api("save", { revision, kind, id: row?.id, data });
      if (!row && kind === "project" && data.parent_id) expandedProjects.add(data.parent_id);
      return { message: result.event ? "Đã lưu thay đổi." : "Nội dung đã được lưu.", refresh: true,
        highlight: kind === "project" && result.event ? result.record.id : null };
    });
  if (kind === "project") toggleProjectSchedule($("#dialog-fields select[name=status]").value);
}

function toggleProjectSchedule(status) {
  const field = $("#project-schedule");
  field.hidden = !scheduledProjectStates.has(status);
  for (const input of field.querySelectorAll("input, textarea")) input.disabled = field.hidden;
}

function editInherited(id) {
  const row = state.inherited.find((item) => item.id === id);
  if (!row) return;
  const { project_id, progress } = row.data;
  const revision = state.revision;
  openDialog("Sửa tiến độ kế thừa",
    `<div class="form-stack"><p><strong>${esc(row.data.name)}</strong></p>${progressInput(progress)}</div>`,
    async (form) => {
      await api("save", { revision, kind: "inherited_progress", id: row.override_id,
        data: { project_id, source_id: row.source_id, progress: Number(formValue(form, "progress")) } });
      return { message: "Đã lưu tiến độ.", refresh: true };
    });
}

function confirmRecord(id, action) {
  const row = byId.get(id);
  if (!row) return;
  const revision = state.revision;
  const descriptions = { close: "Trạng thái dự án sẽ chuyển thành Tắt server, ngưng vận hành. Các dự án con giữ trạng thái riêng.",
    reopen: "Dự án sẽ chuyển sang Đang thực hiện.", delete: "Có thể khôi phục bản ghi trong Log." };
  const title = action === "close" ? "Đánh dấu dự án ngưng vận hành" : `${actionNames[action]} ${labels[row.kind].toLocaleLowerCase("vi")}`;
  openDialog(title,
    `<p><strong>${esc(recordName(row))}</strong></p><p class="muted">${descriptions[action]}</p>`, async () => {
      const result = await api("action", { id, action, revision });
      return { message: result.event ? "Đã lưu thay đổi." : "Trạng thái đã được lưu.", refresh: true,
        go: row.kind === "person" && action === "delete" ? "#/people" : undefined };
    });
}

function confirmPurge(id, kind) {
  const row = byId.get(id);
  if (row?.kind !== kind) return;
  const revision = state.revision;
  const project = kind === "project";
  const label = project ? "dự án" : "nhân sự";
  const scope = project ? "cùng các mục tiêu, rủi ro, phân công, đánh giá, cột mốc và lịch sử của dự án" : "và các mốc thay đổi của hồ sơ";
  openDialog(`Xóa hẳn ${label}`,
    `<div class="form-stack"><p class="error-box"><strong>${esc(row.data.name)}</strong> sẽ bị xóa vĩnh viễn ${scope}.</p>
      <label class="check"><input type="checkbox" name="confirmed" required>Tôi xác nhận xóa hẳn ${project ? "dự án" : "hồ sơ"} này</label></div>`, async (form) => {
      await api(`${kind}/purge`, { id, revision, confirmed: form.has("confirmed") });
      return { message: project ? "Đã xóa hẳn dự án." : "Đã xóa hẳn hồ sơ nhân sự.", refresh: true,
        go: project ? "#/projects" : row.deleted ? undefined : "#/people" };
    }, "Xóa hẳn", true);
}

function chooseAssignment({ person, project, action }) {
  const transferring = action === "transfer";
  const rows = dateSorted(relevant(project, "assignment").filter(({ data }) => data.person_id === person))
    .sort((a, b) => assignmentPhase(a.data) - assignmentPhase(b.data));
  const choices = new Map();
  for (const { id, data } of rows) {
    if (transferring && assignmentPhase(data) === 2) continue;
    const key = transferring ? id : `${data.start}/${data.end ?? ""}`;
    if (!choices.has(key)) choices.set(key, { id, period: assignmentPeriod(data), roles: [] });
    choices.get(key).roles.push(roles[data.role]);
  }
  const open = (id) => transferring ? transferForm(id) : recordForm({ id });
  if (!choices.size) return;
  if (choices.size === 1) {
    open(choices.values().next().value.id);
    return;
  }
  const options = Object.fromEntries([...choices.values()].map(({ id, period, roles }) =>
    [id, `${roles.join(", ")} · ${period}`]));
  const label = transferring ? "Vai trò và kỳ điều chuyển" : "Kỳ phân công cần sửa";
  openDialog(transferring ? "Chọn vai trò điều chuyển" : "Chọn kỳ phân công",
    `<div class="form-stack"><p><strong>${esc(name(person))}</strong></p>
      ${select(label, "assignment_id", options, "", "Chọn phân công", true)}</div>`,
    async (form) => ({ next: () => open(formValue(form, "assignment_id")) }), "Tiếp tục");
}

function transferForm(id) {
  const a = byId.get(id)?.data;
  if (!a) return;
  const destinations = projectOptions((row) => row.id !== a.project_id && !inactiveProjectStates.has(row.data.status));
  if (!Object.keys(destinations).length) {
    toast("Hãy tạo hoặc mở một dự án đích để điều chuyển.", true);
    return;
  }
  const revision = state.revision;
  openDialog("Điều chuyển nhân sự",
    `<div class="form-stack"><p class="info-box">${esc(name(a.person_id))} · ${roles[a.role]} · ${esc(name(a.project_id))}</p>
      <div class="form-grid">${select("Hình thức", "mode", { temporary: "Tạm thời", permanent: "Lâu dài" }, "temporary")}
      ${select("Dự án đích", "project_id", destinations, "", "Chọn dự án đích", true)}
      ${select("Vai trò tại dự án đích", "role", roles, a.role)}
      ${input("Ngày chuyển", "start", a.start > state.today ? a.start : state.today, { type: "date", min: a.start, required: true })}
      <div id="return-date">${input("Ngày quay lại", "end", "", { type: "date", required: true },
        "Từ ngày này, phân công tại dự án gốc tiếp tục.")}</div>
      ${textarea("Lý do / ghi chú", "note", "", 10000)}</div></div>`, async (form) => {
      const mode = formValue(form, "mode");
      await api("transfer", { revision, id, mode, project_id: formValue(form, "project_id"),
        role: formValue(form, "role"), start: formValue(form, "start"), note: formValue(form, "note"),
        end: mode === "temporary" ? formValue(form, "end") : null });
      return { message: "Đã lưu điều chuyển nhân sự.", refresh: true };
    });
}

function confirmUndo(id) {
  const revision = state.revision;
  openDialog("Hoàn tác thay đổi", '<p>Công cụ sẽ khôi phục dữ liệu trước mốc đã chọn và ghi thêm một sự kiện vào lịch sử.</p>', async () => {
    await api("undo", { revision, id });
    return { message: "Đã khôi phục dữ liệu.", refresh: true };
  });
}

function importDialog() {
  const revision = state.revision;
  openDialog("Nhập và ghi đè dữ liệu",
    `<div class="form-stack"><p class="info-box">Toàn bộ dự án, nhân sự và lịch sử sẽ được thay thế bằng nội dung tệp. Công cụ lưu bản sao trước khi ghi đè.</p>
    <label class="control">Chọn bản sao JSON<input type="file" name="snapshot" required accept="application/json,.json"></label>
    <label class="check"><input type="checkbox" required>Tôi xác nhận ghi đè toàn bộ dữ liệu</label></div>`, async (form) => {
      const snapshot = await readJSON(form.get("snapshot"));
      const result = await api("import", { snapshot, revision });
    if (backupSettings?.cloud) await loadBackup();
      return { message: `Đã nhập dữ liệu. Bản sao trước khi nhập nằm tại ${result.preserved}`, refresh: true };
    }, "Lưu và ghi đè");
}

async function readJSON(file) {
  if (file.size >= 127 * 1024 * 1024) throw new Error("Tệp quá lớn để nhập.");
  try {
    return JSON.parse(await file.text());
  } catch {
    throw new Error("Tệp đã chọn không chứa JSON hợp lệ.");
  }
}

function showError(element, error) {
  element.textContent = error.message;
  element.hidden = false;
}

async function download(path, payload, fallback) {
  const response = await api(path, payload, true);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition"))?.[1] || fallback;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const commands = {
  cancel: () => requestEditorClose(),
  edit: recordForm,
  "choose-assignment": chooseAssignment,
  "quick-edit-project": ({ id }) => quickEditProject(id),
  "edit-workload": editWorkloadSettings,
  "reset-workload-fields": () => {
    for (const [key, value] of Object.entries(state.portfolio.workload_settings.defaults)) {
      dialogForm.elements.namedItem(key).value = value;
    }
  },
  "pin-project": ({ id }) => toggleProjectPin(id),
  "preview-project": ({ id }) => showProjectPreview(id),
  "record-action": ({ id, action }) => confirmRecord(id, action),
  "purge-person": ({ id }) => confirmPurge(id, "person"),
  "purge-project": ({ id }) => confirmPurge(id, "project"),
  "edit-inherited": ({ id }) => editInherited(id),
  undo: ({ id }) => confirmUndo(id),
  transfer: ({ id }) => transferForm(id),
  "reload-backup": loadBackup,
  "run-backup": async () => {
    try {
      const result = await api("backup/run", {});
      toast(`Đã sao lưu tại ${result.location}`);
    } finally {
      await loadBackup();
    }
  },
  "connect-drive": async () => {
    const result = await api("drive/start", {});
    location.assign(result.url);
  },
  "disconnect-drive": () => {
    const revision = backupSettings.revision;
    openDialog("Gỡ cấu hình Google Drive", "<p>Thông tin kết nối Drive sẽ được gỡ khỏi máy này. Các tệp đã sao lưu vẫn nằm trong My Drive.</p>", async () => {
      backupSettings = await api("drive/disconnect", { revision });
      return { message: "Đã gỡ cấu hình Google Drive." };
    });
  },
  "export-data": () => download("export", undefined, "cto-workspace.json"),
  "export-previous-data": () => download("backup/export", undefined, "truoc-nhap.json"),
  "import-data": importDialog,
};

document.addEventListener("click", async (event) => {
  const noteToggle = event.target.closest("[data-note-toggle]");
  if (noteToggle) {
    const expanded = noteToggle.getAttribute("aria-expanded") === "true";
    const note = document.getElementById(noteToggle.getAttribute("aria-controls"));
    noteToggle.setAttribute("aria-expanded", String(!expanded));
    note.classList.toggle("is-expanded", !expanded);
    noteToggle.textContent = expanded ? "Xem thêm" : "Thu gọn";
    syncProjectNote(note);
    return;
  }
  const target = event.target.closest("button[data-command]");
  if (!target || !Object.hasOwn(commands, target.dataset.command)) return;
  target.disabled = true;
  try {
    await commands[target.dataset.command](target.dataset);
  } catch (error) {
    toast(error.message, true);
  } finally {
    target.disabled = false;
  }
});

function isDialogBackdrop(event, modal) {
  if (event.target !== modal) return false;
  const { left, right, top, bottom } = modal.getBoundingClientRect();
  return event.clientX < left || event.clientX >= right || event.clientY < top || event.clientY >= bottom;
}

for (const modal of [dialog, previewDialog, discardDialog]) {
  let pressedBackdrop = false;
  modal.addEventListener("pointerdown", (event) => {
    pressedBackdrop = isDialogBackdrop(event, modal);
  });
  modal.addEventListener("click", (event) => {
    const dismiss = pressedBackdrop && isDialogBackdrop(event, modal);
    pressedBackdrop = false;
    if (dismiss) {
      if (modal === dialog) requestEditorClose();
      else modal.close();
    }
  });
}

dialog.addEventListener("cancel", (event) => {
  event.preventDefault();
  requestEditorClose();
});

discardDialog.addEventListener("close", () => {
  if (discardDialog.returnValue === "discard") {
    dialog.close();
    afterDiscard?.();
  }
  afterDiscard = undefined;
});

dialogForm.addEventListener("input", (event) => {
  const field = event.target;
  if (field.name === "name") showPersonMatches(field.value);
  if (field.id === "progress-range") {
    $("input[name=progress]", dialogForm).value = field.value;
  } else if (field.name === "progress" && Number.isFinite(field.valueAsNumber)) {
    $("#progress-range", dialogForm).value = field.value;
  }
});

dialogForm.addEventListener("click", (event) => {
  const match = event.target.closest("a[data-person-match]");
  if (match && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
    event.preventDefault();
    requestEditorClose(() => { location.href = match.href; });
  }
});

dialogForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submit = $("#dialog-submit");
  const form = new FormData(dialogForm);
  const enabled = [...dialogForm.elements].filter((field) => !field.disabled);
  enabled.forEach((field) => { field.disabled = true; });
  $("#dialog-error").hidden = true;
  try {
    const result = await dialogAction(form);
    dialog.close();
    if (result.next) {
      result.next();
      return;
    }
    if (result.refresh) await refresh();
    if (result.go && location.hash !== result.go) location.hash = result.go;
    else {
      render();
      if (result.highlight) highlightProject(result.highlight);
    }
    toast(result.message);
  } catch (error) {
    if (dialog.open) showError($("#dialog-error"), error);
    else toast(error.message, true);
  } finally {
    enabled.forEach((field) => { field.disabled = false; });
    submit.disabled = false;
  }
});

content.addEventListener("input", (event) => {
  if (event.target.id !== "project-query") return;
  projectFilter.query = event.target.value;
  updateProjectTree();
});

content.addEventListener("click", (event) => {
  const toggle = event.target.closest("[data-project-branch], #toggle-all-projects");
  if (!toggle) return;
  if (toggle.id === "toggle-all-projects") {
    for (const branch of content.querySelectorAll("[data-project-branch]")) {
      setProjectBranch(branch, toggle.dataset.expand === "true");
    }
  } else {
    setProjectBranch(toggle, toggle.getAttribute("aria-expanded") !== "true");
  }
  syncProjectTreeToggle();
});

content.addEventListener("pointerover", (event) => {
  const trigger = event.target.closest(".document-action");
  if (trigger && event.pointerType !== "touch") showProjectPreviewTooltip(trigger);
});

content.addEventListener("pointerout", (event) => {
  if (previewTrigger?.contains(event.target)) schedulePreviewTooltipHide(event.relatedTarget);
});

content.addEventListener("focusin", (event) => {
  if (event.target.matches(".document-action")) showProjectPreviewTooltip(event.target);
});

content.addEventListener("focusout", (event) => {
  if (event.target === previewTrigger) schedulePreviewTooltipHide(event.relatedTarget);
});

previewTooltip.addEventListener("pointerenter", () => clearTimeout(previewHideTimer));
previewTooltip.addEventListener("pointerleave", (event) => schedulePreviewTooltipHide(event.relatedTarget));
document.addEventListener("pointerdown", (event) => {
  if (previewTrigger && !previewTrigger.contains(event.target) && !previewTooltip.contains(event.target)) {
    hideProjectPreviewTooltip();
  } else if (previewTooltip.contains(event.target)) {
    clearTimeout(previewHideTimer);
  }
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") hideProjectPreviewTooltip();
});
window.addEventListener("scroll", () => {
  if (!hasPreviewSelection()) hideProjectPreviewTooltip();
}, { capture: true, passive: true });
window.addEventListener("resize", hideProjectPreviewTooltip);

previewDialog.addEventListener("close", () => {
  const note = $("#preview-project-note");
  if (note) projectNoteObserver.unobserve(note);
});

content.addEventListener("dragstart", (event) => {
  const project = event.target.closest("[data-project-drag]");
  if (!project) return;
  draggedProjectId = project.dataset.projectDrag;
  event.dataTransfer.effectAllowed = "move";
  event.dataTransfer.setData("application/x-cto-project", draggedProjectId);
});

content.addEventListener("dragover", (event) => {
  if (!draggedProjectId) return;
  const target = projectDropZone(event.target);
  setProjectDropTarget(target);
  if (target) {
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
  }
});

content.addEventListener("dragleave", (event) => {
  if (!projectDropTarget?.contains(event.relatedTarget)) setProjectDropTarget(null);
});

content.addEventListener("drop", (event) => {
  if (!draggedProjectId) return;
  event.preventDefault();
  const id = draggedProjectId;
  const target = projectDropZone(event.target);
  clearProjectDrag();
  if (target) confirmProjectMove(id, target.dataset.projectRow || null);
});

content.addEventListener("dragend", clearProjectDrag);

document.addEventListener("change", (event) => {
  const field = event.target;
  if (field.id === "project-status") {
    projectFilter.status = field.value;
    updateProjectTree();
  }
  if (field.id.startsWith("history-")) {
    historyFilter[field.id.slice("history-".length)] = field.value;
    const items = $("#history-items");
    items.innerHTML = filteredHistory(items.dataset.project);
  }
  if (field.form === dialogForm && field.name === "status" && $("#project-schedule")) {
    toggleProjectSchedule(field.value);
  }
  if (field.form?.id === "dialog-form" && field.name === "mode") {
    const show = field.value === "temporary";
    $("#return-date").hidden = !show;
    $("input[name=end]", dialogForm).required = show;
  }
  if (field.form?.id === "report-form" && field.name === "scope") {
    $("#report-projects").hidden = field.value !== "projects";
    $("#report-person").hidden = field.value !== "people";
  }
  if (field.form?.id === "backup-form" && field.name === "destination") {
    $("#backup-folder").hidden = field.value !== "folder";
    $("#backup-drive").hidden = field.value !== "drive";
  }
});

content.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const data = new FormData(form);
  const submit = event.submitter;
  if (submit) submit.disabled = true;
  const errorBox = $(form.id === "report-form" ? "#report-error" : "#backup-error", form);
  errorBox.hidden = true;
  try {
    if (form.id === "report-form") {
      const scope = formValue(data, "scope");
      await download("report", { scope, projects: scope === "projects" ? data.getAll("projects") : [],
        children: data.has("children"), person: scope === "people" ? formValue(data, "person") || null : null }, "cto-bao-cao.xlsx");
      toast("Đã tạo báo cáo Excel.");
    } else {
      const destination = formValue(data, "destination");
      const file = data.get("client");
      const client = destination === "drive" && file?.size ? await readJSON(file) : null;
      backupSettings = await api("backup", { enabled: data.has("enabled"), destination,
        folder: formValue(data, "folder"), client, revision: backupSettings.revision });
      render();
      toast("Đã lưu cài đặt.");
    }
  } catch (error) {
    showError(errorBox, error);
  } finally {
    if (submit) submit.disabled = false;
  }
});

function route() {
  if (previewDialog.open) previewDialog.close();
  render();
  if (location.hash === "#/backup") loadBackup();
}
window.addEventListener("hashchange", () => {
  if (location.hash === "#content") return;
  route();
  window.scrollTo(0, 0);
  content.focus({ preventScroll: true });
});

(async () => {
  try {
    await refresh();
    route();
    const oauth = new URLSearchParams(location.search).get("drive");
    if (oauth) {
      history.replaceState(null, "", "#/backup");
      toast(oauth === "connected" ? "Đã kết nối Google Drive." : "Chưa kết nối được Google Drive. Xem cài đặt để thử lại.", oauth !== "connected");
    }
  } catch (error) {
    content.innerHTML = `<p class="error-box">${esc(error.message || "Không đọc được dữ liệu.")}</p>`;
  }
})();
