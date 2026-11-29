# HW05 – Kiểm thử Hiệu năng (Performance Testing)

- **Môn học:** Kiểm thử phần mềm (Software Testing)
- **Mã bài tập:** HW05-AI
- **Sinh viên thực hiện:** `[Họ và tên]` — MSSV: `[StudentID]`
- **Hệ thống được kiểm thử (SUT):** EShop (`http://localhost:3000`) — [eshop-sut](https://github.com/ttbhanh/eshop-sut)
- **Kho GitHub công khai:** `[Điền link GitHub repository]`
- **Video Demo (YouTube Unlisted, ≥ 6 phút):** `[Điền link YouTube]`
- **Video Demo Agent Skill (YouTube Unlisted):** `[Điền link YouTube]`

---

## 1. Báo cáo tóm tắt kiểm thử (Test Summary)

| Hạng mục | Nội dung |
| :--- | :--- |
| **Luồng E2E kiểm thử** | Admin quản lý danh mục: Đăng nhập → Xem danh sách danh mục → Tạo danh mục → Sửa danh mục → Xóa danh mục |
| **Các nhóm endpoint đã bao phủ** | **Auth-heavy** (`POST /api/login`, JWT `authenticateToken`), **Read-heavy** (`GET /api/categories`), **Transactional** (`POST` / `PUT` / `DELETE /api/categories`) |
| **Ánh xạ FR (SRS/Đề bài)** | `FR-02` (Đăng nhập & khóa tài khoản), `FR-12` (Kiểm soát truy cập), `FR-14` (Quản lý danh mục CRUD) |
| **Các kịch bản đã chạy** | `[ ] Load` / `[ ] Stress` / `[ ] Spike` / `[ ] Endurance (10–15 phút)` |
| **Ngưỡng chịu tải bền bỉ (Endurance threshold)** | `[Cập nhật sau khi chạy Endurance test: Max stable RPS, p95/p99, Error rate, RAM/CPU ceiling]` |
| **Số lượng lỗi / vấn đề hiệu năng** | `[Cập nhật số lượng & link GitHub Issues]` |
| **Video Demo** | `[Điền link YouTube Unlisted]` |

---

## 2. Bảng Tự Đánh Giá (Assessment Template)

| STT | Tiêu chí | Điểm tối đa | Điểm tự đánh giá |
| :---: | :--- | :---: | :---: |
| **1** | Task 1 — Load testing | 30 | `[...]` |
| **2** | Task 1 — Stress testing | 20 | `[...]` |
| **3** | Task 1 — Spike testing | 20 | `[...]` |
| **4** | Task 2 — AI analysis + misinterpretation hunt (kèm giá trị đúng từ log thô) | 10 | `[...]` |
| **5** | Task 3 — Đề xuất Continuous Performance Testing (G9.6) | 10 | `[...]` |
| **6** | Agent Skills | 10 | `[...]` |
| | **Tổng cộng** | **100** | **`[...]`** |

---

## 3. Danh mục tài liệu nộp bài (Deliverables Checklist)

- [x] `README.md` — Bảng tự đánh giá và báo cáo tóm tắt
- [x] `Report.md` *(sẽ xuất `Report.pdf` khi nộp)* — Báo cáo kiểm thử hiệu năng chính
- [x] `prompt_log.md` — Nhật ký tương tác AI theo từng lượt
- [x] `.gitignore` — Cấu hình bỏ qua tệp tạm
- [ ] Test plans (`{StudentID}_Load_{YYYYMMDD}`, `Stress`, `Spike`) + dữ liệu CSV
- [ ] 3 tệp log `.jtl` thô & 3 thư mục báo cáo HTML (cùng kết quả Endurance test)
- [ ] Ảnh chụp màn hình trình giám sát tài nguyên & báo cáo phần cứng (`dxdiag`)
- [ ] AI Audit Report & AI Critique (200–300 từ, Markdown + PDF)
- [ ] `git_commit_log.txt` — Nhật ký Git commit
- [ ] Báo cáo lỗi / vấn đề hiệu năng (GitHub Issues + ảnh chụp, nếu có)
- [ ] Mã nguồn Agent Skill + link video minh họa
