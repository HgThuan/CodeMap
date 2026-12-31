"""Generator for `.ai-context/00-overview.md` (1-page jargon-free overview for Non-Tech & PM)."""

from __future__ import annotations

import re

from arch_lens.generators.humanizer import HumanArchitectureView
from arch_lens.generators.manual_blocks import (
    MANUAL_END_TAG,
    MANUAL_START_TAG,
    render_manual_section,
)

_EXEC_PLACEHOLDER = (
    "- Mô tả ngắn mục tiêu kinh doanh của dự án, người dùng mục tiêu, "
    "và các lưu ý quan trọng cho người mới đọc.\n"
    "- Nội dung trong vùng này luôn được giữ nguyên mỗi khi chạy lại `arch-lens sync`."
)


def _mid(prefix: str, raw: str) -> str:
    return f"{prefix}_{re.sub(r'[^a-zA-Z0-9_]', '_', raw)}"


def _esc(text: str) -> str:
    return text.replace('"', "'").replace("\n", " ")


def render_executive_overview(
    view: HumanArchitectureView,
    existing_content: str | None = None,
) -> str:
    """Render 1-page non-tech friendly `00-overview.md` with 0 code paths & 0 technical jargon."""
    total_features = sum(c.feature_count for c in view.capabilities)
    danger_cnt = sum(1 for h in view.health_cards if h.level == "danger")
    warn_cnt = sum(1 for h in view.health_cards if h.level == "warning")

    health_str = (
        f"🔴 Cần xử lý ({danger_cnt} rủi ro cao)"
        if view.overall_health == "danger"
        else (
            f"🟡 Cần lưu ý ({warn_cnt} điểm chú ý)"
            if view.overall_health == "warning"
            else "🟢 Ổn định"
        )
    )

    lines: list[str] = [
        f"# Tổng Quan Hệ Thống — {view.project_title}",
        "",
        "> **Tài liệu dành cho mọi đối tượng (PM, BA, Sếp, Dev mới)** — "
        "Trình bày bức tranh nghiệp vụ bằng ngôn ngữ dễ hiểu. "
        "Để xem bản đồ tương tác trực quan, mở trực tiếp file "
        "`.ai-context/architecture-map.html` bằng trình duyệt.",
        "",
        f"- **Mô tả nhanh:** {view.project_summary}",
        f"- **Phong cách tổ chức:** {view.architecture_label}",
        f"- **Quy mô:** **{len(view.capabilities)}** nhóm chức năng · "
        f"**{total_features}** luồng hoạt động · "
        f"**{len(view.resources)}** dữ liệu & kết nối ngoài",
        f"- **Tình trạng sức khỏe:** {health_str}",
        "",
        "## 1. Bức Tranh Tổng Thể (3 Cột: Đầu Vào → Chức Năng → Dữ Liệu)",
        "",
        "```mermaid",
        "flowchart LR",
    ]

    if view.inputs:
        lines.append('    subgraph Input["1. Nguồn gọi vào"]')
        for inp in view.inputs:
            lbl = _esc(f"{inp.icon} {inp.title} ({inp.count})")
            lines.append(f'        {_mid("IN", inp.id)}["{lbl}"]')
        lines.append("    end")

    if view.capabilities:
        lines.append('    subgraph Core["2. Hệ thống làm gì?"]')
        for cap in view.capabilities[:12]:
            cnt_txt = f" ({cap.feature_count} chức năng)" if cap.feature_count else ""
            lbl = _esc(f"{cap.icon} {cap.title}{cnt_txt}")
            lines.append(f'        {_mid("CAP", cap.id)}["{lbl}"]')
        lines.append("    end")

    if view.resources:
        lines.append('    subgraph Out["3. Dữ liệu & Kết nối ngoài"]')
        for res in view.resources[:12]:
            lbl = _esc(f"{res.icon} {res.title}")
            lines.append(f'        {_mid("RES", res.id)}["{lbl}"]')
        lines.append("    end")

    shown_cap_ids = {c.id for c in view.capabilities[:12]}
    shown_res_ids = {r.id for r in view.resources[:12]}

    for inp in view.inputs:
        for cid in inp.connected_capabilities:
            if cid in shown_cap_ids:
                lines.append(f"    {_mid('IN', inp.id)} --> {_mid('CAP', cid)}")

    for cap in view.capabilities[:12]:
        for rid in cap.resource_ids:
            if rid in shown_res_ids:
                lines.append(f"    {_mid('CAP', cap.id)} --> {_mid('RES', rid)}")

    lines.extend(["```", ""])

    # Section 2: Plain-language Feature Catalog
    lines.extend(
        [
            "## 2. Hệ Thống Hiện Có Những Chức Năng Nào?",
            "",
            "| Nhóm chức năng | Hoạt động chính | Dữ liệu & Kết nối liên quan |",
            "| :--- | :--- | :--- |",
        ]
    )
    res_title_by_id = {r.id: f"{r.icon} {r.title}" for r in view.resources}
    for cap in view.capabilities:
        if cap.features:
            actions = ", ".join(f.title for f in cap.features[:3])
            if len(cap.features) > 3:
                actions += f" *(+{len(cap.features) - 3} chức năng khác)*"
        else:
            actions = cap.summary
        res_str = (
            ", ".join(res_title_by_id[r] for r in cap.resource_ids[:3] if r in res_title_by_id)
            or "Xử lý nội bộ"
        )
        lines.append(f"| **{cap.icon} {cap.title}** | {actions} | {res_str} |")

    lines.extend(["", "## 3. Sức Khỏe Hệ Thống & Điểm Cần Lưu Ý", ""])
    level_icon = {"danger": "🔴", "warning": "🟡", "ok": "🟢"}
    for card in view.health_cards:
        lines.append(f"- {level_icon[card.level]} **{card.title}** — {card.plain_explanation}")

    lines.extend(["", "## 4. Ghi Chú Nghiệp Vụ (Tùy Chỉnh Cho Team / Sếp)", ""])
    if existing_content:
        lines.append(render_manual_section(existing_content))
    else:
        lines.append(f"{MANUAL_START_TAG}\n{_EXEC_PLACEHOLDER}\n{MANUAL_END_TAG}")
    lines.append("")
    return "\n".join(lines)
