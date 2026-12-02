# HW05 – Kiểm thử Hiệu năng (Performance Testing)

- **Môn học:** Kiểm thử phần mềm (Software Testing)
- **Mã bài tập:** HW05-AI
- **Sinh viên thực hiện:** `Nguyễn Ngọc Đại` — MSSV: `23120226`
- **Hệ thống được kiểm thử (SUT):** EShop (`http://localhost:3000`) — [eshop-sut](https://github.com/ttbhanh/eshop-sut)
- **Kho GitHub công khai:** https://github.com/nndai/HW05_AI_Performance
- **Video Demo (YouTube Unlisted, ≥ 6 phút):** https://youtu.be/DAvh_OokFVM
- **Video Demo Agent Skill (YouTube Unlisted):** https://youtu.be/ghvZ1EPDNMA

---

## 1. Báo cáo tóm tắt kiểm thử (Test Summary)

| Hạng mục | Nội dung |
| :--- | :--- |
| **Luồng E2E kiểm thử** | Admin quản lý danh mục: Đăng nhập → Xem danh sách danh mục → Tạo danh mục → Sửa danh mục → Xóa danh mục |
| **Các nhóm endpoint đã bao phủ** | **Auth-heavy** (`POST /api/login`, JWT `authenticateToken`), **Read-heavy** (`GET /api/categories`), **Transactional** (`POST` / `PUT` / `DELETE /api/categories`) |
| **Ánh xạ FR (SRS/Đề bài)** | `FR-02` (Đăng nhập & khóa tài khoản), `FR-12` (Kiểm soát truy cập), `FR-14` (Quản lý danh mục CRUD) |
| **Các kịch bản đã chạy** | `[x] Load (3p)` / `[x] Stress (4p)` / `[x] Spike (1.5p)` / `[x] Endurance (12p)` |
| **Ngưỡng chịu tải bền bỉ (Endurance threshold)** | `19.12 RPS` toàn phiên (`~19.8–20.2 RPS` ổn định), `p95 = 16 ms`, `p99 = 21 ms`, `Max = 41 ms`, `0.00%` lỗi (`13,719` samples), `node` CPU `0.5%`, RAM `37.2 MB` (Task Manager, không memory leak) |
| **Số lượng lỗi / vấn đề hiệu năng** | `2` vấn đề đã ghi nhận lên GitHub Issues: [Issue #1 (FR-02 khóa sau 2 lần sai)](https://github.com/nndai/HW05_AI_Performance/issues/1) & [Issue #2 (Stress vượt SLA 500 ms từ ~124 VUs)](https://github.com/nndai/HW05_AI_Performance/issues/2) |
| **Video Demo** | JMeter E2E: https://youtu.be/DAvh_OokFVM \| Agent Skill: https://youtu.be/ghvZ1EPDNMA |

---

## 2. Bảng Tự Đánh Giá (Assessment Template)

| STT | Tiêu chí | Điểm tối đa | Điểm tự đánh giá |
| :---: | :--- | :---: | :---: |
| **1** | Task 1 — Load testing | 30 | `30` |
| **2** | Task 1 — Stress testing | 20 | `20` |
| **3** | Task 1 — Spike testing | 20 | `20` |
| **4** | Task 2 — AI analysis + misinterpretation hunt (kèm giá trị đúng từ log thô) | 10 | `10` |
| **5** | Task 3 — Đề xuất Continuous Performance Testing (G9.6) | 10 | `10` |
| **6** | Agent Skills | 10 | `10` |
| | **Tổng cộng** | **100** | **`100`** |

---

## 3. Danh mục tài liệu nộp bài (Deliverables Checklist)

- [x] `README.md` — Bảng tự đánh giá và báo cáo tóm tắt
- [x] `Report.md` & `Report.pdf` — Báo cáo kiểm thử hiệu năng chính
- [x] `prompt_log.md` — Nhật ký tương tác AI theo từng lượt (27 lượt)
- [x] `analyze_jtl.py` + `results/jtl_analysis.txt` — Script và output kiểm chứng raw `.jtl` cho Task 2
- [x] `.gitignore` — Cấu hình bỏ qua tệp tạm
- [x] Test plans (`23120226_Load_20261130.jmx`, `Stress`, `Spike`, `Endurance`) + dữ liệu CSV (`data/admin_categories.csv`)
- [x] 4 tệp log `.jtl` thô (`results/`) & 4 thư mục báo cáo HTML (`reports/`)
- [x] Ảnh chụp màn hình trình giám sát tài nguyên & báo cáo phần cứng (`evidence/hardware_dxdiag.png` và 4 ảnh `evidence/*_resource_monitor.png`)
- [x] AI Audit Report, AI Critique (273 từ), AI Disclosure & AI Privacy Checklist (`AI_Audit_Report`, `AI_Critique`, `AI_Disclosure`, `AI_Privacy_Checklist` — Markdown + PDF)
- [x] `git_commit_log.txt` — Nhật ký Git commit (xuất sau commit cuối)
- [x] Báo cáo lỗi / vấn đề hiệu năng (`bug_reports.md`, [Issue #1](https://github.com/nndai/HW05_AI_Performance/issues/1), [Issue #2](https://github.com/nndai/HW05_AI_Performance/issues/2) + ảnh trong `evidence/github_issues/`)
- [x] Mã nguồn Agent Skill (`agent-skill/perf-testing-workflow/`) + link video minh họa
