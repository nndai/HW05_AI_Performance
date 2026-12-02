# Báo Cáo Kiểm Thử Hiệu Năng — HW05 (Performance Testing)

---

## 1. Thông tin chung & Môi trường SUT

### 1.1 Thông tin bài tập

| Mục | Chi tiết |
| :--- | :--- |
| **Mã bài tập** | HW05-AI — Kiểm thử Hiệu năng (Performance Testing) |
| **Sinh viên thực hiện** | `Nguyễn Ngọc Đại` |
| **MSSV** | `23120226` |
| **Kho GitHub công khai** | `https://github.com/nndai/HW05_AI_Performance` |
| **Công cụ kiểm thử** | Apache JMeter `5.6.3` (Java `24`, chạy CLI Non-GUI) |
| **Công cụ giám sát tài nguyên** | Task Manager / PowerShell Process Telemetry (`node.exe` CPU% & WorkingSet MB) |
| **Công cụ AI sử dụng** | Antigravity (và các công cụ khai báo trong AI Audit Report) |

### 1.2 Kiến trúc hệ thống được kiểm thử (SUT — EShop)

- **Kho mã nguồn:** `https://github.com/ttbhanh/eshop-sut`
- **Backend API Base URL:** `http://localhost:3000`
- **Công nghệ backend:** Node.js + Express (`backend/server.js`), cơ sở dữ liệu SQLite3 (`backend/database.js` → `database.sqlite`), xác thực bằng JWT (`jsonwebtoken`).
- **Tài khoản seed mặc định (`backend/database.js`):**
  - Admin: `admin@eshop.com` / `Admin123!` (`role: 'admin'`)
  - User: `test@eshop.com` / `Test1234!` (`role: 'user'`)
- **Danh mục seed mặc định:** `1: Điện thoại`, `2: Laptop`, `3: Phụ kiện`.

### 1.3 Báo cáo phần cứng (Hardware Specification — Anti-AI-Cheat)

| Thành phần | Thông số |
| :--- | :--- |
| **Hostname** | `DESKTOP-P5540` |
| **Hệ điều hành (OS)** | `Windows 11 Pro 64-bit (10.0, Build 26300)` |
| **CPU** | `Intel(R) Core(TM) i7-9850H CPU @ 2.60GHz (12 CPUs)` |
| **RAM** | `16,384 MB (16 GB)` *(Dell Precision 5540)* |
| **Ổ cứng (Disk)** | `PC601 NVMe SK hynix 512GB (SSD)` + `ST500LT012-1DG142 (HDD 500GB)` |
| **Node.js / Java / JMeter** | `Node.js v24.11.0` / `Java 24 (build 24+36-3646)` / `Apache JMeter 5.6.3` |

- **Ảnh chụp phần cứng (`dxdiag`):**

![Hardware Specification dxdiag](evidence/hardware_dxdiag.png)

---

## 2. Phạm vi & Thiết kế Luồng End-to-End (Admin Quản Lý Danh Mục)

### 2.1 Sơ đồ luồng End-to-End

Mỗi Virtual User (VU) thực thi một chu trình nghiệp vụ khép kín của quản trị viên quản lý danh mục sản phẩm (có `think-time` giữa các bước và tham số hóa dữ liệu từ tệp CSV):

```mermaid
flowchart LR
    S1["1. POST /api/login<br/>(Auth-heavy)"] --> S2["2. GET /api/categories<br/>(Read-heavy)"]
    S2 --> S3["3. POST /api/categories<br/>(Auth + Transactional: INSERT)"]
    S3 --> S4["4. PUT /api/categories/:id<br/>(Auth + Transactional: UPDATE)"]
    S4 --> S5["5. DELETE /api/categories/:id<br/>(Auth + Transactional: DELETE)"]
```

### 2.2 Chi tiết các bước trong luồng E2E

| Bước | Hành động | Method & Endpoint | Headers / Request Body | Trích xuất (Correlation) & Assertions dự kiến |
| :---: | :--- | :--- | :--- | :--- |
| **1** | Đăng nhập Admin | `POST /api/login` | `Content-Type: application/json`<br>`{"email": "${email}", "password": "${password}"}` | **Extract:** `$.token` → `${token}`<br>**Assert:** HTTP `200`, JSON có `token` không rỗng, `user.role == "admin"`, `message == "Login successful"`. |
| **2** | Xem danh sách danh mục | `GET /api/categories` | *(Public endpoint; có thể kèm `Authorization: Bearer ${token}`)* | **Assert:** HTTP `200`, phản hồi là mảng JSON hợp lệ chứa các danh mục seed (`Điện thoại`, `Laptop`, `Phụ kiện`). |
| **3** | Tạo danh mục mới | `POST /api/categories` | `Authorization: Bearer ${token}`<br>`Content-Type: application/json`<br>`{"name": "${categoryName}_${__threadNum}_${__time()}"}` | **Extract:** `$.id` → `${categoryId}`<br>**Assert:** HTTP `200`, `message == "Category created"`, `id` là số nguyên dương. |
| **4** | Sửa danh mục vừa tạo | `PUT /api/categories/${categoryId}` | `Authorization: Bearer ${token}`<br>`Content-Type: application/json`<br>`{"name": "${updatedCategoryName}_${__threadNum}"}` | **Assert:** HTTP `200`, `message == "Category updated"`. |
| **5** | Xóa danh mục vừa tạo | `DELETE /api/categories/${categoryId}` | `Authorization: Bearer ${token}` | **Assert:** HTTP `200`, `message == "Category deleted"`. |

- **Chiến lược hướng dữ liệu (Data-Driven CSV):**
  - Tệp CSV đầu vào `data/admin_categories.csv` (20 dòng) cung cấp các cột `email,password,categoryName,updatedCategoryName`.
  - Tên danh mục khi tạo/cập nhật kết hợp thêm biến định danh luồng và thời gian (`${__threadNum}`, `${__time()}`) để tránh trùng lặp dữ liệu giữa các VU chạy song song.

### 2.3 Cách luồng E2E phủ đủ 3 nhóm Endpoint

1. **Auth-heavy (Thiên về xác thực):**
   - **Bước 1 (`POST /api/login`)** thực hiện truy vấn bảng `users` theo email, kiểm tra trạng thái khóa tài khoản (`locked_until`), ghi lệnh `UPDATE users SET login_attempts = 0, locked_until = NULL` và ký JWT (`jwt.sign`).
   - **Các bước 3, 4, 5** đều đi qua middleware `authenticateToken` (`backend/server.js`), thực hiện tách Bearer token và xác thực chữ ký JWT (`jwt.verify`) cho từng request.
2. **Read-heavy (Thiên về đọc):**
   - **Bước 2 (`GET /api/categories`)** truy vấn đọc toàn bảng `SELECT * FROM categories` từ SQLite và serialize danh sách đối tượng JSON trả về cho client.
3. **Transactional (Giao dịch — thay đổi trạng thái DB):**
   - Chuỗi **Bước 3 → 4 → 5 (`POST` → `PUT` → `DELETE /api/categories`)** thực hiện trọn vẹn vòng đời ghi `INSERT` → `UPDATE` → `DELETE` trên bảng `categories` của SQLite.
   - Việc xóa lại đúng `${categoryId}` vừa tạo giúp luồng **tự dọn dẹp (self-cleaning)** qua nhiều vòng lặp trong điều kiện không phát sinh assertion failure, không tác động vào 3 danh mục seed mặc định (`id` 1–3). *(Lưu ý thực nghiệm: dưới kịch bản Stress khi `POST`/`PUT` vi phạm Duration Assertion `500 ms`, cấu hình `startnextloop` sẽ bỏ qua bước `DELETE`, làm tồn dư bản ghi và phình payload `GET /api/categories` — được phân tích chi tiết ở §3.4 và §4.2).*

### 2.4 Ánh xạ Yêu cầu Chức năng (FR Mapping)

| Pool (Đề HW05) | Mã FR | Tên tính năng | Ánh xạ trong luồng E2E |
| :--- | :---: | :--- | :--- |
| **Pool A** | **FR-02** | Đăng nhập và khóa tài khoản (Login and account lockout) | Bước 1 (`POST /api/login`) — xác thực thông tin đăng nhập, cấp JWT và chịu chi phối bởi cơ chế `login_attempts` / `locked_until`. |
| **Pool C** | **FR-12** | Kiểm soát truy cập (Access control) | Middleware `authenticateToken` bảo vệ các thao tác ghi ở Bước 3, 4, 5 (trả về `401 Unauthorized` hoặc `403 Forbidden` nếu thiếu/sai token). |
| **Pool C** | **FR-14** | Quản lý danh mục (CRUD) | Toàn bộ chuỗi Bước 2 (`GET`), Bước 3 (`POST`), Bước 4 (`PUT`), Bước 5 (`DELETE`) trên `/api/categories`. |

### 2.5 Lưu ý kỹ thuật kiểm chứng từ mã nguồn Backend SUT

Qua rà soát trực tiếp `eshop-sut/backend/server.js` và `eshop-sut/backend/database.js`, ghi nhận các đặc điểm ảnh hưởng trực tiếp tới thiết kế và phân tích kiểm thử hiệu năng:

- **Cơ chế khóa tài khoản (Account Lockout — `server.js` dòng 54–58):** Khi đăng nhập sai mật khẩu, backend cộng `login_attempts + 2` và khóa tài khoản 3 phút (`180000 ms`) ngay khi `newAttempts >= 3`. Như vậy trên thực tế chỉ cần **2 lần sai** đã kích hoạt khóa (khác với mô tả 3 lần trong đề bài). Cần đảm bảo dữ liệu CSV dùng mật khẩu chính xác và ghi nhận đầy đủ quy trình reset lockout nếu phát sinh khi chạy Stress/Spike.
- **Đặc thù phân quyền (`FR-12` — `server.js` dòng 100–110):** Middleware `authenticateToken` chỉ kiểm tra JWT hợp lệ mà chưa kiểm tra `req.user.role === "admin"`.
- **Đặc thù SQLite3 (`database.js`):**
  - Cơ sở dữ liệu chạy ở chế độ journal mặc định (chưa bật `WAL` mode) và khóa ghi ở mức tệp, nên dưới tải ghi đồng thời cao (`POST`/`PUT`/`DELETE /api/categories` và `UPDATE users` trong `POST /api/login`) có nguy cơ phát sinh lỗi tranh chấp khóa (`SQLITE_BUSY`).
  - Mỗi lần khởi động lại backend, `initDatabase()` sẽ `DROP` và tạo lại toàn bộ bảng kèm dữ liệu seed — thuận tiện cho việc khôi phục trạng thái sạch giữa các kịch bản.

---

## 3. Nhiệm vụ 1 — Thiết kế & Thực thi Kiểm thử Hiệu năng (AI-assisted)

### 3.1 Cấu hình 3 Test Plans & 3 Góc nhìn Báo cáo (Report Views)

*Quy ước đặt tên bắt buộc: `{StudentID}_{ScenarioType}_{YYYYMMDD}`. Các tham số dưới đây được chọn phù hợp với môi trường máy cá nhân chạy đồng thời JMeter (CLI Non-GUI) và backend SUT (Node.js đơn luồng + SQLite3 mặc định chưa bật WAL, trong đó 4/5 bước của luồng E2E có thao tác ghi DB).*

| Kịch bản | Tên tệp Test Plan | Số VU / Threads | Ramp-up | Duration | Think-time (Uniform Random) | Listener / Report View (không trùng lặp) |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Load** | `23120226_Load_20261130.jmx` | `20` | `40 s` (`0.5 VU/s`) | `180 s` (3 phút) | `1000–2000 ms` (TB `1.5 s`) | `Summary Report` |
| **Stress** | `23120226_Stress_20261130.jmx` | `150` | `150 s` (`1 VU/s`) | `240 s` (4 phút) | `300–700 ms` (TB `0.5 s`) | `Aggregate Report` |
| **Spike** | `23120226_Spike_20261130.jmx` | `120` | `5 s` (`24 VU/s`) | `90 s` (1.5 phút) | `200–500 ms` (TB `0.35 s`) | `View Results Tree` *(Errors Only; chạy CLI)* |

**Lý do chọn tham số cho từng kịch bản:**

- **Load (`20 VUs`, ramp-up `40s`, think-time `1–2s`, chạy `3 phút`):** Mô phỏng tải quản trị thực tế ở mức ổn định (~12 RPS). Ramp-up `40s` đưa tải vào mượt mà, tránh spike giả lúc khởi động; think-time `1–2s` phản ánh thao tác nhập/xác nhận của admin và giữ tranh chấp ghi SQLite trong ngưỡng chịu được (kỳ vọng tỷ lệ lỗi ≈ 0%).
- **Stress (`150 VUs`, ramp-up `150s`, think-time `0.3–0.7s`, chạy `4 phút`):** Tăng dần `1 VU/s` qua `150s` rồi giữ đỉnh `90s` để quan sát rõ điểm uốn tăng độ trễ `p95` và ngưỡng gãy (`SQLITE_BUSY` / HTTP 500) trên SQLite3 mà không làm treo máy cá nhân do JMeter quá tải.
- **Spike (`120 VUs`, ramp-up `5s`, think-time `0.2–0.5s`, chạy `1.5 phút`):** Ramp-up cực ngắn (`5s`) dồn 120 VU vào gần như tức thời để kiểm tra phản ứng của Node event loop và khóa ghi SQLite trước xung tải đột biến, đồng thời đánh giá khả năng phục hồi trong `85s` còn lại. Listener `View Results Tree` chỉ lưu lỗi hoặc chạy Non-GUI để tránh tràn RAM.

### 3.2 Rà soát & Chỉnh sửa bởi Con người (Human Review & Fix)

| STT | Kịch bản / Hạng mục | Lỗi hoặc thiếu sót của AI | Nguyên nhân (Prompt / Mô hình / Đặc thù SUT) | Chỉnh sửa đã thực hiện |
| :---: | :--- | :--- | :--- | :--- |
| **1** | Cả 4 test plan — `CSV Data Set Config` | Đường dẫn CSV để dạng tương đối cứng `data/admin_categories.csv`, dễ phát sinh lỗi `FileNotFoundException` khi chạy JMeter CLI từ thư mục làm việc khác. | **Chất lượng prompt & thói quen mô hình:** Prompt không ràng buộc cách chạy CLI từ nhiều working directory, nên AI dùng đường dẫn tương đối đơn giản. | Thay bằng `${__P(csvFile,${__groovy(org.apache.jmeter.services.FileServer.getFileServer().getBaseDir())}/data/admin_categories.csv)}` để tự phân giải theo thư mục chứa `.jmx` và hỗ trợ ghi đè qua `-JcsvFile=...`. |
| **2** | Cả 4 test plan — `HTTP Header Manager` | Gửi thừa header `Authorization: Bearer ${token}` ở `02_GET_Categories` (public endpoint) và các request `POST`/`PUT` chỉ ghi `Content-Type: application/json` thiếu `charset=UTF-8`. | **Đặc thù SUT & sao chép mẫu của mô hình:** AI tái sử dụng cấu trúc header giữa các sampler mà chưa đối chiếu chặt `server.js` (dòng 243 `GET /api/categories` không dùng `authenticateToken`) và bỏ sót mã hóa tiếng Việt UTF-8 trên Windows. | Gỡ bỏ header `Authorization` thừa ở `02_GET_Categories`; đổi `Content-Type` sang `application/json; charset=UTF-8` cho `01_POST_Login`, `03_POST_Create_Category` và `04_PUT_Update_Category`. |
| **3** | Cả 4 test plan — Response Body Assertions | Assertion yếu dạng substring (`"admin"`, `"Điện thoại"`, `"Laptop"`): không kiểm tra đúng cấu trúc trường JSON và chuỗi tiếng Việt có dấu dễ bị lỗi encoding (fail oan) trên JVM Windows. | **Giới hạn mô hình khi sinh XML JMeter:** AI ưu tiên `ResponseAssertion` chuỗi con ngắn gọn thay vì cấu hình `JSONPathAssertion` chặt chẽ và bỏ qua khác biệt default charset trên Windows. | Thay thế các `ResponseAssertion` substring bằng `JSONPathAssertion` kiểm tra chính xác các trường JSON (`$.message`, `$.token`, `$.user.role`, `$.id` khớp regex `^\d+$`, ...), loại bỏ phụ thuộc chuỗi tiếng Việt có dấu. |
| **4** | Cả 4 test plan — `01_POST_Login` (`FR-02`) | Thiếu assertion tách riêng mã `HTTP 403` cho cơ chế khóa tài khoản (`account lockout`), khiến khó phân biệt lỗi bị khóa (`403`) với sai thông tin (`401`) hoặc lỗi server (`500`). | **Đặc thù SUT & thiếu chi tiết prompt:** Prompt chỉ yêu cầu kiểm tra status chung, nên AI chỉ gắn một assertion `HTTP 200` mà chưa tách riêng điều kiện `403` của `FR-02` trong `server.js`. | Bổ sung `ResponseAssertion` `Assert Not Locked Out (FR-02)` kiểm tra response code khác `403` kèm thông báo hướng dẫn reset `login_attempts = 0, locked_until = NULL`, đồng thời cập nhật custom message của assertion `HTTP 200`. |
| **5** | Cả 4 test plan — `Thread Group` | Hardcode trực tiếp các tham số `num_threads`, `ramp_time`, `duration` trong XML, gây bất tiện khi chạy smoke test nhanh (`1–2 VUs`) hoặc điều chỉnh tải bằng CLI. | **Chất lượng prompt:** Prompt yêu cầu áp dụng đúng bộ tham số đã chốt nên AI ghi cứng giá trị tĩnh thay vì tham số hóa bằng JMeter property. | Chuyển sang `${__P(threads,...)}`, `${__P(rampup,...)}`, `${__P(duration,...)}` kèm giá trị mặc định riêng cho từng kịch bản (`Load`/`Stress`/`Spike`/`Endurance`), cho phép override nhanh bằng `-Jthreads=... -Jrampup=... -Jduration=...`. |

### 3.3 Xử lý Reset Account Lockout giữa các lần chạy

Kịch bản **Stress** bổ sung `tearDown Thread Group` (`1` thread, `1` loop) dùng tài khoản `test@eshop.com` gửi sai mật khẩu 2 lần (`TD_01`, `TD_02` → `HTTP 401`, do `server.js` dòng 54–58 cộng `login_attempts + 2 >= 3` và khóa 3 phút) rồi gửi đúng `Test1234!` (`TD_03`) để kích hoạt và bắt thực tế mã **`HTTP 403` (FR-02 Account Lockout)** tại `2026-12-01T18:04:46.716Z` (`01:04:46` GMT+7 ngày `02/12/2026`, trích trực tiếp từ `results/23120226_Stress_20261130.jtl`), sau đó thực hiện quy trình reset giữa các lần chạy:

1. **Kiểm tra trạng thái bảng `users` ngay sau Stress (trước reset):**
   ```powershell
   node -e "const s=require('sqlite3'); const db=new s.Database('./database.sqlite'); db.all('SELECT id, email, login_attempts, locked_until FROM users', (e,r)=>{ console.log('BEFORE:', JSON.stringify(r)); db.close(); });"
   ```
   - **Kết quả ghi nhận:** `admin@eshop.com` giữ `login_attempts = 0, locked_until = null`, còn `test@eshop.com` bị khóa thật với `login_attempts = 4` và `locked_until` đặt sau thời điểm `TD_02` (`18:04:46.706Z`) đúng 3 phút (`+180000 ms`).
2. **Thực thi lệnh reset lockout:**
   ```powershell
   node -e "const s=require('sqlite3'); const db=new s.Database('./database.sqlite'); db.run('UPDATE users SET login_attempts = 0, locked_until = NULL', function(){ console.log('RESET_LOCKOUT_CHANGES:', this.changes); db.close(); });"
   ```
   - **Kết quả:** `RESET_LOCKOUT_CHANGES: 2`.
3. **Xác minh lại bảng `users` sau reset:**
   - **Kết quả:** `[{"id":1,"email":"admin@eshop.com","login_attempts":0,"locked_until":null},{"id":2,"email":"test@eshop.com","login_attempts":0,"locked_until":null}]`
4. **Khởi động lại backend (`node server.js`):** Khuyến nghị restart giữa các kịch bản để `initDatabase()` làm sạch toàn bộ bảng `categories` (trong phiên đo ngày `02/12/2026`, sau khi reset lockout bằng lệnh SQL ở bước 2, phiên `Spike` và `Endurance` tiếp tục chạy trên cùng instance DB có dữ liệu tồn dư từ Stress → phản ánh rõ hiệu ứng phình payload `GET /api/categories` ~`270 KB`, đồng thời xác nhận cơ chế reset lockout đã mở khóa thành công).

### 3.4 Kết quả thực thi Load, Stress và Spike

#### a) Bảng tổng hợp chỉ số hiệu năng (tính từ raw `.jtl` bằng `analyze_jtl.py`)

| Kịch bản | Tổng Samples | Throughput (RPS) | Avg (ms) | Median / p50 (ms) | p90 (ms) | p95 (ms) | p99 (ms) | HTTP Error (%) | SLA Violation Rate (%) | Node CPU (%) *(Task Mgr)* | Node RAM (MB) *(Task Mgr)* |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Load** (`20 VUs`, 3p) | `2,108` | `11.89` | `6.98` | `9` | `11` | `12` | `16` | `0.00%` | `0.00%` | `0.3%` | `25.8 MB` |
| **Stress** (`150 VUs`, 4p, SLA ≤ 500ms + `tearDown` FR-02) | `34,365` *(luồng chính: `34,362`)* | `143.43` | `221.80` | `95` | `702` | `831` | `1,032` | `0.00%` *(luồng chính; +1 `403` cố ý ở `TD_03`)* | `17.88%` *(`6,145 / 34,362` > 500ms)* | `6.5%` | `130.7 MB` |
| **Spike** (`120 VUs`, 5s ramp, 1.5p) | `12,086` | `135.17` | `512.03` | `518` | `656` | `694` | `756` | `0.00%` | `0.00%` *(không gắn SLA 500ms)* | `4.4%` | `201.8 MB` |

> *Ghi chú nguồn số liệu:* toàn bộ phân vị ở bảng (a) và bảng (b) đều được tính trực tiếp từ raw `.jtl` (`results/jtl_analysis.txt`) bằng công thức nearest-rank, không dùng dòng `Total` của `statistics.json` (với lần chạy Stress này, `statistics.json Total` báo `246 / 808 / 907 / 1,090 ms` — chênh lệch đáng kể so với raw `95 / 702 / 831 / 1,032 ms`; nguyên nhân được phân tích ở §4.2 mục 1). CPU/RAM lấy trực tiếp từ ảnh chụp Task Manager (`evidence/*_resource_monitor.png`) ở giữa pha tải.

#### b) Chi tiết theo từng Endpoint (tính từ raw `.jtl` bằng `analyze_jtl.py`)

| Endpoint | Load Avg / p95 (ms) | Stress Avg / p95 (ms) & SLA Err% | Spike Avg / p95 (ms) | Endurance Avg / p95 (ms) |
| :--- | :---: | :---: | :---: | :---: |
| `01_POST_Login` | `2.14` / `4` | `137.92` / `555` (`6.80%`) | `503.90` / `704` | `2.33` / `9` |
| `02_GET_Categories` | `1.52` / `3` | `174.90` / `716` (`11.01%`) | `501.57` / `687` | `10.92` / `18` |
| `03_POST_Create_Category` | `10.48` / `13` | `379.08` / `958` (`37.52%`) | `517.43` / `697` | `10.82` / `16` |
| `04_PUT_Update_Category` | `10.59` / `13` | `300.16` / `916` (`30.50%`) | `523.44` / `701` | `10.73` / `16` |
| `05_DELETE_Category` | `10.40` / `13` | `102.03` / `380` (`3.15%`) | `514.19` / `685` | `10.70` / `17` |
| `TD_01_POST_Login_WrongPass_1` | — | `3.00` / `3` (`0.00%` — HTTP `401`) | — | — |
| `TD_02_POST_Login_WrongPass_2` | — | `10.00` / `10` (`0.00%` — HTTP `401`) | — | — |
| `TD_03_POST_Login_LockedOut_403` | — | `10.00` / `10` (`100.00%` — bắt HTTP `403` FR-02) | — | — |

- **Nhận xét kỹ thuật:**
  - Ở tải nhẹ (`Load`), 3 thao tác ghi SQLite (`POST`/`PUT`/`DELETE`) mất ~`10.4–10.6 ms` (chi phí fsync mỗi transaction trên SSD) trong khi `Login` và `GET` chỉ ~`1.5–2.1 ms` (`p95 = 12 ms`, `Max = 77 ms`, `0.00%` lỗi).
  - Khi gắn **Duration Assertion `500 ms`** ở kịch bản **Stress**, hệ thống duy trì `0%` lỗi cho đến **`+121.84 s` (`124` active VUs)** — thời điểm xuất hiện vi phạm SLA `> 500 ms` đầu tiên (`02_GET_Categories = 542 ms`). Tổng cộng có **`6,145` mẫu vi phạm SLA `> 500 ms`** trên luồng chính (`17.88%`, toàn bộ vẫn trả `HTTP 200`, tập trung nặng nhất ở `03_POST_Create_Category`: `37.52%`, `Max = 1,358 ms` và `04_PUT_Update_Category`: `30.50%`) cùng **`1` lỗi `HTTP 403`** cố ý từ `tearDown` FR-02. Đồng thời `startnextloop` làm tồn dư `4,428` bản ghi (`7,823 POST` vs `3,395 DELETE`), đẩy payload trung bình của `GET /api/categories` từ `1,525 B` (`[0–30 s]`) lên `236,048 B` (`[210–240 s]`, `Max = 266,833 B`).
  - Ở kịch bản **Spike** (`120 VUs`, ramp-up `5s`), toàn bộ `12,086` requests thành công (`0.00%` lỗi HTTP), đạt `135.17 RPS`, `p95 = 694 ms`, `p99 = 756 ms` (`Max = 877 ms`). Do bảng `categories` vẫn còn ~`4,428` bản ghi tồn dư từ Stress (`GET avgBytes = 270.5 KB`), độ trễ xếp hàng trung bình tăng lên ~`501–523 ms` và RAM Node đạt `201.8 MB` nhưng hệ thống không crash.
  - `tearDown Thread Group` xác nhận cơ chế khóa tài khoản **FR-02** kích hoạt sau 2 lần sai mật khẩu (`login_attempts = 4 >= 3`) và trả `HTTP 403` khi đăng nhập lại bằng mật khẩu đúng `Test1234!`.

#### c) Bằng chứng thực thi (Ảnh công cụ + Resource Monitor cùng khung hình & Tệp xuất)

- **Load Testing:**
  - Raw log: `results/23120226_Load_20261130.jtl` (`371.6 KB`) | HTML Report: `reports/load_html/index.html`
  - Ảnh màn hình (`00:58:35`, `Active: 20`, Node CPU `0.3%`, RAM `25.8 MB`):

![Load Resource Monitor](evidence/load_resource_monitor.png)

- **Stress Testing:**
  - Raw log: `results/23120226_Stress_20261130.jtl` (`6,990.0 KB`) | HTML Report: `reports/stress_html/index.html`
  - Ảnh màn hình (`01:04:34`, `Active: 150`, Node CPU `6.5%`, RAM `130.7 MB`):

![Stress Resource Monitor](evidence/stress_resource_monitor.png)

- **Spike Testing:**
  - Raw log: `results/23120226_Spike_20261130.jtl` (`2,209.4 KB`) | HTML Report: `reports/spike_html/index.html`
  - Ảnh màn hình (`01:07:14`, `Active: 120`, Node CPU `4.4%`, RAM `201.8 MB`):

![Spike Resource Monitor](evidence/spike_resource_monitor.png)

### 3.5 Kiểm thử Độ bền (Endurance / Soak Test — 10–15 phút) & Ngưỡng chịu tải bền bỉ

- **Cấu hình chạy thực tế (`23120226_Endurance_20261130.jmx`):**
  - **Số VU / Threads:** `30`
  - **Ramp-up:** `60 s` (`0.5 VU/s`)
  - **Think-time:** `Uniform Random Timer` `1000–2000 ms` (TB `1.5 s`)
  - **Thời gian chạy (Duration):** `720 s` (`12 phút`: 1 phút ramp-up + 11 phút duy trì tải bền bỉ)
- **Ngưỡng chịu tải bền bỉ xác định thực nghiệm trên phần cứng cá nhân (`DESKTOP-P5540`):**
  - **Tổng Samples:** `13,719` requests (`717.68 s`)
  - **Maximum stable RPS (Throughput bền bỉ):** `19.12` req/s toàn phiên (duy trì ổn định `~19.8–20.2` req/s suốt 11 phút plateau; ngưỡng trần ngắn hạn đo ở Stress đạt `~184` req/s nhưng bắt đầu vi phạm SLA `500 ms` từ `124 VUs`)
  - **p95 / p99 latency ổn định:** `16 ms` / `21 ms` (Mean `9.09 ms`, Median `10 ms`, p90 `13 ms`, Max `41 ms`) — ngay cả khi bảng `categories` đang chứa payload `~271 KB/GET`
  - **Error rate:** `0.00%` (`0` lỗi trên `13,719` samples)
  - **Tài nguyên tiến trình `node` (Task Manager tại phút `06:31` giữa pha plateau):** CPU `0.5%`, RAM `37.2 MB`, Disk `0.3 MB/s`
  - **Nhận xét memory leak / suy giảm theo thời gian:** Không phát hiện memory leak và không có độ trôi độ trễ (`Mean = 9.09 ms`, `Max = 41 ms` suốt 12 phút chạy liên tục).
- **Bằng chứng:** Raw log `results/23120226_Endurance_20261130.jtl` (`2,511.2 KB`) | HTML Report `reports/endurance_html/index.html`

![Endurance Resource Monitor](evidence/endurance_resource_monitor.png)

### 3.6 Video Demo & Báo cáo lỗi / Vấn đề hiệu năng (GitHub Issues)

- **Link Video Demo (YouTube Unlisted, ≥ 6 phút, thuyết minh tiếng Việt, hiển thị công cụ + resource monitor cùng khung hình):** https://youtu.be/DAvh_OokFVM
- **Danh sách GitHub Issues đã ghi nhận:** nội dung chi tiết (cách tái hiện, số liệu) nằm trong `bug_reports.md`.

| Issue | Mô tả | Mức độ | Link / ảnh chụp |
| :---: | :--- | :---: | :--- |
| **#1** | `FR-02`: khóa tài khoản sau 2 lần sai (`login_attempts + 2` ở `server.js` dòng 54) thay vì 3 lần | Medium | [Issue #1](https://github.com/nndai/HW05_AI_Performance/issues/1) — `evidence/github_issues/bug1_fr02_lockout_403.png` |
| **#2** | Độ trễ vượt 500 ms khi Stress từ ~124 VUs (`6,145` mẫu vi phạm, Max `1,358 ms`, p95 `831 ms`) | High | [Issue #2](https://github.com/nndai/HW05_AI_Performance/issues/2) — `evidence/github_issues/bug2_stress_response_time_500ms.png` |

![Bug 1 FR-02 Lockout 403](evidence/github_issues/bug1_fr02_lockout_403.png)

![Bug 2 Stress Response Time](evidence/github_issues/bug2_stress_response_time_500ms.png)

---

## 4. Nhiệm vụ 2 — Phân tích bằng AI & Săn lỗi hiểu sai (AI Analysis & Misinterpretation Hunt)

### 4.1 Kết quả phân tích từ AI & Ngưỡng hiệu năng đề xuất

> *Ghi chú: Phần 4.1 dưới đây giữ nguyên kết quả phân tích gốc của AI (Antigravity, Lượt 18–19) thực hiện trên phiên đo ngày `30/11/2026` để bảo toàn tính trung thực cho mục săn lỗi hiểu sai ở §4.2. Sau khi chạy lại 4 kịch bản có kèm quay video & ảnh Task Manager ngày `02/12/2026`, toàn bộ đối chiếu ở §4.2 đã được kiểm chứng lại trên tệp `.jtl` mới nhất (`results/jtl_analysis.txt`) — cả 4 mẫu sai lệch của AI vẫn lặp lại nhất quán.*

#### a) Tóm tắt hiệu năng & Bottleneck AI chỉ ra từ 4 tệp `.jtl` thô

1. **Số liệu tổng hợp tính trực tiếp từ raw `.jtl`:**
   - **Load (`2,128` samples, `178.13 s`):** `11.95 RPS`, `Mean = 8.00 ms`, `Med = 10.00 ms`, `p90 = 14.00 ms`, `p95 = 16.00 ms`, `p99 = 19.00 ms`, `Max = 51 ms`, `0.00%` lỗi.
   - **Stress (`34,735` samples, `239.00 s`):** `145.33 RPS`, `Mean = 209.47 ms`, `Med = 101.00 ms`, `p90 = 652.00 ms`, `p95 = 802.00 ms`, `p99 = 979.00 ms`, `Max = 1,322 ms`, `5,254` lỗi (`15.13%` gồm `5,253` lỗi `DurationAssertion > 500 ms` và `1` lỗi `HTTP 403` từ `TD_03`; `0` lỗi HTTP trên luồng chính). Điểm vi phạm SLA `500 ms` đầu tiên xuất hiện tại `+135.84 s` (`138` active VUs, `01_POST_Login = 514 ms`).
   - **Spike (`16,192` samples, `89.00 s`):** `181.94 RPS`, `Mean = 292.73 ms`, `Med = 293.00 ms`, `p90 = 402.00 ms`, `p95 = 434.00 ms`, `p99 = 487.00 ms`, `Max = 609 ms`, `0.00%` lỗi.
   - **Endurance (`13,722` samples, `717.58 s`):** `19.12 RPS`, `Mean = 8.02 ms`, `Med = 10.00 ms`, `p90 = 14.00 ms`, `p95 = 16.00 ms`, `p99 = 21.00 ms`, `Max = 61 ms`, `0.00%` lỗi (ổn định suốt 12 phút, `GET_BytesAvg` giữ quanh `990–1,087 B`).
2. **Bottleneck chính được AI xác định:**
   - **Nghẽn khóa ghi SQLite từ `> 90–120 VUs`:** `AvgConn` chỉ `0.02–0.06 ms` và `AvgLat ≈ Mean`, loại trừ nghẽn kết nối TCP. Sau `~180 RPS`, rollback journal khóa toàn file khi ghi khiến throughput tụt dần (`182.95 → 164.61 RPS` ở `[210–240s]`) và đẩy `p95` lên `924.4 ms`.
   - **Hiệu ứng phình payload `02_GET_Categories` khi ghi lỗi SLA:** Trong Stress có `7,748` `POST` nhưng chỉ `3,904` `DELETE` (tồn dư `3,844` bản ghi do `startnextloop`), làm `bytes` trung bình của `GET /api/categories` tăng từ `815 B` (`[0–30s]`) lên `203,523 B` (`[210–240s]`, `Max = 232,413 B`).
   - **Độ trễ hàng đợi đồng đều khi xung Spike (`120 VUs`):** Cả 5 endpoint đều chịu `~280 ms` chờ hàng đợi (`Mean = 282.84–296.47 ms`).

#### b) Ngưỡng SLA AI đề xuất cho từng nhóm Endpoint

| Nhóm Endpoint | Endpoint trong luồng | SLA tải thường (`≤ 30–60 VUs`) | SLA tải đỉnh / Spike (`≤ 120 VUs`) | Error Rate & Throughput mục tiêu |
| :--- | :--- | :--- | :--- | :--- |
| **Auth-heavy** | `POST /api/login` *(+ verify JWT)* | `p95 ≤ 20 ms`, `p99 ≤ 40 ms` | `p95 ≤ 450 ms`, `p99 ≤ 500 ms` | `0.00%` lỗi *(trừ test khóa `403`)* |
| **Read-heavy** | `GET /api/categories` | `p95 ≤ 15 ms`, `p99 ≤ 30 ms` | `p95 ≤ 450 ms`, `p99 ≤ 500 ms` *(kèm phân trang)* | `0.00%` lỗi |
| **Transactional** | `POST` / `PUT` / `DELETE /api/categories` | `p95 ≤ 30 ms`, `p99 ≤ 50 ms` | `p95 ≤ 500 ms`, `p99 ≤ 600 ms` | `≤ 0.10%` lỗi; bền bỉ `~20–90 RPS` |

#### c) 7 Giải pháp tối ưu hóa AI đề xuất & Mức cải thiện dự kiến

| STT | Nhóm giải pháp | Đề xuất tối ưu hóa cụ thể | Cơ chế giải quyết Bottleneck | Cải thiện `p95` & `Error Rate` dự kiến |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Cơ sở dữ liệu (SQLite Tuning)** | Bật `PRAGMA journal_mode = WAL;`, `PRAGMA synchronous = NORMAL;`, `PRAGMA busy_timeout = 5000;` khi khởi tạo DB. | Cho phép đọc song song với ghi (không chặn `GET` khi đang `POST`/`PUT`/`DELETE`) và giảm chi phí fsync mỗi transaction. | `p95` Transactional giảm `~40–60%` dưới Stress (`915 ms → ~350–500 ms`); `p95` Read-heavy giảm `~50–70%`; `Error rate` SLA `500 ms` giảm từ `15.13%` xuống `< 3–5%`. |
| **2** | **Truy vấn & Schema (Pagination + Index)** | Bổ sung phân trang (`?page=&limit=`, mặc định `limit=50`) cho `GET /api/categories` và tạo `UNIQUE INDEX idx_users_email ON users(email)`. | Chặn phình payload `GET` (`815 B → 232 KB`) khi dữ liệu tăng đột biến và loại bỏ full table scan khi tra cứu email lúc login. | `p95` `GET /api/categories` giảm `~60–80%` ở pha Stress cuối (`619 ms → ~120–200 ms`), `Error rate` `GET` giảm từ `8.84%` xuống `< 1%`; `p95` Login giảm `~10–20%` khi bảng `users` lớn. |
| **3** | **Caching (In-Memory Read Cache)** | Dùng cache RAM (ví dụ `node-cache` hoặc `Map` TTL 30–60s) cho `GET /api/categories`, tự động invalidate cache ngay khi `POST`/`PUT`/`DELETE /api/categories` thành công. | Phục vụ lượt đọc danh mục từ RAM thay vì chạm SQLite và serialize lại toàn bảng mỗi request. | `p95` Read-heavy dưới Spike/Stress giảm `~75–90%` (`422–619 ms → ~20–80 ms`); giảm áp lực I/O SQLite, giúp `Error rate` toàn luồng giảm thêm `~2–3%`. |
| **4** | **Xác thực & Ghi thừa (Conditional Update + RBAC)** | Trong `POST /api/login`, chỉ chạy `UPDATE users SET login_attempts = 0, locked_until = NULL` khi `user.login_attempts > 0 \|\| user.locked_until !== null`; đồng thời thêm middleware kiểm tra `req.user.role === 'admin'` (`FR-12`). | Loại bỏ thao tác ghi SQLite trên 100% lượt đăng nhập hợp lệ (biến thành pure-read + `jwt.sign`) và vá lỗ hổng phân quyền admin. | `p95` `01_POST_Login` giảm `~50–70%` dưới Stress/Spike (`445–533 ms → ~120–200 ms`); `Error rate` SLA của Login giảm từ `6.02%` xuống `< 0.5%`. |
| **5** | **Xác thực & Phiên (JWT Verification Cache / Token Reuse)** | Rút gọn payload JWT (chỉ giữ `id, role`), bật cache kết quả `jwt.verify` theo chữ ký token (TTL ngắn 30s) hoặc tái sử dụng token theo phiên ở client thay vì login lại mỗi iteration. | Giảm tải CPU xác thực chữ ký HMAC lặp lại và cắt giảm số request `POST /api/login` dư thừa ở tải cao. | Giảm `~30–50%` lưu lượng vào `/api/login` trong kịch bản thực tế; `p95` tổng luồng dưới Spike giảm thêm `~10–15%`. |
| **6** | **Kiến trúc API (Input Validation + Bulk CRUD)** | Validate dữ liệu đầu vào (`name` không rỗng, độ dài hợp lệ) tại tầng Express trước khi chạm DB, và bổ sung endpoint `POST /api/categories/bulk` (hoặc gộp transaction) cho tác vụ quản trị hàng loạt. | Tránh ghi rác vào SQLite khi payload lỗi và gom nhiều `INSERT` vào 1 transaction (`BEGIN...COMMIT`) thay vì fsync từng dòng. | Giảm `~15–25%` request ghi lỗi chạm DB và giảm `~30–40%` độ trễ tổng khi tạo nhiều danh mục; giảm tỷ lệ lỗi `500`/timeout thêm `~1–2%`. |
| **7** | **Kiến trúc hệ thống (Database Connection Pool / Migration)** | Triển khai SQLite Connection Pool (`poolSize = 10`) hoặc chuyển sang **PostgreSQL + `pg.Pool`** kết hợp rate-limiter / queue bảo vệ ngưỡng tải ghi `> 100 VUs`. | Khắc phục trần ghi đơn luồng ở mức tệp của SQLite3 khi đồng thời nhiều admin thao tác ghi ở cường độ Stress/Spike. | Nếu chuyển PostgreSQL (`row-level locking`), `p95` ghi ở `150 VUs` giảm `~60–75%` (`915 ms → ~200–300 ms`), `Error rate` SLA `500 ms` giảm từ `15.13%` về `< 1%`. |

### 4.2 Phản biện & Săn lỗi hiểu sai (Misinterpretation Hunt)

> **Phần này do sinh viên thực hiện, không phải AI.** Toàn bộ giá trị đối chiếu được tính lại trực tiếp từ 4 tệp raw `.jtl` mới nhất trong `results/` bằng script `analyze_jtl.py`; output đầy đủ ở `results/jtl_analysis.txt` (chạy lại: `python analyze_jtl.py`). Công thức phân vị nearest-rank: sắp xếp `elapsed` tăng dần và lấy `index = round((n - 1) × q)`.

| STT | Nội dung / Chỉ số AI phân tích sai | Giá trị AI nêu | Giá trị đúng trích từ raw `.jtl` (`results/jtl_analysis.txt`) | Giải thích nguyên nhân sai lệch |
| :---: | :--- | :---: | :---: | :--- |
| **1** | Phân vị Stress trong **bảng tóm tắt §3.4** (bước AI đồng bộ số liệu từ `statistics.json`) | Lấy dòng `Total` của `statistics.json` (bản `30/11`: `247 / 776 / 878 / 1,014.99 ms`; bản `02/12`: `246 / 808 / 907 / 1,090 ms`) | Raw `.jtl` (`n = 34,365` mẫu, sort `elapsed`): p50 (index `17,182`) = **`95 ms`**; p90 (index `30,928`) = **`702 ms`**; p95 (index `32,646`) = **`831 ms`**; p99 (index `34,020`) = **`1,032 ms`**; `Max = 1,358 ms` | Lỗi nằm ở **bước cập nhật bảng tóm tắt §3.4**: AI lấy dòng `Total` của JMeter dashboard (`statistics.json`, ước lượng/tổng hợp theo label) thay vì phân vị gộp trên toàn bộ mẫu raw. §3.4 nay đã đồng bộ hoàn toàn theo raw `.jtl`. |
| **2** | Thời gian thiết lập kết nối trung bình (`AvgConn`) | `0.02–0.06 ms` | Cột `Connect` trên `34,365` mẫu: `mean =` **`0.0139 ms`**, `p95 = 0 ms`, `max =` **`23 ms`** | AI nêu một khoảng ước lượng không kèm phép tính cụ thể trong log — lỗi mô hình khi "làm tròn bằng cảm nhận" thay vì xuất công thức. Kết luận loại trừ nghẽn thiết lập TCP vẫn đúng, nhưng số dẫn chứng chính xác là `0.0139 ms`. |
| **3** | Quan hệ giữa `p95` và số virtual user | "`p95` tăng từ `19 ms` ở `61 VUs` lên `924.4 ms` ở `150 VUs`" | Cửa sổ thời gian `[30–60 s]` (`allThreads` ramp từ `31` lên `61`, không phải tại `61 VU`) có `p95 = 24 ms` (bản cũ `19 ms`). Theo bucket đồng thời: `70–79 VUs` `p95 =` **`64 ms`**; `150–159 VUs` `p95 =` **`927 ms`** (`1,037 ms` cho nhóm ghi); cửa sổ `[210–240 s]` `p95 =` **`1,004 ms`** | AI trộn hai cách chia dữ liệu (theo cửa sổ thời gian và theo mức đồng thời) nên ghép một p95 thấp của giai đoạn ramp với một p95 cao của giai đoạn plateau. Đây là lỗi thao tác dữ liệu. |
| **4** | Ngưỡng SLA Transactional ở mức "tải thường `≤ 30–60 VUs`" | `p95 ≤ 30 ms` | Theo bucket đồng thời cho 3 endpoint ghi: `40–49 VUs` đã chạm **`34 ms`**, `70–79 VUs` = **`67 ms`**, `80–89 VUs` = **`131 ms`**, `90–99 VUs` = **`137 ms`** | AI ngoại suy tuyến tính từ Load `20 VUs` (`p95 = 12–13 ms`) mà bỏ qua điểm gãy khi SQLite bắt đầu tranh chấp ghi; vì vậy mốc VU đi kèm ngưỡng bị lạc quan. Cần giới hạn "`≤ 30–40 VUs`" hoặc nâng ngưỡng p95 tương ứng. |

- **Không tính là lỗi AI:** con số tổng gộp tỷ lệ lỗi Stress (bản `02/12`: `6,146 / 34,365 = 17.8845%`) đã được AI tách rõ giữa lỗi `DurationAssertion` (`6,145 / 34,362 = 17.8831%`, `0%` lỗi HTTP ở luồng chính) và `1` lỗi `HTTP 403` cố ý ở `TD_03`. Bảng §3.4 tách riêng cột `HTTP Error (%)` và `SLA Violation Rate (%)` để tránh hiểu nhầm.
- **Các nhận định còn lại của AI ở §4.1 đã được kiểm chứng và nhất quán với raw `.jtl` mới nhất:** hiện tượng phình payload `GET /api/categories` (`1,525 B → 236,048 B`, `Max = 266,833 B`) do `startnextloop` bỏ qua bước `DELETE` (`7,823 POST` vs `3,395 DELETE`, tồn dư `4,428` bản ghi); và hàng đợi đồng đều trên cả 5 endpoint khi Spike (`Mean = 501.57–523.44 ms`, trong đó `02_GET_Categories` không verify JWT vẫn mất `501.57 ms`). Output chi tiết xem tại `results/jtl_analysis.txt`.

### 4.3 Đánh giá các đề xuất tối ưu hóa của AI (Feasible vs. Hallucinated)

| STT | Đề xuất tối ưu hóa của AI | Phân loại | Lập luận gắn với kiến trúc thực tế của EShop (Node.js + Express + SQLite3) |
| :---: | :--- | :---: | :--- |
| **1** | Bật SQLite WAL mode + `synchronous = NORMAL` + `busy_timeout` | **Feasible** | `database.js:5–11` mở `new sqlite3.Database(dbPath)` và không set bất kỳ `PRAGMA` nào → SUT đang dùng rollback journal + `synchronous = FULL`. Bật WAL cho phép reader chạy song song với writer, giảm việc `GET /api/categories` bị chặn khi `POST/PUT/DELETE` đang ghi; `busy_timeout` giảm lỗi `SQLITE_BUSY`. **Giới hạn:** SQLite vẫn chỉ cho 1 writer tại một thời điểm nên WAL không xóa hàng đợi ghi; mức giảm p95 `40–60%` của AI chỉ là ước lượng, phải benchmark lại. |
| **2** | Phân trang `GET /api/categories` + `INDEX` trên `users(email)` | **Feasible** | `server.js:243–247` dùng `SELECT * FROM categories` không `LIMIT`/`OFFSET`; raw cho thấy bytes trung bình của GET tăng từ `1,525 B` (`[0–30 s]`) lên `236,048 B` (`[210–240 s]`, max `266,833 B`) khi bảng phình → phân trang là đúng hướng. `database.js:53` khai báo `email TEXT` **không** `UNIQUE` → login phải full table scan, nên thêm index là hợp lệ. **Lưu ý:** với 2 user seed, index gần như không cải thiện p95 login; con số "giảm `60–80%`" phụ thuộc việc chặn phình dữ liệu, không chỉ thêm index. |
| **3** | In-memory Cache (`node-cache` / `Map`) cho `GET /api/categories` | **Feasible (có điều kiện)** | `server.js:570` chạy một process Node duy nhất; cache `Map` TTL ngắn + invalidate ngay trong 3 route ghi (`server.js:249–278`) là khả thi và giảm được chi phí đọc/serialize. **Điều kiện:** chỉ đúng khi SUT chạy single-instance; nếu có instance thứ hai hoặc ghi trực tiếp vào SQLite (import CSV/admin) thì dễ trả dữ liệu cũ. Cache không giải quyết tranh chấp ghi. |
| **4** | Chỉ `UPDATE users` khi `login_attempts > 0` ở `/api/login` + check `role === 'admin'` (`FR-12`) | **Feasible** | `server.js:46–50` đang chạy `UPDATE users SET login_attempts = 0, locked_until = NULL` sau **mọi** lần đăng nhập đúng → có thể bỏ khi `login_attempts = 0` và `locked_until = NULL`. `server.js:100–110` chỉ `jwt.verify` rồi `next()`, **không** kiểm tra `req.user.role === 'admin'` → đây là lỗ hổng phân quyền thật của FR-12. Đề xuất đúng, nhưng chủ yếu là fix correctness/security; mức giảm p95 login `50–70%` của AI là ước lượng không có bằng chứng. |
| **5** | Cache kết quả `jwt.verify` / tái sử dụng JWT token theo phiên | **Hallucinated** | `jwt.verify` HS256 tại `server.js:105` là phép CPU rất nhỏ; `GET /api/categories` (`server.js:243`) là endpoint public, **không** verify JWT, vẫn có mean `501.57 ms` dưới Spike (`501.57–523.44 ms` trên cả 5 endpoint) → độ trễ là hàng đợi server/DB, không phải chi phí verify. Cache verify còn làm mất khả năng thu hồi token; "tái sử dụng token" là thay đổi kịch bản test, không phải tối ưu backend. |
| **6** | Input validation sớm + Bulk CRUD transaction trong SQLite | **Feasible (một phần)** | Validate `name` trước khi chạm DB là hợp lý vì `server.js:249–255` và `server.js:257–267` đang `INSERT`/`UPDATE` trực tiếp, không kiểm tra dữ liệu. Tuy nhiên "bulk endpoint" **không tồn tại** trong API hiện tại → là tính năng mới, không phải tối ưu cấu hình; với luồng hiện tại chỉ 1 INSERT/lần, gộp transaction không cải thiện p95. Các con số "`15–25%` / `30–40%`" là ảo giác vì không có phép đo. |
| **7** | SQLite Connection Pool (`poolSize = 10`) hoặc chuyển PostgreSQL + `pg.Pool` | **Hallucinated** | `database.js:1–11` dùng `sqlite3` với một handle tới file; "connection pool `poolSize = 10`" không phải API chuẩn của driver và không thay đổi cơ chế **single-writer + file lock** của SQLite → không giải quyết điểm nghẽn đã đo. PostgreSQL + `pg.Pool` khả thi về lý thuyết nhưng là migration kiến trúc (đổi driver, schema, transaction), không phải tối ưu cấu hình và vượt phạm vi SUT hiện tại. |

- **Tổng hợp:** `4` đề xuất **Feasible** (#1–#4), `1` **Feasible một phần** (#6), `2` **Hallucinated** (#5, #7). Các mức cải thiện p95/error rate mà AI nêu chỉ nên xem là **giả thuyết**, cần benchmark lại sau khi áp dụng.

---

## 5. Nhiệm vụ 3 — Đề xuất Kiểm thử Hiệu năng Liên tục (Continuous Performance Testing — G9.6)

### 5.1 Mô hình & Quy tắc kích hoạt theo Commit của SUT

> Mô hình đề xuất gồm bốn tầng: **Observe** (theo dõi commit) → **Classify** (đọc `git diff`) → **Execute** (chọn Load / Stress / Spike / Endurance) → **Judge** (so p95 với baseline). Mục tiêu là chỉ dùng thời gian CI cho những thay đổi thực sự có khả năng ảnh hưởng đến API backend, đồng thời không bỏ sót suy giảm hiệu năng do thay đổi dây chuyền (dependency, schema, middleware).

#### 5.1.1 Nguồn sự kiện & cách theo dõi commit

SUT là repo upstream `https://github.com/ttbhanh/eshop-sut` (nhánh `main`), hiện **không có `.github/workflows`**, `backend/package.json` không có script `start` (còn script `test` chỉ là placeholder `echo "Error: no test specified" && exit 1`), và `run_servers.sh` chứa đường dẫn tuyệt đối của tác giả (`/Users/hanhtran/...`) cùng lệnh `killall node`. Vì vậy không thể giả định webhook/CI đã tồn tại; mô hình phải chỉ rõ cách dựng nguồn sự kiện:

- **Phương án chính — fork + GitHub Actions:** fork SUT về tài khoản sinh viên, bật Actions trên fork; một workflow `sync-upstream` chạy theo lịch để `git fetch upstream main` và fast-forward nhánh theo dõi. Mọi commit mới của upstream sẽ xuất hiện như một push trên fork và kích hoạt pipeline. Cách này có native `pull_request`/`push` event và cho phép comment kết quả vào PR.
- **Phương án dự phòng — pinned SHA + poller:** nếu không muốn/không thể fork, đưa SUT vào repo HW dưới dạng submodule hoặc ghi SHA vào `sut.lock`; một job `schedule` (15 phút/lần) so `git ls-remote https://github.com/ttbhanh/eshop-sut main` với SHA đã lưu, nếu khác thì gọi `repository_dispatch` để chạy pipeline với `base_sha`/`head_sha`. Cách này không cần quyền trên upstream nhưng trễ tối đa 15 phút và không có sự kiện PR của SUT.

| Sự kiện | Kích hoạt khi | Vai trò |
| :--- | :--- | :--- |
| `pull_request` (opened / synchronize / reopened) | Có PR trên fork hoặc repo theo dõi | Gate nhanh trước khi merge |
| `push` lên `main` | Commit đã merge | So baseline chính thức, cập nhật lịch sử |
| `schedule` 02:00 hằng ngày | Không phụ thuộc commit | Chạy đủ bộ, làm mới baseline, phát hiện trôi theo thời gian |
| `workflow_dispatch` | Chạy tay | Tái hiện lỗi, kiểm tra sau khi đổi runner/hạ tầng |
| `release` / tag | Chuẩn bị phát hành | Chạy đủ bộ + lặp 3 lần để chốt baseline |

Workflow dùng `fetch-depth: 0` để có `base.sha` và `head.sha`; với push, dùng `github.event.before...github.event.after`. Với poller, lưu `last_seen_sha` trong cache/artifact và chỉ dispatch khi SHA thay đổi.

#### 5.1.2 Bộ lọc quyết định theo `git diff`

Vì backend của SUT là **monolith** (`backend/server.js` chứa toàn bộ route), lọc theo tên file là chưa đủ: một thay đổi nhỏ trong `server.js` có thể chạm đúng route `GET /api/categories`, trong khi thay đổi ở route `coupons` lại không nằm trong luồng test. Đề xuất lọc **hai tầng**:

1. **Tầng path** — phân loại file/hunk bằng `git diff --name-only` và `dorny/paths-filter`.
2. **Tầng hunk/symbol** — với `backend/server.js` và `backend/database.js`, đọc `git diff -U0` và tìm các mẫu: `authenticateToken`, `app.post("/api/login"`, `app.(post|put|delete)("/api/categories`, `db.run`, `db.all`, `db.prepare`, `PRAGMA`, `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, `JSON.parse`, vòng lặp trên `rows`, `fs.` trong request path, `jwt.`. Nếu không phân loại được (binary, diff quá lớn, file lạ) thì **mặc định chạy full** — fail-safe.

| Lớp thay đổi | Ví dụ trong SUT | Xử lý mặc định |
| :--- | :--- | :--- |
| **DOC / UI** | `*.md`, `setup_guide.md`, `frontend-web/**`, `frontend-admin/**`, ảnh | Bỏ qua perf; chỉ build/lint |
| **COLD** | Comment, format, route tĩnh trong `server.js`; `run_servers.sh`, `.gitignore` | Smoke 1 VU để chắc server còn khởi động |
| **WARM** | Route ngoài luồng categories (`products`, `orders`, `cart`, `coupons`) nhưng không đổi DB/middleware | Load ngắn |
| **HOT** | `authenticateToken`, `/api/login`, CRUD `/api/categories`, middleware dùng chung | Load + Stress + Spike |
| **DB / DEP** | `backend/database.js` (schema, seed, query, `PRAGMA`), `backend/package*.json`, đổi Node/Express/sqlite3 | Full, gồm Endurance ở nightly |
| **UNKNOWN** | Diff lớn, file nhị phân, không khớp bảng trên | T2 + duyệt tay trên PR; T3 trên main; T4 nightly |

Bảng quyết định theo sự kiện (ô `✓` là chạy, `—` là bỏ qua):

| Lớp thay đổi | PR: Load | PR: Stress | PR: Spike | PR: Endurance | Merge `main`: Load | Merge `main`: Stress | Merge `main`: Spike |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| DOC / UI | — | — | — | — | — | — | — |
| COLD | ✓ 60 s | — | — | — | — | — | — |
| WARM | ✓ 60 s | — | — | — | ✓ 3 phút | — | — |
| HOT | ✓ 60 s | — | — | — | ✓ 3 phút | ✓ 4 phút | ✓ 90 s |
| DB / DEP | ✓ 60 s | — | — | — | ✓ 3 phút | ✓ 4 phút | ✓ 90 s |
| UNKNOWN | ✓ 60 s + duyệt tay | — | — | — | ✓ + duyệt tay | ✓ + duyệt tay | ✓ + duyệt tay |

**Nightly / release:** không phụ thuộc bảng trên — luôn chạy **T4** gồm Load + Stress + Spike + **Endurance**, vì mục tiêu là phát hiện trôi hiệu năng và memory leak theo thời gian, không phải gate theo diff.

Quy tắc bổ sung:

- **Endurance không chạy trên PR** vì 12 phút + theo dõi RAM/CPU làm chậm vòng phản hồi; chỉ chạy nightly hoặc trước release.
- Thay đổi **chỉ ở frontend** không làm thay đổi API backend, nhưng nếu frontend đổi cách gọi API (query string, payload) thì phải chạy thêm contract test; không tính là perf test.
- Thay đổi **`backend/database.sqlite`** (file DB nhị phân) không tự kích hoạt full nếu `database.js` không đổi, vì `database.js` drop và seed lại toàn bộ bảng mỗi lần khởi động (`database.js:15–20`, `83–111`).
- Nếu diff chạm cả `authenticateToken` và `database.js`, nâng thẳng lên **DB / DEP** thay vì chỉ HOT.
- `UNKNOWN` không được bỏ qua: PR chạy T2 kèm duyệt tay, `main` chạy T3 kèm duyệt tay; nightly vẫn tự động chạy T4 vì đã có lịch cố định.

#### 5.1.3 Phân tầng kịch bản & ngân sách thời gian

Cả bốn JMX đã được tham số hóa bằng `${__P(threads,...)}`, `${__P(rampup,...)}`, `${__P(duration,...)}`, nên cùng một file vừa chạy smoke vừa chạy full mà không cần tạo plan mới:

| Tier | Kịch bản & tham số | Thời gian | Dùng khi |
| :--- | :--- | :---: | :--- |
| **T0 — Skip** | Không chạy JMeter | 0 | DOC / UI |
| **T1 — Smoke** | `Load` với `-Jthreads=1 -Jrampup=1 -Jduration=60` | ~1 phút | COLD; kiểm tra server sống, không 5xx |
| **T2 — PR Load** | `Load` với `-Jthreads=10 -Jrampup=10 -Jduration=60` | ~1,5 phút | WARM/HOT/DB trên PR |
| **T3 — Main regression** | `Load` `20/40/180` + `Stress` `150/150/240` + `Spike` `120/5/90` | ~10 phút | HOT/DB sau merge |
| **T4 — Nightly full** | T3 + `Endurance` `30/60/720` | ~22 phút | Nightly, release |

- Tất cả chạy headless: `jmeter -n -t <plan>.jmx -l <run>.jtl -e -o <report_dir> -J...`; dùng đúng `data/admin_categories.csv`.
- **Không đổi định nghĩa p95 giữa các lần**: baseline Task 2 tính trên toàn bộ mẫu bằng nearest-rank, nên pipeline giữ nguyên định nghĩa. Nếu muốn loại warm-up, phải tái lập baseline và ghi rõ phiên bản.
- **Lặp để giảm nhiễu:** PR chạy 1 lần; main chạy 1 lần và tự động chạy lại 1 lần nếu kết quả rơi vào ngưỡng WARN; nightly chạy 1 lần đủ bộ để theo dõi xu hướng và memory leak. Chỉ lặp **3 lần lấy trung vị** khi release hoặc khi cần tái lập baseline; không lặp 3 lần ở mọi PR vì chi phí tăng gấp ba mà giá trị phát hiện sớm không tương xứng.

#### 5.1.4 Chuẩn hóa môi trường & dữ liệu trước mỗi lần đo

- **Runner cố định:** self-hosted runner (hoặc máy lab) với cùng cấu hình CPU/RAM/SSD; ghim JMeter `5.6.3` (đã khai báo trong JMX), JDK, Node.js và phiên bản `sqlite3`. Không chạy song song job khác trên cùng runner.
- **Khởi động SUT đúng cách:** `node backend/server.js` (không dùng `npm start` vì `package.json` trỏ tới `index.js` không tồn tại); chờ health check `GET /api/categories` trả `200` trước khi bắt đầu JMeter.
- **Reset dữ liệu:** `database.js` drop và seed lại toàn bộ bảng ngay khi server khởi động (`database.js:15–20`, `83–111`) → restart server giữa các kịch bản là đủ để có cùng seed (3 categories, 2 users, 5 products, 4 coupons). Không dùng lại file DB sau một lần Stress.
- **Reset FR-02:** `tearDown` của Stress đăng nhập sai để khóa `test@eshop.com`; restart server (hoặc chạy `UPDATE users SET login_attempts = 0, locked_until = NULL`) trước kịch bản kế tiếp.
- **Chống phình dữ liệu:** Stress dùng `startnextloop` nên để lại ~`4,428` category dư (Task 2); nếu không reset, `GET /api/categories` sẽ trả payload lớn dần và làm p95 trôi (thực nghiệm đã chứng minh ở phiên Spike khi không restart DB sau Stress, payload ~`270 KB` đẩy Spike p95 lên `694 ms`). Pipeline ghi thêm `GET bytes avg` như chỉ số phụ để phát hiện hiện tượng này.
- **Không dùng `run_servers.sh`** vì script hardcode đường dẫn máy tác giả và `killall node` có thể giết process khác; thay bằng script có PID file, `trap` dọn process, và kiểm tra health.
- **Cùng topology:** JMeter và SUT chạy trên cùng máy qua loopback giống baseline Task 2. Nếu đổi sang runner khác hoặc chạy phân tán, phải tạo **baseline mới** với fingerprint mới, không so trực tiếp với số cũ.

#### 5.1.5 Baseline & quy tắc gắn cờ suy giảm p95

**Nguồn số liệu:** tính trực tiếp từ raw `.jtl` bằng nearest-rank (sẽ mở rộng `analyze_jtl.py` — hiện đang xuất `results/jtl_analysis.txt` — thêm đầu ra `metrics.json`), **không dùng dòng `Total` của `statistics.json`** — bài học Task 2 cho thấy dòng này không phải phân vị gộp trên toàn bộ mẫu. Tập mẫu dùng cho p95 hiệu năng **loại `TD_01`–`TD_03`**; riêng `TD_03` (HTTP `403` cố ý) chỉ dùng để xác nhận FR-02, không gộp vào error rate — tránh lặp lại lỗi diễn giải ở Task 2.

**Baseline lưu ở đâu:** `perf/baselines/<scenario>.json` trong repo HW (không ghi vào upstream SUT), gồm:

```json
{
  "scenario": "stress",
  "params": {"threads": 150, "rampup": 150, "duration": 240},
  "commit": "<sha>",
  "runner_fingerprint": "DESKTOP-P5540-i7-9850H-16GB-Win11",
  "versions": {"jmeter": "5.6.3", "node": "24.11.0", "sqlite3": "6.0.1"},
  "seed_hash": "<hash của database.js>",
  "n": 34365,
  "p50": 95, "p90": 702, "p95": 831, "p99": 1032,
  "error_pct": 17.88,
  "throughput": 143.43,
  "per_endpoint": {"01_POST_Login": {"p95": 555}, "...": {}},
  "baseline_version": 1
}
```

**Cách chọn baseline:** trung vị p95 của **5 lần PASS gần nhất trên `main`** có cùng `runner_fingerprint`, cùng tham số và cùng `seed_hash`; tối thiểu 3 lần. Nếu chưa đủ (dưới 3 lần), các lần chạy đầu tiên chỉ ghi nhận (informational), chưa dùng để chặn merge.

**Công thức gắn cờ:**

```text
Δ% = (p95_hien_tai - p95_baseline) / p95_baseline × 100
WARN  nếu p95_hien_tai > max(p95_baseline × 1.10, p95_baseline + 3 ms)
FAIL  nếu p95_hien_tai > max(p95_baseline × 1.15, p95_baseline + 5 ms)
```

Với Stress, nới ngưỡng tuyệt đối vì p95 ở vùng bão hòa dao động mạnh: WARN `max(base × 1.10, base + 15 ms)`, FAIL `max(base × 1.15, base + 20 ms)`. Với từng endpoint, dùng WARN `max(base × 1.15, base + 10 ms)` và FAIL `max(base × 1.20, base + 15 ms)` để tránh p95 tổng che lấp một endpoint xấu (ví dụ `03_POST_Create_Category` có p95 `958 ms` trong khi p95 tổng là `831 ms`).

| Kịch bản | Baseline p95 hiện tại | Ngưỡng WARN | Ngưỡng FAIL | Trần tuyệt đối |
| :--- | :---: | :---: | :---: | :---: |
| Load | `12 ms` | `15 ms` | `17 ms` | `30 ms` |
| Stress | `831 ms` | `914 ms` | `956 ms` | Error SLA `> 500 ms` ≤ `22%` |
| Spike | `694 ms` | `763 ms` | `798 ms` | `850 ms` *(DB sạch: `600 ms`)* |
| Endurance | `16 ms` | `19 ms` | `21 ms` | `30 ms`; RAM tăng ≤ `20%` |

**Các cổng bổ sung (không chỉ p95):**

- **Error rate:** với Load/Spike/Endurance, FAIL nếu tăng ≥ `0.5` điểm % hoặc vượt `1%`. Với Stress, FAIL nếu tỷ lệ vi phạm SLA `> 500 ms` tăng ≥ `2` điểm % so với baseline `17.88%`, hoặc vượt trần `22%`.
- **Throughput:** WARN khi giảm `> 5%`, FAIL khi giảm `> 10%` so với baseline cùng tham số.
- **Payload:** WARN khi `GET bytes avg` tăng `> 10%`, FAIL khi tăng `> 25%` — dấu hiệu test để lại dữ liệu hoặc query không phân trang.
- **Endurance:** FAIL nếu RAM cuối kỳ tăng `> 20%` so với đầu kỳ, hoặc p95 quartile cuối `> 1.2×` quartile đầu (memory leak/trôi hiệu năng).
- **Kết nối:** kiểm tra cùng đại lượng `Connect p95` (baseline `0 ms` ở loopback) — nếu `Connect p95 > 10 ms` hoặc `Connect max > 50 ms` (baseline `max = 23 ms`), gắn cờ riêng là lỗi hạ tầng/TCP để không nhầm thành hồi quy backend.

**Vòng đời cờ:**

1. `PASS` → không làm gì; nếu là `main`, ghi nhận vào lịch sử baseline.
2. `WARN` → comment vào PR (không chặn merge), mở issue theo dõi nếu lặp lại.
3. `FAIL` → chặn merge trên PR hoặc mở GitHub Issue + thông báo trên `main`; tự động chạy lại **một lần** để loại nhiễu, chỉ chốt FAIL nếu lần hai vẫn vượt ngưỡng.
4. Hai lần `WARN` liên tiếp trên cùng commit/scenario → nâng thành `FAIL`.
5. Baseline chỉ được **promote** sau 2 lần `PASS` liên tiếp trên `main` **và** khi cửa sổ baseline đã có tối thiểu 3 lần `PASS`; giai đoạn bootstrap (chưa đủ 3) chỉ ghi nhận, không chặn merge. Không cập nhật baseline từ lần FAIL. Rebaseline thủ công (đổi runner, nâng JMeter/Node, đổi seed) phải ghi lý do và tăng `baseline_version`.

#### 5.1.6 Artifact & phản hồi

Mỗi lần chạy lưu `*.jtl`, HTML report, `metrics.json`, `baseline_diff.json`, fingerprint môi trường và SHA commit; thời gian lưu tối thiểu 90 ngày. PR nhận bảng tóm tắt: scenario, p95 baseline, p95 hiện tại, Δ%, error rate, throughput, kết luận `PASS/WARN/FAIL`. Trên `main`, FAIL tự mở issue kèm link artifact và ba dòng log gần nhất; không gửi thông báo cho WARN trên PR để tránh nhiễu.

### 5.2 Lưu đồ (Flow Chart)

Sơ đồ dưới đây hiện thực hóa bốn tầng ở §5.1: **Observe** (nhận commit/PR/lịch), **Classify** (lọc `git diff`), **Execute** (reset môi trường và chạy đúng tier), **Judge** (so p95 với baseline và gắn cờ). Nhánh `Nightly / release` bỏ qua bộ lọc diff và chạy thẳng tier đầy đủ; nhánh `UNKNOWN` mặc định chạy full để không bỏ sót thay đổi khó phân loại.

```mermaid
flowchart TD
    subgraph OBS["1. Observe"]
        S([SUT commit / PR / schedule]) --> E{Loại sự kiện}
        E -->|PR hoặc push main| D[Fetch base...head + git diff]
        E -->|Nightly / release / dispatch| FULL[T4: Load + Stress + Spike + Endurance]
    end

    subgraph CLS["2. Classify"]
        D --> P[Lọc path: backend / frontend / docs]
        P --> H[Lọc hunk / symbol trong server.js và database.js]
        H --> C{Lớp thay đổi}
        C -->|DOC / UI| SKIP[Skip perf: build + lint]
        C -->|COLD| T1[T1 Smoke 1 VU / 60 s]
        C -->|WARM| W1{PR hay main?}
        C -->|HOT| H1{PR hay main?}
        C -->|DB / DEP| D1{PR hay main?}
        C -->|UNKNOWN| U1{PR hay main?}
        W1 -->|PR| T2A[T2 Load 60 s]
        W1 -->|main| T2B[T2 Load 3 phút]
        H1 -->|PR| T2A
        H1 -->|main| T3[T3 Load + Stress + Spike]
        D1 -->|PR| T2A
        D1 -->|main| T3
        U1 -->|PR| T2U[T2 Load 60 s + duyệt tay]
        U1 -->|main| T3U[T3 + duyệt tay]
    end

    subgraph EXE["3. Execute"]
        FULL --> R
        T1 --> R
        T2A --> R
        T2B --> R
        T3 --> R
        T2U --> R
        T3U --> R
        R[Reset DB + restart SUT + health check] --> RUN[Chạy JMeter headless, raw .jtl]
        RUN --> MET[analyze_jtl.py xuất metrics.json]
    end

    subgraph JUD["4. Judge"]
        MET --> FP{Cùng runner fingerprint và tham số?}
        FP -->|Không| NEW[Ghi baseline mới - chỉ informational]
        FP -->|Có| G{So p95, error rate, throughput}
        G -->|PASS| OK[PASS]
        G -->|WARN| WARN[WARN: comment PR, không chặn]
        G -->|FAIL hoặc vượt trần tuyệt đối| FAIL[FAIL: chặn merge]
        WARN --> W2{2 lần WARN liên tiếp?}
        W2 -->|Có| FAIL
        W2 -->|Không| OK
        FAIL --> RETRY[Chạy lại 1 lần]
        RETRY --> R2{Vẫn FAIL?}
        R2 -->|Có| ISSUE[Mở issue / thông báo, giữ baseline]
        R2 -->|Không| OK
        OK --> UP{main + 2 PASS và đủ 3 mẫu?}
        UP -->|Có| PROMOTE[Promote baseline]
        UP -->|Không| KEEP[Giữ baseline]
    end

    SKIP --> DONE([Kết thúc])
    NEW --> DONE
    ISSUE --> DONE
    PROMOTE --> DONE
    KEEP --> DONE

    classDef pass fill:#d4edda,stroke:#28a745,color:#155724;
    classDef warn fill:#fff3cd,stroke:#ffc107,color:#856404;
    classDef fail fill:#f8d7da,stroke:#dc3545,color:#721c24;
    class OK,PROMOTE pass;
    class WARN,RETRY warn;
    class FAIL,ISSUE fail;
```

**Chú thích các điểm quyết định:**

1. **Nhánh bỏ qua:** chỉ `DOC / UI` đi thẳng tới `Skip perf`; mọi lớp còn lại đều chạy ít nhất T1/T2. `UNKNOWN` không được phép bỏ qua.
2. **Phân tầng theo sự kiện:** PR chỉ chạy tối đa T2 (60 s); merge `main` chạy tới T3; nightly/release chạy T4 có Endurance. Đây là điểm kiểm soát chi phí chính của mô hình.
3. **Reset trước khi đo:** mọi nhánh đều đi qua `Reset DB + restart SUT`, vì `database.js` drop/seed lại bảng và Stress để lại dữ liệu dư; không reset thì p95 của lần sau không so được với baseline.
4. **Judge theo fingerprint:** nếu runner/tham số khác baseline, kết quả chỉ mang tính thông tin, không dùng để chặn merge; tránh so sánh khập khiễng khi đổi máy hoặc đổi cấu hình JMeter.
5. **Chống nhiễu:** FAIL được chạy lại một lần; chỉ chốt FAIL nếu lần hai vẫn vượt ngưỡng. Hai WARN liên tiếp cũng nâng thành FAIL để không bỏ qua suy giảm từ từ.
6. **Baseline chỉ tiến, không lùi:** chỉ promote sau hai PASS liên tiếp trên `main` và khi đã đủ tối thiểu 3 lần PASS trong cửa sổ baseline; nhánh FAIL/ISSUE giữ nguyên baseline cũ để lần sau vẫn phát hiện được hồi quy.

### 5.3 Phân tích sự đánh đổi (Trade-offs)

Kiểm thử hiệu năng liên tục là bài toán phân bổ ngân sách CI và phát hiện tín hiệu trong nhiễu. Mô hình ở §5.1–5.2 cố tình không chạy đủ bốn kịch bản cho mọi commit: chi phí thời gian, độ nhạy của ngưỡng p95 và tỷ lệ cảnh báo giả là ba đại lượng đánh đổi trực tiếp. Mục này phân tích chi phí theo số liệu thời lượng thật của bốn JMX, các nguồn gây nhiễu đặc thù của EShop/SQLite, và cách giảm nhiễu mà không làm mất khả năng phát hiện hồi quy.

#### 5.3.1 Chi phí thời gian CI và hạ tầng

Giả định một tháng có **80 PR**, **20 lần merge `main`**, **30 đêm chạy nightly**; mỗi lần chạy cộng thêm khoảng **2–3 phút** setup (khởi động SUT, reset DB, health check, thu artifact). Thời lượng kịch bản lấy từ các JMX hiện có:

| Hạng mục | Thời gian mỗi lần | Tần suất/tháng | Tổng/tháng |
| :--- | :---: | :---: | :---: |
| T1 Smoke (PR COLD) | ~1 phút + 2 phút setup | 20 | ~1,0 giờ |
| T2 Load 60 s (PR) | ~1,5 phút + 2 phút setup | 80 | ~4,7 giờ |
| T3 Load + Stress + Spike (`main`) | ~10 phút + 3 phút setup | 20 | ~4,3 giờ |
| T4 đầy đủ + Endurance (nightly) | ~22 phút + 3 phút setup | 30 | ~12,5 giờ |
| Chạy lại do WARN/FAIL | +1 lần | 10–20% số lần | ~2–4 giờ |
| **Tổng** | | | **~24–27 giờ runner/tháng** |

So sánh với hai cực đoan:

- **Chạy full mọi PR:** `80 × 25 phút ≈ 33 giờ` chỉ cho PR, cộng main/nightly thành **~50 giờ/tháng**; thời gian phản hồi PR tăng từ **~3,5 phút** lên **~25 phút**, gấp khoảng 7 lần. Đây là mức không phù hợp với một nhóm nhỏ.
- **Chỉ chạy nightly:** chỉ tốn ~13 giờ/tháng nhưng phản hồi hồi quy chậm tới 24 giờ; một commit xấu có thể đã merge và kéo theo nhiều commit khác trước khi bị phát hiện.

Mô hình đề xuất nằm giữa hai cực đoan: **~25 giờ/tháng**, phản hồi PR dưới 5 phút, `main` dưới 15 phút, nightly đủ sâu để bắt leak. Chi phí ẩn cần tính thêm:

- **Runner chuyên dụng:** nếu dùng shared runner, nhiễu CPU/RAM làm p95 dao động và sinh cảnh báo giả; runner self-hosted hoặc máy lab cố định là điều kiện gần như bắt buộc. Chi phí là một máy/VM duy trì 24/7 và công cập nhật JMeter/JDK/Node.
- **Môi trường staging và seed DB:** SUT tự drop/seed khi khởi động nên không cần DB staging phức tạp, nhưng cần script khởi động/dọn process ổn định và dữ liệu CSV cố định.
- **Lưu artifact:** mỗi lượt Stress sinh ~34,365 dòng `.jtl`; lưu 90 ngày cho mọi lượt sẽ tốn vài GB. Nên nén, chỉ giữ HTML + `metrics.json` cho lượt PASS, giữ full `.jtl` cho lượt WARN/FAIL và các lượt dùng để chốt baseline.
- **Chi phí cơ hội:** mỗi phút CI là một phút developer chờ; vì vậy T4 chỉ chạy ban đêm, không chặn PR.

#### 5.3.2 Nguồn cảnh báo giả (false alarms)

Cảnh báo giả xảy ra khi pipeline báo WARN/FAIL nhưng code không hồi quy. Với EShop, các nguồn chính là:

| Nguồn nhiễu | Biểu hiện | Cách giảm |
| :--- | :--- | :--- |
| **Shared runner / CPU steal** | p95 tăng 10–30% ngẫu nhiên, không lặp lại | Runner chuyên dụng, fingerprint, không chạy job song song |
| **SQLite single-writer** | Stress p95 dao động mạnh (`831 ms`, max `1,358 ms`), một truy vấn chậm kéo lệch p95 | Gate Stress bằng error rate + sàn `base + 20 ms` (FAIL) thay vì chỉ `%`, lặp lấy trung vị |
| **JIT / GC / cold cache** | Request đầu chậm hơn, p95 nhạy với thời điểm đo | Warm-up cố định; không đổi định nghĩa p95 giữa các lần |
| **Dữ liệu trôi do `startnextloop`** | Stress để lại `4,428` category dư; `GET bytes` tăng `1,525 B → 236,048 B` | Restart SUT/reset DB trước mỗi kịch bản; thêm guard `GET bytes` |
| **Trạng thái FR-02** | `test@eshop.com` bị khóa sau `tearDown`, login trả `403` ở lần sau | Reset `login_attempts/locked_until` hoặc restart server |
| **Khác phiên bản** | JMeter/JDK/Node/sqlite3 đổi làm baseline lệch | Pin version, ghi fingerprint, tái lập baseline khi đổi |
| **Đo tài nguyên thủ công** | Task Manager lấy mẫu thưa, RAM/CPU dao động | Chỉ dùng làm tín hiệu phụ; leak kết luận bằng xu hướng nhiều điểm |

Độ nhạy ngưỡng là đánh đổi trực tiếp:

- **Quá chặt (ví dụ 5%):** Load baseline `12 ms`, 5% chỉ là `0.6 ms` — thấp hơn jitter bình thường, gần như mọi lần chạy sẽ WARN.
- **Quá lỏng (ví dụ 30%):** bỏ sót hồi quy `20%` — đúng loại hồi quy mà pipeline cần bắt.
- **Đã chọn:** `15%` kèm **sàn tuyệt đối**. Với Load `12 ms`, ngưỡng hiệu dụng là `max(13.8; 17) = 17 ms` — sàn `+5 ms` chiếm ưu thế, tránh bắt nhiễu ở số nhỏ. Với Stress `831 ms`, `max(956; 851) = 956 ms` — tỷ lệ `15%` chiếm ưu thế, phù hợp với biến động lớn ở vùng bão hòa.

Chi phí của cảnh báo giả không chỉ là thời gian chạy lại: mỗi FAIL giả tốn **30–60 phút** triage, làm chậm merge, và quan trọng hơn là tạo thói quen bỏ qua cảnh báo. Ngược lại, một FAIL bị bỏ sót có thể đưa hồi quy vào production. Vì vậy mô hình dùng **hai mức WARN/FAIL**, không dùng một ngưỡng duy nhất.

#### 5.3.3 Cách giảm nhiễu mà không giảm độ nhạy

1. **Cố định môi trường:** runner chuyên dụng, cùng CPU/RAM/OS, không chạy song song; ghi `runner_fingerprint` và từ chối so sánh nếu fingerprint khác.
2. **Reset xác định:** restart SUT trước mỗi kịch bản để `database.js` drop/seed lại; xóa lockout FR-02; dùng đúng `data/admin_categories.csv`.
3. **Cố định định nghĩa p95:** dùng raw `.jtl` + nearest-rank, loại `TD_*`; nếu đổi cách tính hoặc loại warm-up, phải tái lập baseline và tăng `baseline_version`.
4. **Lặp và lấy trung vị:** PR 1 lần; `main` tự chạy lại 1 lần nếu WARN; nightly 1 lần; release hoặc tái lập baseline chạy 3 lần. FAIL chỉ chốt sau lần chạy lại.
5. **Ngưỡng kép:** tỷ lệ `%` + sàn tuyệt đối + trần SLA; kiểm tra cả p95 tổng và p95 từng endpoint để một endpoint xấu không bị che lấp.
6. **Baseline bền vững:** trung vị 5 lần PASS trên `main`, cùng fingerprint/tham số/seed; không promote baseline từ lần FAIL; rebaseline thủ công phải ghi lý do.
7. **Tách tín hiệu chức năng khỏi hiệu năng:** `TD_03` HTTP `403` là kiểm tra FR-02, không tính vào error rate hiệu năng; lỗi setup (server không lên, health check fail) báo là **lỗi hạ tầng**, không phải hồi quy p95.
8. **Hai lần WARN liên tiếp mới FAIL:** giảm cảnh báo nhất thời; nhưng vẫn bắt được suy giảm từ từ. WARN chỉ comment PR, không chặn merge; FAIL mới chặn.
9. **Cô lập kịch bản flaky:** đánh dấu scenario biết là nhiễu, không tự động cập nhật baseline để "làm xanh"; nếu flaky kéo dài, tạm quarantine và mở issue điều tra.
10. **Đo lường chất lượng cảnh báo:** theo dõi tỷ lệ FAIL sau triage là thật hay giả; mục tiêu dưới ~10–15%. Nếu vượt 20% trong hai tuần, nới ngưỡng hoặc tăng số lần lặp; nếu có hồi quy lọt, siết lại.

#### 5.3.4 Chốt đánh đổi

| Lựa chọn | Được | Mất | Quyết định |
| :--- | :--- | :--- | :--- |
| PR chỉ chạy Load 60 s | Phản hồi nhanh, chi phí thấp | Không bắt được hồi quy chỉ lộ dưới Stress/Spike | Chấp nhận; `main` và nightly bù |
| `main` chạy T3 | Chặn hồi quy trước khi phát hành | ~13 phút/merge | Chấp nhận |
| Nightly chạy Endurance | Bắt leak/trôi hiệu năng | ~25 phút/đêm | Chấp nhận |
| Runner chuyên dụng | Giảm mạnh cảnh báo giả | Chi phí máy và bảo trì | Bắt buộc |
| Ngưỡng `15%` + sàn tuyệt đối | Ít nhiễu ở số nhỏ, vẫn bắt hồi quy lớn | Bỏ sót hồi quy nhỏ | Chấp nhận; WARN theo dõi |
| 2 WARN liên tiếp mới FAIL | Giảm false alarm | Chậm một vòng phản hồi | Chấp nhận |

Không có cấu hình nào tối ưu cho mọi tháng. Mô hình chọn điểm cân bằng **chi phí thấp cho PR, độ phủ cao cho `main`/nightly, ngưỡng có sàn tuyệt đối và quy trình review định kỳ**; tỷ lệ cảnh báo giả và số hồi quy lọt là hai chỉ số cần theo dõi để chỉnh ngưỡng theo dữ liệu thực tế.

---

## 6. Agent Skill

- **Tên Skill:** `perf-testing-workflow`
- **Mục tiêu & Phạm vi tái sử dụng:** Đóng gói trọn vẹn quy trình kiểm thử hiệu năng và phân tích log `.jtl` thô thành một Agent Skill chuẩn (`SKILL.md` + `scripts/parse_jtl.py`) để tái sử dụng cho bất kỳ nhóm endpoint REST API nào khác (ví dụ luồng Khách hàng `Login → Products → Cart → Checkout` hoặc CRUD Sản phẩm trên EShop). Skill áp dụng 5 giai đoạn có kỷ luật: (1) Khảo sát mã nguồn SUT & ánh xạ 3 nhóm `Auth-heavy`/`Read-heavy`/`Transactional`; (2) Sinh CSV & các `.jmx` Load/Stress/Spike/Endurance với 3 listener không trùng lặp, đường dẫn CSV động, `JSONPathAssertion`, tham số `${__P(...)}` và cô lập `tearDown` lockout; (3) Smoke check & chạy CLI Non-GUI kèm reset DB/lockout sạch giữa các lần chạy; (4) Chạy `scripts/parse_jtl.py` tính chính xác phân vị nearest-rank trực tiếp từ raw `.jtl` (loại trừ prefix `TD_`, tách `HTTP Error` vs `SLA Error`, xuất `metrics.json` + bảng Markdown và hỗ trợ kiểm tra hồi quy `--baseline` cho Task 3); (5) Đánh giá đề xuất tối ưu dựa trên mã nguồn thực tế (`Feasible` vs `Hallucinated`) và ghi nhật ký AI Audit.
- **Đường dẫn mã nguồn Skill:**
  - `agent-skill/perf-testing-workflow/SKILL.md`
  - `agent-skill/perf-testing-workflow/scripts/parse_jtl.py` *(đã kiểm chứng chạy thực tế trên cả 4 tệp `.jtl` trong `results/`, khớp 100% số liệu `analyze_jtl.py`)*
- **Video minh họa sử dụng Skill end-to-end (YouTube Unlisted):** https://youtu.be/ghvZ1EPDNMA

---

## 7. Kết luận & Phụ lục

### 7.1 Kết luận chung

Bài HW05 đã đi từ đo lường thực nghiệm đến một mô hình kiểm thử hiệu năng liên tục có thể vận hành. Ở Task 1, Load và Endurance cho thấy EShop ổn định ở tải nhẹ: Load đạt `11.89 RPS`, `p95 = 12 ms`, `0%` lỗi (`node` CPU `0.3%`, RAM `25.8 MB`); Endurance giữ `19.12 RPS`, `p95 = 16 ms`, `Max = 41 ms`, RAM `37.2 MB`, CPU `0.5%` và không có dấu hiệu leak. Stress là điểm gãy rõ ràng: từ `+121.84 s` (`124` VUs) bắt đầu xuất hiện vi phạm SLA `500 ms`; tổng cộng `6,145` mẫu vượt ngưỡng trên luồng chính (`17.88%`, toàn bộ vẫn `HTTP 200`), `p95 = 831 ms`, `Max = 1,358 ms`, tập trung ở `POST/PUT` category (`node` CPU `6.5%`, RAM `130.7 MB`). Spike đạt `135.17 RPS`, `p95 = 694 ms`, `0%` lỗi HTTP (`node` CPU `4.4%`, RAM `201.8 MB`) và xác nhận ảnh hưởng của dữ liệu tồn dư khi chưa reset DB sau Stress. Nguyên nhân cốt lõi là SQLite chỉ cho một writer tại một thời điểm, cộng với hiện tượng phình dữ liệu do `startnextloop` để lại `4,428` bản ghi (`7,823 POST` so với `3,395 DELETE`), làm payload `GET /api/categories` tăng từ `1,525 B` lên `236,048 B`.

Task 2 cho thấy AI phân tích raw `.jtl` nhanh và phần lớn đúng, nhưng vẫn mắc các lỗi con người dễ bỏ qua: lấy dòng `Total` của `statistics.json` (bản mới: `246/808/907/1,090 ms`) thay vì phân vị gộp trên raw (`95/702/831/1,032 ms`), ước lượng `AvgConn` không kèm phép tính (`0.0139 ms` thực tế), trộn p95 theo cửa sổ thời gian với p95 theo số VU, và đặt ngưỡng Transactional `p95 ≤ 30 ms` lạc quan so với điểm gãy thực tế. Trong 7 đề xuất tối ưu, 4 đề xuất khả thi (#1–#4), 1 khả thi một phần (#6), 2 là ảo giác (#5 cache `jwt.verify`, #7 connection pool cho SQLite). Bài học là **raw `.jtl` phải là nguồn số liệu gốc**; mọi bảng tóm tắt, dashboard hay câu trả lời của AI đều phải được kiểm chứng lại bằng script độc lập (`analyze_jtl.py`).

Task 3 chuyển các kết quả một lần đo thành cơ chế phòng ngừa (trình bày ở §5.1–5.3): theo dõi commit của SUT, phân loại `git diff` theo path và hunk, chỉ chạy đúng tier (smoke/load/stress/spike/endurance), reset DB và môi trường trước mỗi lần đo, rồi so p95 với baseline trên raw `.jtl`. Cơ chế WARN/FAIL, chạy lại một lần, hai WARN liên tiếp và baseline chỉ promote sau hai PASS liên tiếp (khi đã đủ tối thiểu 3 mẫu) giúp giảm cảnh báo giả mà vẫn bắt được hồi quy. Phân tích trade-off cho thấy mô hình tốn khoảng `24–27 giờ runner/tháng` theo giả định 80 PR, 20 merge và 30 nightly — rẻ hơn nhiều so với chạy full mọi PR (`~50 giờ/tháng`) nhưng vẫn nhanh hơn chỉ chạy nightly.

Bài học xuyên suốt là vai trò của con người trong quy trình AI-First: AI có thể đề xuất ngưỡng, đọc log và viết pipeline, nhưng con người phải xác minh số liệu, hiểu kiến trúc SUT (SQLite single-writer, monolith `server.js`, seed DB khi khởi động) và quyết định đánh đổi chi phí. Hạn chế của bài là mới đo trên một máy (`DESKTOP-P5540`), một phiên bản SUT và chưa có CI thật; hướng phát triển là fork SUT + GitHub Actions, runner chuyên dụng, baseline nhiều phiên bản và cân nhắc PostgreSQL nếu tải ghi tăng. Với phạm vi hiện tại, mô hình đã đủ để biến kiểm thử hiệu năng từ một hoạt động cuối kỳ thành một cổng hồi quy nhẹ, có bằng chứng và có thể lặp lại.

### 7.2 Danh mục Phụ lục bắt buộc

- **AI Audit Report:** `AI_Audit_Report.md` & `AI_Audit_Report.pdf`
- **AI Critique (273 từ):** `AI_Critique.md` & `AI_Critique.pdf`
- **Biểu mẫu Khai báo Sử dụng AI:** `AI_Disclosure.md` & `AI_Disclosure.pdf`
- **Bảng Kiểm Quyền Riêng tư & Sử dụng AI Có Trách nhiệm:** `AI_Privacy_Checklist.md` & `AI_Privacy_Checklist.pdf`
- **Nhật ký tương tác AI (27 lượt nguyên văn):** `prompt_log.md`
- **Nhật ký Git Commit:** `git_commit_log.txt`

### 7.3 Tài liệu tham khảo

- Đề bài `2026.HW05.Performance Testing_Vi.md`
- Mã nguồn SUT EShop: `https://github.com/ttbhanh/eshop-sut`
- ISTQB Foundation Level Syllabus (latest edition).
- Hardman, P. (2025). *A Post-AI Learning Taxonomy.*
- Fuster Rabella, M. (2025). *OECD Education Working Paper No. 338.*
- Anthropic (2025). *Building Reliable AI Test Agents.*

### 7.4 AI Critique (273 từ) & Mandatory Disclosure

Trong HW05, AI hỗ trợ khảo sát backend EShop, sinh test plan JMeter, phân tích log, đề xuất pipeline kiểm thử liên tục và đóng gói Agent Skill. Tuy nhiên, quá trình rà soát bộc lộ nhiều sai sót đáng kể. Ở Task 1, các tệp `.jmx` do AI sinh ban đầu hardcode đường dẫn CSV tương đối, gửi thừa header `Authorization` cho endpoint công khai `GET /api/categories`, thiếu `charset=UTF-8`, dùng assertion chuỗi con tiếng Việt dễ lỗi mã hóa trên Windows và không tách riêng điều kiện `HTTP 403` của cơ chế khóa tài khoản FR-02. Sang Task 2, khi đồng bộ báo cáo, AI lấy dòng `Total` của `statistics.json` làm lệch phân vị Stress so với dữ liệu `.jtl` thô, ước lượng `AvgConn` không kèm phép tính, trộn phân vị theo cửa sổ thời gian với số người dùng ảo, ngoại suy quá lạc quan ngưỡng ghi `≤ 30 ms` tới 60 VU, đồng thời đề xuất giải pháp ảo giác như cache `jwt.verify` và connection pool cho SQLite. Những thiếu sót này xảy ra vì mô hình ưu tiên sao chép mẫu XML quen thuộc, dựa vào bảng tóm tắt dashboard thay vì tự tính trên từng dòng log thô, và bỏ qua ràng buộc single-writer của SQLite trong mã nguồn thật. Qua bài tập, em rút ra nguyên tắc dẫn dắt AI từng bước, luôn lấy log `.jtl` thô và mã nguồn SUT làm chuẩn đối chiếu, dùng script độc lập (`analyze_jtl.py`, `parse_jtl.py`) để chặn AI ước lượng sai số liệu, và sinh viên tự chịu trách nhiệm xác minh toàn bộ bằng chứng thực thi trước khi nộp.

**Mandatory Disclosure:** *"Bộ test plan JMeter, dữ liệu CSV, script phân tích log, khung báo cáo và Agent Skill này được sinh phiên bản đầu bởi Antigravity và OpenCode (DeepSeek V4.1 Flash Free); tôi đã rà soát và chỉnh sửa 5 lỗi kỹ thuật trong 4 tệp `.jmx`, bổ sung `DurationAssertion 500 ms` và `tearDown` FR-02, tự chạy thực nghiệm toàn bộ 4 kịch bản trên máy cá nhân `DESKTOP-P5540` kèm quay video và chụp ảnh Task Manager/`dxdiag`, tự đối chiếu raw `.jtl` để phản biện săn lỗi AI và tạo 2 GitHub Issues `#1`, `#2`. AI Audit Report chi tiết đính kèm tại `AI_Audit_Report.md` cùng nhật ký đầy đủ tại `prompt_log.md`. Tôi cam đoan không dùng AI để sinh bất kỳ artifact nào thuộc danh mục bị cấm."*
