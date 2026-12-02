**Khoa Công nghệ Thông tin (FIT) – Trường Đại học Khoa học Tự nhiên (HCMUS)**

**CS423 / CSC13003 – Kiểm chứng Phần mềm (AI-augmented · 2026)**

**CHÍNH SÁCH AI · BIỂU MẪU — 2026 v1.0**

# **Bảng Kiểm Quyền Riêng tư & Sử dụng AI Có Trách nhiệm**

*Thực hiện bảng kiểm này TRƯỚC KHI nộp bất kỳ bài tập có dùng AI.*

*Tài liệu được biên soạn lại từ Med Kharbach, PhD (2026) — Mẫu Chính sách Sử dụng AI cho Giáo dục Đại học. Giấy phép CC BY-NC-SA 4.0. Phiên bản này được FIT@HCMUS điều chỉnh cho môn CS423 / CSC13003 Kiểm chứng Phần mềm.*

Sinh viên: **Nguyễn Ngọc Đại — 23120226**, khóa 2023. Bài tập: **HW05-AI**. Công cụ AI: **Antigravity** và **OpenCode (DeepSeek V4.1 Flash Free)**.

## **1. Phạm vi và trách nhiệm**

AI hỗ trợ khảo sát backend SUT, thiết kế và chỉnh sửa test plan JMeter, viết script kiểm chứng raw `.jtl`, phân tích log, soạn thảo mô hình Continuous Performance Testing, đóng gói Agent Skill và biên tập báo cáo. Mọi lần chạy kiểm thử chính thức (`Load`, `Stress`, `Spike`, `Endurance`), ảnh chụp Task Manager/`dxdiag`, video demo thuyết minh tiếng Việt và 2 GitHub Issues đều do sinh viên trực tiếp thực hiện trên máy cá nhân `DESKTOP-P5540`.

## **2. Quyền riêng tư**

| Nội dung | Kết quả rà soát |
| :--- | :--- |
| **Dữ liệu cá nhân (PII)** | Không nhập bất kỳ dữ liệu cá nhân nhạy cảm nào của người thật vào AI; toàn bộ kiểm thử chỉ sử dụng 2 tài khoản seed công khai của SUT (`admin@eshop.com`, `test@eshop.com`) và 20 dòng tên danh mục tổng hợp trong `data/admin_categories.csv`. |
| **Bí mật hệ thống / Credentials** | Không chứa API key, mật khẩu thật hay token production; JWT chỉ phát sinh cục bộ trên `http://localhost:3000` với `SECRET_KEY` demo của mã nguồn `eshop-sut`. |
| **Video demo & bằng chứng máy cá nhân** | Hai video demo (Task 1 và Agent Skill) do chính sinh viên quay màn hình và thuyết minh tiếng Việt trên máy `DESKTOP-P5540`, đăng ở chế độ YouTube **Unlisted** phục vụ chấm điểm. |
| **Bản quyền và giấy phép** | Chỉ sử dụng mã nguồn SUT của môn học (`ttbhanh/eshop-sut`), công cụ mã nguồn mở (Apache JMeter 5.6.3, Node.js, SQLite3, Python) và trích dẫn đầy đủ tài liệu tham khảo theo đề bài. |
| **Nhật ký AI** | Đầy đủ 27 lượt tương tác (công cụ AI, ngày giờ, prompt, output) được lưu nguyên văn tại `prompt_log.md` và tổng hợp kiểm toán tại `AI_Audit_Report.md`. |

## **3. Kiểm tra hồ sơ nộp bài (theo mẫu `[AI-05]`)**

**Trước khi dùng AI:**
- [x] Đã xác nhận chính sách và mức Bloom-AI cho bài tập HW05 (`G9.2`, `G9.3`, `G9.4`, `G9.6`).
- [x] Đã đọc Thoả thuận AI của môn học và hiểu rõ các artifact thuộc danh mục cấm AI (raw `.jtl`, ảnh `dxdiag` khớp hostname, video demo + giọng thuyết minh thật).

**Trong khi dùng AI:**
- [x] Không nhập dữ liệu cá nhân (PII) của người thật; chỉ dùng tài khoản seed công khai của SUT.
- [x] Không dán tài liệu bản quyền ngoài phạm vi môn học hay mã nguồn giới hạn license.
- [x] Đã ghi đầy đủ 27 lượt prompt + phản hồi AI có timestamp vào `prompt_log.md`.

**Trước khi nộp bài:**
- [x] Mọi nhóm artifact AI sinh đã được gắn nhãn `VALID / INCOMPLETE / INVALID` trong `AI_Audit_Report.md`.
- [x] Mọi số liệu và trích dẫn kỹ thuật đã được xác minh trực tiếp bằng `analyze_jtl.py`, `parse_jtl.py` và mã nguồn thật `eshop-sut`.
- [x] Mọi kịch bản JMeter và script Python AI sinh đã được thực thi và kiểm chứng trên máy cá nhân `DESKTOP-P5540`.
- [x] AI Critique đúng `273` từ (trong khung `200–300` từ) đã có ở cả `AI_Critique.md` và cuối `Report.md`.
- [x] Đoạn Mandatory Disclosure đã có ở cuối `Report.md` và `AI_Audit_Report.md`.
- [x] Đã đính kèm `AI_Disclosure.md` (Biểu mẫu Khai báo Sử dụng AI).
- [x] Sẵn sàng cho buổi vấn đáp ngẫu nhiên 5–7 phút tuần sau hạn nộp.

## **4. Cam đoan Cuối cùng**

*Trách nhiệm cuối cùng về độ chính xác, tính nguyên bản, và liêm chính của bài nộp này thuộc về tôi. Mọi việc dùng AI không khai báo đều bị coi là vi phạm liêm chính học thuật.*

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
