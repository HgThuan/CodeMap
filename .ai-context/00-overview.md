# Tổng Quan Hệ Thống — Codemap

> **Tài liệu dành cho mọi đối tượng (PM, BA, Sếp, Dev mới)** — Trình bày bức tranh nghiệp vụ bằng ngôn ngữ dễ hiểu. Để xem bản đồ tương tác trực quan, mở trực tiếp file `.ai-context/architecture-map.html` bằng trình duyệt.

- **Mô tả nhanh:** Hệ thống gồm 5 nhóm chức năng với 9 luồng xử lý chính và 3 dịch vụ/kết nối hỗ trợ.
- **Phong cách tổ chức:** Kiến trúc tách lớp chuẩn (Tách biệt Giao diện tiếp nhận, Logic lõi & Hạ tầng)
- **Quy mô:** **5** nhóm chức năng · **9** luồng hoạt động · **3** dữ liệu & kết nối ngoài
- **Tình trạng sức khỏe:** 🟡 Cần lưu ý (2 điểm chú ý)

## 1. Bức Tranh Tổng Thể (3 Cột: Đầu Vào → Chức Năng → Dữ Liệu)

```mermaid
flowchart LR
    subgraph Input["1. Nguồn gọi vào"]
        IN_in_cli["⌨️ Lệnh vận hành (CLI) (4)"]
        IN_in_mcp["🤖 Trợ lý AI (MCP) (5)"]
    end
    subgraph Core["2. Hệ thống làm gì?"]
        CAP_cap_export["📊 Export (1 chức năng)"]
        CAP_cap_init["⚙️ Init (1 chức năng)"]
        CAP_cap_mcpserver["🔌 McpServer (5 chức năng)"]
        CAP_cap_serve["🔌 Serve (1 chức năng)"]
        CAP_cap_sync["🔍 Sync (1 chức năng)"]
    end
    subgraph Out["3. Dữ liệu & Kết nối ngoài"]
        RES_res_ext_tree_sitter["☁️ Bộ phân tích cú pháp mã nguồn"]
        RES_res_ext_networkx["☁️ Bộ tính toán đồ thị phụ thuộc"]
        RES_res_storage_files["📁 Hệ thống tệp & Tài liệu đầu ra"]
    end
    IN_in_cli --> CAP_cap_export
    IN_in_cli --> CAP_cap_init
    IN_in_cli --> CAP_cap_serve
    IN_in_cli --> CAP_cap_sync
    IN_in_mcp --> CAP_cap_mcpserver
    CAP_cap_export --> RES_res_ext_networkx
    CAP_cap_export --> RES_res_storage_files
    CAP_cap_init --> RES_res_storage_files
    CAP_cap_mcpserver --> RES_res_ext_networkx
    CAP_cap_mcpserver --> RES_res_storage_files
    CAP_cap_serve --> RES_res_storage_files
    CAP_cap_sync --> RES_res_ext_networkx
    CAP_cap_sync --> RES_res_ext_tree_sitter
    CAP_cap_sync --> RES_res_storage_files
```

## 2. Hệ Thống Hiện Có Những Chức Năng Nào?

| Nhóm chức năng | Hoạt động chính | Dữ liệu & Kết nối liên quan |
| :--- | :--- | :--- |
| **📊 Export** | Export `.ai-context/` as a single Markdown file or interactive visual HTML map | ☁️ Bộ tính toán đồ thị phụ thuộc, 📁 Hệ thống tệp & Tài liệu đầu ra |
| **⚙️ Init** | Initialize `.arch-lens.yaml` and `CLAUDE.md` onboarding template | 📁 Hệ thống tệp & Tài liệu đầu ra |
| **🔌 McpServer** | Cung cấp thông tin: Get system overview, Get Business Domain Catalog (Core vs Shared files) and Annotated Physical Tree, Analyze blast radius (dependents, risk, DI bindings, flows, smells) before editing *(+2 chức năng khác)* | ☁️ Bộ tính toán đồ thị phụ thuộc, 📁 Hệ thống tệp & Tài liệu đầu ra |
| **🔌 Serve** | Start the FastMCP server over stdio (stdout strictly reserved for JSON-RPC) | 📁 Hệ thống tệp & Tài liệu đầu ra |
| **🔍 Sync** | Scan codebase and update `.ai-context/` architecture artifacts | ☁️ Bộ tính toán đồ thị phụ thuộc, ☁️ Bộ phân tích cú pháp mã nguồn, 📁 Hệ thống tệp & Tài liệu đầu ra |

## 3. Sức Khỏe Hệ Thống & Điểm Cần Lưu Ý

- 🟡 **Có 2 thành phần dùng chung giữa các nghiệp vụ** — Các nhóm (McpServer & Serve) đang chia sẻ chung một số phần xử lý. Khi sửa một nghiệp vụ cần kiểm tra chéo để tránh ảnh hưởng nghiệp vụ còn lại.
- 🟡 **10 thành phần nền tảng có sức ảnh hưởng lớn** — Đây là các thành phần lõi được rất nhiều chức năng khác phụ thuộc vào. Bất kỳ thay đổi nào ở đây đều cần kiểm thử rộng toàn hệ thống.
- 🟢 **Cấu trúc tách bạch, không có vòng phụ thuộc rối** — Các bộ phận trong hệ thống liên kết theo một chiều rõ ràng, thuận lợi cho việc bảo trì và mở rộng tính năng mới.
- 🟢 **Chưa phát hiện xung đột ghi dữ liệu đồng thời** — Không có bảng dữ liệu nào bị nhiều luồng chạy song song tranh chấp ghi thiếu kiểm soát.

## 4. Ghi Chú Nghiệp Vụ (Tùy Chỉnh Cho Team / Sếp)

<!-- MANUAL:START -->
- Mô tả ngắn mục tiêu kinh doanh của dự án, người dùng mục tiêu, và các lưu ý quan trọng cho người mới đọc.
- Nội dung trong vùng này luôn được giữ nguyên mỗi khi chạy lại `arch-lens sync`.
<!-- MANUAL:END -->
