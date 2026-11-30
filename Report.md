# Báo Cáo Kiểm Thử Hiệu Năng — HW05 (Performance Testing)

---

## 1. Thông tin chung & Môi trường SUT

### 1.1 Thông tin bài tập

| Mục | Chi tiết |
| :--- | :--- |
| **Mã bài tập** | HW05-AI — Kiểm thử Hiệu năng (Performance Testing) |
| **Sinh viên thực hiện** | `[Họ và tên]` |
| **MSSV** | `23120226` |
| **Kho GitHub công khai** | `[Điền link GitHub repository]` |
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

> *Lưu ý: Hostname phải khớp với các bài tập trước. Đính kèm ảnh chụp `dxdiag` / `screenfetch` tại mục này sau khi thu thập.*

| Thành phần | Thông số |
| :--- | :--- |
| **Hostname** | `[Điền Hostname]` |
| **Hệ điều hành (OS)** | `[Windows ...]` |
| **CPU** | `[Model, số nhân/luồng, xung nhịp]` |
| **RAM** | `[Dung lượng, bus]` |
| **Ổ cứng (Disk)** | `[SSD/NVMe ...]` |
| **Node.js / Java / JMeter** | `[Phiên bản cụ thể]` |

- **Ảnh chụp phần cứng (`dxdiag`):** `[Chèn ảnh chụp tại đây]`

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
  - Tệp CSV đầu vào (dự kiến: `admin_categories.csv`) cung cấp các cột `email,password,categoryName,updatedCategoryName`.
  - Tên danh mục khi tạo/cập nhật kết hợp thêm biến định danh luồng và thời gian (`${__threadNum}`, `${__time()}`) để tránh trùng lặp dữ liệu giữa các VU chạy song song.

### 2.3 Cách luồng E2E phủ đủ 3 nhóm Endpoint

1. **Auth-heavy (Thiên về xác thực):**
   - **Bước 1 (`POST /api/login`)** thực hiện truy vấn bảng `users` theo email, kiểm tra trạng thái khóa tài khoản (`locked_until`), ghi lệnh `UPDATE users SET login_attempts = 0, locked_until = NULL` và ký JWT (`jwt.sign`).
   - **Các bước 3, 4, 5** đều đi qua middleware `authenticateToken` (`backend/server.js`), thực hiện tách Bearer token và xác thực chữ ký JWT (`jwt.verify`) cho từng request.
2. **Read-heavy (Thiên về đọc):**
   - **Bước 2 (`GET /api/categories`)** truy vấn đọc toàn bảng `SELECT * FROM categories` từ SQLite và serialize danh sách đối tượng JSON trả về cho client.
3. **Transactional (Giao dịch — thay đổi trạng thái DB):**
   - Chuỗi **Bước 3 → 4 → 5 (`POST` → `PUT` → `DELETE /api/categories`)** thực hiện trọn vẹn vòng đời ghi `INSERT` → `UPDATE` → `DELETE` trên bảng `categories` của SQLite.
   - Việc xóa lại đúng `${categoryId}` vừa tạo giúp luồng **tự dọn dẹp (self-cleaning)** qua nhiều vòng lặp, không làm phình bảng `categories` và không tác động vào 3 danh mục seed mặc định (`id` 1–3).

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

- **Load (`20 VUs`, ramp-up `40s`, think-time `1–2s`, chạy `3 phút`):** Mô phỏng tải quản trị thực tế ở mức ổn định (~12–15 RPS). Ramp-up `40s` đưa tải vào mượt mà, tránh spike giả lúc khởi động; think-time `1–2s` phản ánh thao tác nhập/xác nhận của admin và giữ tranh chấp ghi SQLite trong ngưỡng chịu được (kỳ vọng tỷ lệ lỗi ≈ 0%).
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

Kịch bản **Stress** bổ sung `tearDown Thread Group` (`1` thread, `1` loop) dùng tài khoản `test@eshop.com` gửi sai mật khẩu 2 lần (`TD_01`, `TD_02` → `HTTP 401`, do `server.js` cộng `login_attempts + 2 >= 3` khóa 3 phút) rồi gửi đúng `Test1234!` (`TD_03`) để kích hoạt và bắt thực tế mã **`HTTP 403` (FR-02 Account Lockout)**, sau đó thực hiện quy trình reset giữa các lần chạy:

1. **Kiểm tra trạng thái bảng `users` ngay sau Stress (trước reset):**
   ```powershell
   node -e "const s=require('sqlite3'); const db=new s.Database('./database.sqlite'); db.all('SELECT id, email, login_attempts, locked_until FROM users', (e,r)=>{ console.log(JSON.stringify(r)); db.close(); });"
   ```
   - **Kết quả thực tế sau Stress (bị khóa thật):**
     `[{"id":1,"email":"admin@eshop.com","login_attempts":0,"locked_until":null},{"id":2,"email":"test@eshop.com","login_attempts":4,"locked_until":"2026-11-30T11:52:35.452Z"}]`
2. **Thực thi lệnh reset lockout:**
   ```powershell
   node -e "const s=require('sqlite3'); const db=new s.Database('./database.sqlite'); db.run('UPDATE users SET login_attempts = 0, locked_until = NULL', function(){ console.log('RESET_LOCKOUT_CHANGES:', this.changes); db.close(); });"
   ```
   - **Kết quả:** `RESET_LOCKOUT_CHANGES: 2`.
3. **Xác minh lại bảng `users` sau reset:**
   - **Kết quả:** `[{"id":1,"email":"admin@eshop.com","login_attempts":0,"locked_until":null},{"id":2,"email":"test@eshop.com","login_attempts":0,"locked_until":null}]`
4. **Khởi động lại backend (`node server.js`):** Để `database.js` chạy lại `initDatabase()`, đảm bảo bảng `users` và `categories` sạch hoàn toàn trước kịch bản tiếp theo.

### 3.4 Kết quả thực thi Load, Stress và Spike

#### a) Bảng tổng hợp chỉ số hiệu năng

| Kịch bản | Tổng Samples | Throughput (RPS) | Avg (ms) | Median / p50 (ms) | p90 (ms) | p95 (ms) | p99 (ms) | Error Rate (%) | CPU Peak (%) | RAM Peak (MB) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Load** (`20 VUs`, 3p) | `2,128` | `11.95` | `8.00` | `10.00` | `14.00` | `16.00` | `19.00` | `0.00%` | `[Từ Task Manager]` *(đo nền ~0.7%)* | `[Từ Task Manager]` *(đo nền ~59 MB)* |
| **Stress** (`150 VUs`, 4p, SLA ≤ 500ms + `tearDown` FR-02) | `34,735` | `145.33` | `209.47` | `101.00` | `652.00` | `802.00` | `979.00` | `15.12%` *(5,253 SLA > 500ms trên 34,732 mẫu luồng chính; 1 HTTP 403 cố ý ở tearDown)* | `[Từ Task Manager]` *(đo nền ~7.6%)* | `[Từ Task Manager]` *(đo nền ~280 MB)* |
| **Spike** (`120 VUs`, 5s ramp, 1.5p) | `16,192` | `181.94` | `292.73` | `293.00` | `402.00` | `434.00` | `487.00` | `0.00%` | `[Từ Task Manager]` *(đo nền ~3.2%)* | `[Từ Task Manager]` *(đo nền ~86 MB)* |

> *Ghi chú nguồn số liệu:* các phân vị trong bảng tổng hợp (a) được tính trực tiếp trên raw `.jtl` bằng nearest-rank. Riêng dòng **Stress** trước đây lấy từ dòng `Total` của `statistics.json` (`247 / 776 / 878 / 1.014,99 ms`) đã được thay bằng giá trị gộp đúng (`101 / 652 / 802 / 979 ms`); lý do được phân tích ở §4.2 mục 1.

#### b) Chi tiết theo từng Endpoint (trích từ `statistics.json`)

| Endpoint | Load Avg / p95 (ms) | Stress Avg / p95 (ms) & Err% | Spike Avg / p95 (ms) | Endurance Avg / p95 (ms) |
| :--- | :---: | :---: | :---: | :---: |
| `01_POST_Login` | `2.97` / `6.00` | `139.81` / `533.00` (`6.02%`) | `293.77` / `446.00` | `2.77` / `8.00` |
| `02_GET_Categories` | `2.14` / `5.00` | `160.65` / `619.70` (`8.84%`) | `282.84` / `423.00` | `2.14` / `7.00` |
| `03_POST_Create_Category` | `11.92` / `17.00` | `339.67` / `915.00` (`31.74%`) | `294.49` / `434.00` | `11.75` / `17.00` |
| `04_PUT_Update_Category` | `11.58` / `16.00` | `285.16` / `895.55` (`26.17%`) | `296.47` / `435.00` | `11.81` / `17.00` |
| `05_DELETE_Category` | `11.67` / `17.00` | `120.32` / `390.50` (`2.48%`) | `296.26` / `433.00` | `11.71` / `17.00` |
| `TD_01_POST_Login_WrongPass_1` | — | `3.00` / `3.00` (`0.00%` — HTTP `401`) | — | — |
| `TD_02_POST_Login_WrongPass_2` | — | `14.00` / `14.00` (`0.00%` — HTTP `401`) | — | — |
| `TD_03_POST_Login_LockedOut_403` | — | `9.00` / `9.00` (`100.00%` — bắt HTTP `403` FR-02) | — | — |

- **Nhận xét kỹ thuật:**
  - Ở tải nhẹ (`Load` & `Endurance`), 3 thao tác ghi SQLite (`POST`/`PUT`/`DELETE`) mất ~`11.6–11.9 ms` (chi phí đồng bộ fsync mỗi transaction trên SSD) trong khi `Login` và `GET` chỉ ~`2.1–3.0 ms` (`Max` chỉ `51–61 ms`, `0.00%` lỗi).
  - Khi gắn **Duration Assertion `500 ms`** ở kịch bản **Stress**, hệ thống duy trì `0%` lỗi cho đến **`+135.8 s` (`138` active VUs)** — thời điểm xuất hiện vi phạm SLA `> 500 ms` đầu tiên (`01_POST_Login`, `514 ms`). Tổng cộng có **`5,253` lỗi vi phạm SLA `> 500 ms`** (tập trung nặng nhất ở `03_POST_Create_Category`: `31.74%` và `04_PUT_Update_Category`: `26.17%`, `Max = 1,322 ms`) cùng **`1` lỗi `HTTP 403`** từ `tearDown` FR-02 (mẫu cố ý). Tỷ lệ lỗi hiệu năng trên luồng E2E chính là **`5,253 / 34,732 = 15.12%`**; nếu gộp cả mẫu `tearDown` thì con số tổng là `15.13%`.
  - Ở kịch bản **Spike** (`120 VUs`, ramp-up `5s`), toàn bộ `16,192` requests thành công (`0.00%` lỗi), thông lượng đạt `181.94 RPS`, `p95 = 434.00 ms`, `p99 = 487.00 ms` (`Max = 609 ms`).
  - `tearDown Thread Group` xác nhận cơ chế khóa tài khoản **FR-02** kích hoạt sau 2 lần sai mật khẩu (`login_attempts = 4 >= 3`) và trả `HTTP 403` khi đăng nhập lại bằng mật khẩu đúng `Test1234!`.

#### c) Bằng chứng thực thi (Ảnh công cụ + Resource Monitor cùng khung hình & Tệp xuất)

- **Load Testing:**
  - Raw log: `results/23120226_Load_20261130.jtl` (`375.3 KB`) | HTML Report: `reports/load_html/index.html`
  - Ảnh màn hình: `[Chèn ảnh tool + resource monitor cùng khung hình]`
- **Stress Testing:**
  - Raw log: `results/23120226_Stress_20261130.jtl` (`6,962.5 KB`) | HTML Report: `reports/stress_html/index.html`
  - Ảnh màn hình: `[Chèn ảnh tool + resource monitor cùng khung hình]`
- **Spike Testing:**
  - Raw log: `results/23120226_Spike_20261130.jtl` (`2,950.0 KB`) | HTML Report: `reports/spike_html/index.html`
  - Ảnh màn hình: `[Chèn ảnh tool + resource monitor cùng khung hình]`

### 3.5 Kiểm thử Độ bền (Endurance / Soak Test — 10–15 phút) & Ngưỡng chịu tải bền bỉ

- **Cấu hình chạy thực tế (`23120226_Endurance_20261130.jmx`):**
  - **Số VU / Threads:** `30`
  - **Ramp-up:** `60 s` (`0.5 VU/s`)
  - **Think-time:** `Uniform Random Timer` `1000–2000 ms` (TB `1.5 s`)
  - **Thời gian chạy (Duration):** `720 s` (`12 phút`: 1 phút ramp-up + 11 phút duy trì tải bền bỉ)
- **Ngưỡng chịu tải bền bỉ xác định thực nghiệm trên phần cứng cá nhân:**
  - **Tổng Samples:** `13,722` requests
  - **Maximum stable RPS (Throughput bền bỉ):** `19.12` req/s toàn phiên (duy trì ổn định `~20.0` req/s suốt 11 phút plateau; ngưỡng trần ngắn hạn đo ở Stress/Spike là `~182` req/s nhưng vượt ngưỡng SLA `500 ms` từ `138 VUs`)
  - **p95 / p99 latency ổn định:** `16.00 ms` / `21.00 ms` (Mean `8.02 ms`, Median `10.00 ms`, p90 `14.00 ms`, Max `61 ms`)
  - **Error rate:** `0.00%` (`0` lỗi trên `13,722` samples)
  - **Trần bộ nhớ (Memory ceiling) & CPU của tiến trình Node backend:** RAM khởi đầu ~`53 MB` → trần đỉnh ~`63 MB` → cuối phiên ~`50 MB`; CPU trung bình ~`0.4%` / đỉnh ~`0.6%` *(đối chiếu lại với ảnh chụp Task Manager)*
  - **Nhận xét memory leak / suy giảm theo thời gian:** Không phát hiện memory leak và không có độ trôi độ trễ (`Mean = 8.02 ms`, `Max = 61 ms` suốt 12 phút chạy liên tục).
- **Bằng chứng:** Raw log `results/23120226_Endurance_20261130.jtl` (`2,495.8 KB`) | HTML Report `reports/endurance_html/index.html` | Ảnh màn hình: `[Chèn ảnh tool + resource monitor]`

### 3.6 Video Demo & Báo cáo lỗi / Vấn đề hiệu năng (GitHub Issues)

- **Link Video Demo (YouTube Unlisted, ≥ 6 phút, thuyết minh tiếng Việt, hiển thị công cụ + resource monitor cùng khung hình):** `[Điền link YouTube]`
- **Danh sách GitHub Issues đã ghi nhận:** nội dung chi tiết (cách tái hiện, số liệu) nằm trong `bug_reports.md`.

| Issue | Mô tả | Mức độ | Link / ảnh chụp |
| :---: | :--- | :---: | :--- |
| 1 | `FR-02`: khóa tài khoản sau 2 lần sai (`login_attempts + 2` ở `server.js` dòng 54) thay vì 3 lần | Medium | `[Điền link issue + ảnh]` |
| 2 | Độ trễ vượt 500 ms khi Stress từ ~138 VUs (5,253 mẫu vi phạm, Max 1,322 ms, p95 802 ms) | High | `[Điền link issue + ảnh]` |

---

## 4. Nhiệm vụ 2 — Phân tích bằng AI & Săn lỗi hiểu sai (AI Analysis & Misinterpretation Hunt)

### 4.1 Kết quả phân tích từ AI & Ngưỡng hiệu năng đề xuất

> *Ghi chú: Phần dưới đây là kết quả phân tích của AI (Antigravity) đọc trực tiếp từ 4 tệp `.jtl` thô trong `results/` (chưa đọc `statistics.json` hay `Report.md` ở thời điểm phân tích).*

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
| **7** | **Kiến trúc hệ thống (Database Connection Pool / Migration)** | Triển khai SQLite Connection Pool (`poolSize = 10`) hoặc chuyển sang **PostgreSQL + `pg.Pool`** kết hợp rate-limiter / queue bảo vệ ngưỡng tải ghi `> 100 VUs`. | Khắc phục trần ghi đơn luồng ở mức tệp của SQLite3 khi đồng thời nhiều admin thao tác ghi ở cường độ Stress/Spike. | Nếu chuyển PostgreSQL (`row-level locking`), `p95` ghi ở `150 VUs` giảm `~60–75%` (`915 ms → ~200–300 ms`), `Error rate` SLA `500 ms` giảm từ `15.13%` về `< 1%`. *(Lưu ý: sinh viên tự phản biện tính khả thi của từng ý ở Mục 4.3).* |

### 4.2 Phản biện & Săn lỗi hiểu sai (Misinterpretation Hunt)

> **Phần này do sinh viên thực hiện, không phải AI.** Toàn bộ giá trị được tính lại trực tiếp từ 4 tệp raw `.jtl` trong `results/` bằng script `analyze_jtl.py`; output đầy đủ ở `results/jtl_analysis.txt` (chạy lại: `python analyze_jtl.py`). Công thức phân vị nearest-rank: sắp xếp `elapsed` tăng dần và lấy `index = round((n - 1) × q)`.

| STT | Nội dung / Chỉ số AI phân tích sai | Giá trị AI nêu | Giá trị đúng trích từ raw `.jtl` | Giải thích nguyên nhân sai lệch |
| :---: | :--- | :---: | :---: | :--- |
| **1** | Phân vị Stress trong **bảng tóm tắt §3.4** (bước AI đồng bộ số liệu từ `statistics.json`) | Bảng §3.4 bản cũ: `Median = 247 ms`; `p90 = 776 ms`; `p95 = 878 ms`; `p99 = 1.014,99 ms` | `n = 34.735` mẫu, sort `elapsed`: p50 (index `17.367`) = **`101 ms`**; p90 (index `31.261`) = **`652 ms`**; p95 (index `32.997`) = **`802 ms`**; p99 (index `34.387`) = **`979 ms`**; `Max = 1.322 ms` | Lỗi nằm ở **bước cập nhật bảng tóm tắt §3.4**, không phải ở lượt phân tích raw: AI lấy dòng `Total` của JMeter dashboard (số tổng hợp theo label) thay vì phân vị gộp trên raw. Ở lượt phân tích raw, AI đã dùng đúng `101/652/802/979`; §3.4 nay đã được sửa theo raw. |
| **2** | Thời gian thiết lập kết nối trung bình (`AvgConn`) | `0,02–0,06 ms` | Cột `Connect` trên 34.735 mẫu: `mean =` **`0,0151 ms`**, `max =` **`27 ms`** | AI nêu một khoảng ước lượng không kèm phép tính nào trong log — lỗi mô hình khi "làm tròn bằng cảm nhận" thay vì xuất công thức. Kết luận loại trừ nghẽn thiết lập TCP vẫn đúng, nhưng số dẫn chứng phải là `0,0151 ms`. |
| **3** | Quan hệ giữa `p95` và số virtual user | "`p95` tăng từ `19 ms` ở `61 VUs` lên `924,4 ms` ở `150 VUs`" | `19 ms` là p95 của **cửa sổ thời gian `[30–60 s]`** (trong đó `allThreads` ramp từ `31` lên `61`, không phải "tại 61 VU"). Theo bucket đồng thời: `60–69 VUs` p95 = **`40 ms`** (Transactional) / `41 ms` (toàn bộ endpoint); `150–159 VUs` p95 = **`901 ms`**; cửa sổ `[210–240 s]` p95 = **`924 ms`** | AI trộn hai cách chia dữ liệu (theo thời gian và theo mức đồng thời) nên ghép một p95 thấp của giai đoạn ramp với một p95 cao của giai đoạn plateau. Đây là lỗi thao tác dữ liệu, không phải số liệu sai. |
| **4** | Ngưỡng SLA Transactional ở mức "tải thường `≤ 30–60 VUs`" | `p95 ≤ 30 ms` | p95 của 3 endpoint ghi theo bucket: `50–59 VUs` = **`23 ms`**; `60–69 VUs` = **`40 ms`**; `70–79 VUs` = **`69 ms`**; `90–99 VUs` = **`141 ms`**. Ngưỡng `30 ms` chỉ giữ được tới khoảng `50–59 VUs` | AI ngoại suy tuyến tính từ Load `20 VUs` (p95 `16–17 ms`) mà bỏ qua điểm gãy khi SQLite bắt đầu tranh chấp ghi; vì vậy mốc VU đi kèm ngưỡng bị lạc quan. Cần sửa thành "`≤ 50 VUs`" hoặc nâng ngưỡng p95 tương ứng. |

- **Không tính là lỗi AI:** con số `15,13%` cho Stress là **tổng gộp có chủ ý**: ở lượt 18 AI đã tách rõ `5.253` lỗi `DurationAssertion` + `1` lỗi `HTTP 403` ở `TD_03` và ghi "0 lỗi HTTP ở luồng chính". Bảng §3.4 nay báo `15,12%` cho luồng E2E chính và ghi chú riêng mẫu `403`; đây là khác biệt cách trình bày, không phải lỗi đọc số.
- **Các số liệu còn lại của AI ở §4.1 đã được kiểm chứng và khớp raw `.jtl`:** tổng samples/throughput/mean của cả 4 kịch bản; per-endpoint p95 và error count; `5.253` lỗi `DurationAssertion`; hiện tượng phình payload `GET` (`815 B → 203.523 B`) do `startnextloop` bỏ qua bước `DELETE` (`7.748 POST` vs `3.904 DELETE`, dư `3.844` bản ghi); và hàng đợi `~280 ms` trên cả 5 endpoint khi Spike. Vì vậy phần phản biện tập trung vào 4 điểm sai/thiếu ở trên, không phủ định toàn bộ phân tích. Output chi tiết ở `results/jtl_analysis.txt`.

### 4.3 Đánh giá các đề xuất tối ưu hóa của AI (Feasible vs. Hallucinated)

| STT | Đề xuất tối ưu hóa của AI | Phân loại | Lập luận gắn với kiến trúc thực tế của EShop (Node.js + Express + SQLite3) |
| :---: | :--- | :---: | :--- |
| **1** | Bật SQLite WAL mode + `synchronous = NORMAL` + `busy_timeout` | **Feasible** | `database.js:5–11` mở `new sqlite3.Database(dbPath)` và không set bất kỳ `PRAGMA` nào → SUT đang dùng rollback journal + `synchronous = FULL`. Bật WAL cho phép reader chạy song song với writer, giảm việc `GET /api/categories` bị chặn khi `POST/PUT/DELETE` đang ghi; `busy_timeout` giảm lỗi `SQLITE_BUSY`. **Giới hạn:** SQLite vẫn chỉ cho 1 writer tại một thời điểm nên WAL không xóa hàng đợi ghi; mức giảm p95 `40–60%` của AI chỉ là ước lượng, phải benchmark lại. |
| **2** | Phân trang `GET /api/categories` + `INDEX` trên `users(email)` | **Feasible** | `server.js:243–247` dùng `SELECT * FROM categories` không `LIMIT`/`OFFSET`; raw cho thấy bytes trung bình của GET tăng từ `815 B` (`[0–30 s]`) lên `203.523 B` (`[210–240 s]`, max `232.413 B`) khi bảng phình → phân trang là đúng hướng. `database.js:53` khai báo `email TEXT` **không** `UNIQUE` → login phải full table scan, nên thêm index là hợp lệ. **Lưu ý:** với 2 user seed, index gần như không cải thiện p95 login; con số "giảm `60–80%`" phụ thuộc việc chặn phình dữ liệu, không chỉ thêm index. |
| **3** | In-memory Cache (`node-cache` / `Map`) cho `GET /api/categories` | **Feasible (có điều kiện)** | `server.js:570` chạy một process Node duy nhất; cache `Map` TTL ngắn + invalidate ngay trong 3 route ghi (`server.js:249–278`) là khả thi và giảm được chi phí đọc/serialize. **Điều kiện:** chỉ đúng khi SUT chạy single-instance; nếu có instance thứ hai hoặc ghi trực tiếp vào SQLite (import CSV/admin) thì dễ trả dữ liệu cũ. Cache không giải quyết tranh chấp ghi. |
| **4** | Chỉ `UPDATE users` khi `login_attempts > 0` ở `/api/login` + check `role === 'admin'` (`FR-12`) | **Feasible** | `server.js:46–50` đang chạy `UPDATE users SET login_attempts = 0, locked_until = NULL` sau **mọi** lần đăng nhập đúng → có thể bỏ khi `login_attempts = 0` và `locked_until = NULL`. `server.js:100–110` chỉ `jwt.verify` rồi `next()`, **không** kiểm tra `req.user.role === 'admin'` → đây là lỗ hổng phân quyền thật của FR-12. Đề xuất đúng, nhưng chủ yếu là fix correctness/security; mức giảm p95 login `50–70%` của AI là ước lượng không có bằng chứng. |
| **5** | Cache kết quả `jwt.verify` / tái sử dụng JWT token theo phiên | **Hallucinated** | `jwt.verify` HS256 tại `server.js:105` là phép CPU rất nhỏ; `GET /api/categories` (`server.js:243`) là endpoint public, **không** verify JWT, vẫn có mean `282,84 ms` dưới Spike → độ trễ `280–296 ms` là hàng đợi server/DB, không phải chi phí verify. Cache verify còn làm mất khả năng thu hồi token; "tái sử dụng token" là thay đổi kịch bản test, không phải tối ưu backend. |
| **6** | Input validation sớm + Bulk CRUD transaction trong SQLite | **Feasible (một phần)** | Validate `name` trước khi chạm DB là hợp lý vì `server.js:249–255` và `server.js:257–267` đang `INSERT`/`UPDATE` trực tiếp, không kiểm tra dữ liệu. Tuy nhiên "bulk endpoint" **không tồn tại** trong API hiện tại → là tính năng mới, không phải tối ưu cấu hình; với luồng hiện tại chỉ 1 INSERT/lần, gộp transaction không cải thiện p95. Các con số "`15–25%` / `30–40%`" là ảo giác vì không có phép đo. |
| **7** | SQLite Connection Pool (`poolSize = 10`) hoặc chuyển PostgreSQL + `pg.Pool` | **Hallucinated** | `database.js:1–11` dùng `sqlite3` với một handle tới file; "connection pool `poolSize = 10`" không phải API chuẩn của driver và không thay đổi cơ chế **single-writer + file lock** của SQLite → không giải quyết điểm nghẽn đã đo. PostgreSQL + `pg.Pool` khả thi về lý thuyết nhưng là migration kiến trúc (đổi driver, schema, transaction), không phải tối ưu cấu hình và vượt phạm vi SUT hiện tại. |

- **Tổng hợp:** `4` đề xuất **Feasible** (#1–#4), `1` **Feasible một phần** (#6), `2` **Hallucinated** (#5, #7). Các mức cải thiện p95/error rate mà AI nêu chỉ nên xem là **giả thuyết**, cần benchmark lại sau khi áp dụng.

---

## 5. Nhiệm vụ 3 — Đề xuất Kiểm thử Hiệu năng Liên tục (Continuous Performance Testing — G9.6)

### 5.1 Mô hình & Quy tắc kích hoạt theo Commit của SUT

> `[Trình bày cơ chế theo dõi commit, bộ lọc quyết định khi nào chạy Smoke/Load perf test, và quy tắc phát hiện suy giảm p95 (p95 regression detection) so với baseline.]`

### 5.2 Lưu đồ (Flow Chart)

> `[Bổ sung sơ đồ Mermaid flowchart cho pipeline kiểm thử hiệu năng liên tục.]`

### 5.3 Phân tích sự đánh đổi (Trade-offs)

> `[Phân tích trade-off giữa chi phí tài nguyên/thời gian CI, độ nhạy ngưỡng p95 và tỷ lệ cảnh báo giả (false alarms).]`

---

## 6. Agent Skill

- **Mục tiêu & Phạm vi tái sử dụng:** `[Mô tả Agent Skill tự động hóa quy trình performance testing & phân tích log .jtl cho các nhóm endpoint khác]`
- **Đường dẫn mã nguồn Skill:** `[Đường dẫn thư mục skill]`
- **Video minh họa sử dụng Skill end-to-end (YouTube Unlisted):** `[Điền link YouTube]`

---

## 7. Kết luận & Phụ lục

### 7.1 Kết luận chung

> `[Tóm tắt kết quả đạt được, bài học rút ra về hiệu năng của EShop và vai trò giám sát của con người trong quy trình AI-First.]`

### 7.2 Danh mục Phụ lục bắt buộc

- **AI Audit Report:** `[Đường dẫn tệp AI Audit Report (MD + PDF) — bổ sung sau]`
- **AI Critique (200–300 từ):** `[Đường dẫn tệp AI Critique (MD + PDF) — bổ sung sau]`
- **Nhật ký tương tác AI:** `prompt_log.md`
- **Nhật ký Git Commit:** `git_commit_log.txt`

### 7.3 Tài liệu tham khảo

- Đề bài `2026.HW05.Performance Testing_Vi.md`
- Mã nguồn SUT EShop: `https://github.com/ttbhanh/eshop-sut`
- ISTQB Foundation Level Syllabus (latest edition)
- Hardman, P. (2025). *A Post-AI Learning Taxonomy.*
- Anthropic (2025). *Building Reliable AI Test Agents.*
