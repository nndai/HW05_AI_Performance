# AI Audit Report — HW05

**Nguyễn Ngọc Đại · MSSV 23120226 · Khóa 2023**  
**Kiểm chứng Phần mềm · HW05-AI · Antigravity & OpenCode (DeepSeek V4.1 Flash Free)**

I use AI tools for the following tasks,

- Khảo sát mã nguồn backend EShop (`server.js`, `database.js`), thiết kế luồng E2E Admin quản lý danh mục phủ 3 nhóm endpoint (`Auth-heavy`, `Read-heavy`, `Transactional`) và chọn tham số tải.
- Tạo tệp CSV hướng dữ liệu, sinh 4 kịch bản JMeter (`Load`, `Stress`, `Spike`, `Endurance`), rà soát sửa lỗi kỹ thuật và sinh lệnh chạy Non-GUI CLI kèm lệnh reset lockout FR-02.
- Phân tích log `.jtl` thô, đề xuất ngưỡng SLA và giải pháp tối ưu (làm đầu vào cho phần săn lỗi hiểu sai và phân loại `Feasible`/`Hallucinated`).
- Soạn thảo đề xuất Continuous Performance Testing (Task 3), xây dựng Agent Skill (`perf-testing-workflow`) và biên tập báo cáo, biểu mẫu theo kiểm duyệt của sinh viên.

## Bảng kiểm toán đầu ra AI

Đánh giá bản đầu của từng nhóm hiện vật. Cột *Prompt và đầu ra AI* dẫn tới bản ghi nguyên văn theo từng lượt (kèm tên công cụ và giờ Việt Nam) trong [prompt_log.md](prompt_log.md). Một nhóm được đánh dấu `INCOMPLETE` nếu cần sửa trước khi sử dụng.

| Hiện vật | Prompt và đầu ra AI | Đánh giá bản đầu | Căn cứ và phát hiện | Điều chỉnh và xác minh |
| :--- | :--- | :---: | :--- | :--- |
| Khảo sát SUT, luồng E2E & tham số tải | [Lượt 1–3](prompt_log.md) | **VALID** | Đối chiếu trực tiếp `eshop-sut/backend/server.js`, `database.js` và đề HW05 §5–6; phủ đủ FR-02/12/14 và 3 nhóm endpoint. | Chấp nhận luồng và tham số; bổ sung lưu ý `startnextloop` và chỉnh kỳ vọng Load còn `~12 RPS` sau khi đo thật. |
| Dữ liệu CSV & 4 tệp `.jmx` ban đầu | [Lượt 4–9](prompt_log.md) | **INCOMPLETE** | Rà soát XML phát hiện 5 lỗi: CSV path tương đối, thừa `Authorization` ở `GET /api/categories`, thiếu `charset=UTF-8`, assertion substring tiếng Việt, thiếu tách `HTTP 403` FR-02 và hardcode tham số. | Sửa toàn bộ 5 lỗi ở [Lượt 10–11](prompt_log.md): đường dẫn `FileServer`, `JSONPathAssertion`, `Assert Not Locked Out`, tham số `${__P(...)}`. |
| Thực thi CLI & Stress SLA / Lockout | [Lượt 12–17](prompt_log.md) | **INCOMPLETE** | Bản chạy đầu chưa có ngưỡng SLA & tearDown FR-02; bảng §3.4 lấy dòng `Total` của `statistics.json`; tên hiển thị assertion trong Stress XML còn ghi `400ms` dù giá trị là `500`. | Đổi tên assertion thành `500ms`; sinh viên tự chạy lại trọn 4 kịch bản ngày `02/12/2026` kèm quay video & chụp Task Manager thật. |
| Phân tích AI & đề xuất tối ưu (Task 2) | [Lượt 18–19](prompt_log.md) | **INCOMPLETE** | Kiểm chứng raw `.jtl` bằng `analyze_jtl.py` và mã nguồn phát hiện 4 sai lệch diễn giải (phân vị `statistics.json`, `AvgConn`, trộn cửa sổ thời gian/VU, ngưỡng ghi lạc quan) và 2 đề xuất ảo giác (#5 cache `jwt.verify`, #7 SQLite connection pool). | Giữ nguyên §4.1 làm đầu ra AI gốc; lập bảng săn lỗi §4.2 và phân loại `Feasible`/`Hallucinated` kèm `file:dòng` ở §4.3. |
| Script `analyze_jtl.py` & bảng phản biện | [Lượt 20–22](prompt_log.md) | **INCOMPLETE** | Bản nháp Lượt 22 đưa nhầm tỷ lệ lỗi gộp `15.13%` vào lỗi AI dù Lượt 18 đã tách rõ `403`. | Rút §4.2 còn 4 phát hiện có căn cứ thật; bổ sung mục "Không tính là lỗi AI" và đồng bộ số liệu mới nhất ngày `02/12/2026`. |
| Đề xuất CPT, Mermaid & Trade-offs (Task 3) | [Lượt 23–24](prompt_log.md) | **INCOMPLETE** | Phát hiện 3 lỗi nhỏ khi đối soát: mô tả sai `package.json` thiếu script `test`, so `Connect p95` với `max`, ghi `metrics.json` như đã có sẵn. | Sửa đúng thực tế `package.json`, sửa cổng `Connect p95` cùng đại lượng, đổi `metrics.json` thành kế hoạch mở rộng và cập nhật baseline mới. |
| Bằng chứng ảnh thật, Issues & đồng bộ | [Lượt 25–26](prompt_log.md) | **VALID** | 7/7 ảnh trong `evidence/` tồn tại và khớp timestamp `02/12/2026`; số liệu `Report.md`, `README.md`, `bug_reports.md` khớp 100% `results/jtl_analysis.txt`; đã liên kết GitHub Issues `#1`, `#2`. | Sửa thêm 1 vết số cũ ở §5.3 (`~34,365` dòng `.jtl`). |
| Agent Skill (`perf-testing-workflow`) | [Lượt 27](prompt_log.md) | **VALID** | Có `SKILL.md` chuẩn YAML frontmatter + `scripts/parse_jtl.py` chạy thực tế trên cả 4 raw `.jtl` khớp 100% `analyze_jtl.py`. | Tinh chỉnh `description` dạng `>-` và đồng bộ bản sao vào `.agents/skills/perf-testing-workflow/` để tự nhận diện khi demo. |

## Tổng hợp đánh giá

| Phân loại | Số nhóm | Tỷ lệ |
| :--- | :---: | :---: |
| **VALID** | 3 | 37.50% |
| **INVALID** | 0 | 0.00% |
| **INCOMPLETE** | 5 | 62.50% |
| **Tổng** | **8** | **100%** |

Tỷ lệ mô tả 8 nhóm hiện vật trong bảng kiểm toán ở bản đầu tiên do AI sinh ra; toàn bộ các mục `INCOMPLETE` đã được sinh viên rà soát và khắc phục ở bản cuối.

## Kết luận kiểm toán

AI hỗ trợ hiệu quả ở khâu khảo sát API, tạo khung `.jmx`, viết script Python kiểm chứng và phác thảo pipeline Task 3. Tuy nhiên, ba điểm bắt buộc con người phải trực tiếp kiểm soát là: (1) tính chính xác của số liệu từ tệp `.jtl` thô thay vì tin bảng tóm tắt dashboard; (2) tính khả thi của đề xuất tối ưu theo đúng kiến trúc SQLite single-writer; và (3) sự khớp nối giữa bằng chứng thực thi thật (ảnh Task Manager, `dxdiag`, timestamp lockout, video demo) với số liệu trong báo cáo.

## Mandatory Disclosure (theo mẫu `[AI-02]`)

*"Bộ test plan JMeter, dữ liệu CSV, script phân tích log, khung báo cáo và Agent Skill này được sinh phiên bản đầu bởi Antigravity và OpenCode (DeepSeek V4.1 Flash Free); tôi đã rà soát và chỉnh sửa 5 lỗi kỹ thuật trong 4 tệp `.jmx`, bổ sung `DurationAssertion 500 ms` và `tearDown` FR-02, tự chạy thực nghiệm toàn bộ 4 kịch bản trên máy cá nhân `DESKTOP-P5540` kèm quay video và chụp ảnh Task Manager/`dxdiag`, tự đối chiếu raw `.jtl` để phản biện săn lỗi AI và tạo 2 GitHub Issues `#1`, `#2`. AI Audit Report chi tiết đính kèm trong tệp này cùng nhật ký đầy đủ tại `prompt_log.md`. Tôi cam đoan không dùng AI để sinh bất kỳ artifact nào thuộc danh mục bị cấm."*

## Khai báo và tài liệu liên quan

- [Nhật ký tương tác AI đầy đủ (27 lượt)](prompt_log.md)
- [Bài phản biện AI (200–300 từ)](AI_Critique.md)
- [Biểu mẫu Khai báo Sử dụng AI](AI_Disclosure.md)
- [Bảng Kiểm Quyền Riêng tư & Sử dụng AI Có Trách nhiệm](AI_Privacy_Checklist.md)
- [Báo cáo Kiểm thử Hiệu năng chính](Report.md)
- Đề HW05, mục 9 và mục 10

**Ngày xác nhận** — 02/12/2026

**Chữ ký sinh viên** — Nguyễn Ngọc Đại
