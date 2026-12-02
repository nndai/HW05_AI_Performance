**Khoa Công nghệ Thông tin (FIT) – Trường Đại học Khoa học Tự nhiên (HCMUS)**

**CS423 / CSC13003 – Kiểm chứng Phần mềm (AI-augmented · 2026)**

**CHÍNH SÁCH AI · BIỂU MẪU — 2026 v1.0**

# **Biểu mẫu Khai báo Sử dụng AI**

*Đính kèm cho mọi bài tập có dùng AI ở bất kỳ mức nào.*

*Tài liệu được biên soạn lại từ Med Kharbach, PhD (2026) — Mẫu Chính sách Sử dụng AI cho Giáo dục Đại học. Giấy phép CC BY-NC-SA 4.0. Phiên bản này được FIT@HCMUS điều chỉnh cho môn CS423 / CSC13003 Kiểm chứng Phần mềm.*

## **1. Thông tin Môn học & Sinh viên**

| Mục | Giá trị |
| :---- | :---- |
| **Môn học:** | CS423 / CSC13003 – Kiểm chứng Phần mềm |
| **Mã bài tập:** | HW05-AI |
| **Tên bài tập:** | Kiểm thử Hiệu năng (Performance Testing) — EShop |
| **Bloom-AI theo đề §8:** | G9.2 (Apply), G9.3 (Analyse), G9.4 (Collaborate), G9.6 (Disrupt) |
| **Ngày:** | 02/12/2026 |
| **Họ tên sinh viên:** | NGUYỄN NGỌC ĐẠI |
| **MSSV:** | 23120226 |

## **2. Câu hỏi Khai báo**

### **1. Công cụ AI đã dùng:**

- **Antigravity** (hỗ trợ khảo sát SUT, thiết kế & sửa test plan JMeter, chạy script phân tích log, tạo Agent Skill, đồng bộ tài liệu).
- **OpenCode (DeepSeek V4.1 Flash Free)** (hỗ trợ hoàn thiện Task 2, thiết kế Task 3 Continuous Performance Testing và rà soát chéo báo cáo).

### **2. Giai đoạn nào của bài tập có dùng AI:**

Đã sử dụng theo chiến lược AI-First từng bước ở các giai đoạn: khảo sát mã nguồn backend EShop, thiết kế luồng E2E và tham số tải, tạo dữ liệu CSV và 4 tệp `.jmx`, sinh script Python kiểm chứng raw `.jtl` (`analyze_jtl.py`, `parse_jtl.py`), phân tích log và đề xuất tối ưu (Task 2), soạn thảo mô hình Continuous Performance Testing + Mermaid flowchart + Trade-offs (Task 3), xây dựng Agent Skill (`perf-testing-workflow`) và biên tập báo cáo, biểu mẫu AI.

### **3. Prompt / nhiệm vụ chính cho AI:**

```text
đọc yêu cầu của bài hw5, đọc backend eshop-sut, thiết kế luồng e2e admin quản lý danh mục gồm login, xem danh mục, tạo, sửa, xóa danh mục, giải thích ngắn cách luồng này phủ đủ 3 nhóm auth-heavy, read-heavy, transactional và ánh xạ fr tương ứng
```

```text
đọc trực tiếp 4 file jtl thô trong thư mục results gồm load, stress, spike và endurance, chưa xem statistics json hay report md, tính và phân tích hiệu năng từng kịch bản, chỉ ra bottleneck và đề xuất ngưỡng sla cho từng nhóm endpoint
```

```text
viết script đọc trực tiếp 4 file jtl thô để kiểm chứng các chỉ số thật, trích dẫn giá trị đúng từ log thô đối chiếu với phân tích của ai để lập bảng săn lỗi hiểu sai và giải thích nguyên nhân, đọc server js và database js của eshop-sut để phân loại các đề xuất tối ưu thành feasible hoặc hallucinated có dẫn chứng code, điền vào mục 4 report md
```

```text
dựa trên cấu trúc repo eshop-sut và 4 kịch bản jmeter hiện có, thiết kế mô hình kiểm thử hiệu năng liên tục theo dõi commit của sut cho mục 5.1 report md, nêu rõ quy tắc quyết định khi nào bỏ qua hay chạy load, stress, spike, endurance theo git diff và cơ chế gắn cờ suy giảm p95 so với baseline
```

Nhật ký đầy đủ 27 lượt tương tác: [prompt_log.md](prompt_log.md).

### **4. Phần cụ thể AI đóng góp:**

AI hỗ trợ sinh cấu trúc `.jmx`, `admin_categories.csv`, bản phân tích log thô ban đầu (§4.1), 7 đề xuất tối ưu hóa, script `analyze_jtl.py` & `parse_jtl.py`, bản thảo Task 3 (§5.1–5.3), khung `SKILL.md` và biên tập trình bày báo cáo/biểu mẫu.

Sinh viên trực tiếp quyết định phạm vi không trùng nhóm, kiểm duyệt và yêu cầu sửa 5 lỗi trong `.jmx`, tự mở khóa WinNAT, tự chạy thực nghiệm toàn bộ 4 kịch bản trên máy cá nhân (`DESKTOP-P5540`) kèm quay video demo thuyết minh tiếng Việt và chụp ảnh Task Manager/`dxdiag`, tự tạo 2 GitHub Issues (`#1`, `#2`), tự đối chiếu phản biện săn lỗi AI (§4.2–4.3) và chịu hoàn toàn trách nhiệm về kết quả cuối cùng.

### **5. Cách tôi rà soát / chỉnh sửa / xác minh đầu ra AI:**

- Kiểm tra từng tệp `.jmx` bằng smoke test và đối chiếu trực tiếp với `eshop-sut/backend/server.js`, `database.js` và `package.json`.
- Dùng script độc lập (`analyze_jtl.py` và `parse_jtl.py`) tính lại toàn bộ chỉ số trực tiếp từ 4 tệp raw `.jtl` để bắt các sai lệch của AI (phân vị `statistics.json`, `AvgConn`, ghép nhầm cửa sổ thời gian với số VU, ngưỡng Transactional lạc quan).
- Đối chiếu từng đề xuất tối ưu của AI với đúng dòng code trong `server.js` và `database.js` để loại bỏ các đề xuất ảo giác (`cache jwt.verify`, `SQLite connection pool`).
- Chi tiết bảng kiểm toán từng nhóm artifact xem tại [AI_Audit_Report.md](AI_Audit_Report.md) và phần phản biện tại [AI_Critique.md](AI_Critique.md).

### **6. Trích dẫn (nếu môn yêu cầu):**

- [1] Google DeepMind, "Antigravity," công cụ AI hỗ trợ thiết kế, thực thi CLI và tổng hợp trong HW05; nhật ký chi tiết tại [prompt_log.md](prompt_log.md).
- [2] OpenCode / DeepSeek, "DeepSeek V4.1 Flash Free," công cụ AI hỗ trợ hoàn thiện Task 2, Task 3 và rà soát chéo trong HW05; nhật ký chi tiết tại [prompt_log.md](prompt_log.md).

## **3. Cam đoan Trung thực**

*Bằng việc ký tên dưới đây, tôi cam đoan thông tin khai báo ở trên là chính xác và đầy đủ. Tôi hiểu rằng việc không khai báo hoặc khai báo sai lệch về việc dùng AI sẽ bị coi là vi phạm liêm chính học thuật và có thể dẫn đến điểm 0 cho bài tập cùng việc bị chuyển lên hội đồng kỷ luật.*

## **Chữ ký**

| Mục | Thông tin |
| :---- | :---- |
| **Họ tên sinh viên:** | NGUYỄN NGỌC ĐẠI |
| **MSSV:** | 23120226 |
| **Lớp / Khoá:** | Khóa 2023 |
| **Môn học:** | CS423 / CSC13003 – Kiểm chứng Phần mềm |
| **Giảng viên:** | Theo phân công môn Kiểm chứng Phần mềm |
| **Ngày:** | 02/12/2026 |
| **Chữ ký:** | Nguyễn Ngọc Đại |

## **Tham khảo**

* Kharbach, M. (2026). *AI Use Policy Templates for Higher Education.* CC BY-NC-SA 4.0.
* ISTQB Foundation Level Syllabus (latest version).
* Hardman, P. (2025). *A Post-AI Learning Taxonomy.*
* Fuster Rabella, M. (2025). *OECD Education Working Paper No. 338.*
* Perkins, M., Roe, J., & Furze, L. (2025). *AI Assessment Scale.*
* Anthropic (2025). *Building Reliable AI Test Agents* — engineering blog.
* DeepEval & Promptfoo documentation — testing frameworks for LLM systems.
