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

Giữa các kịch bản **Stress → Spike → Endurance**, thực hiện đúng quy trình kiểm tra và reset trạng thái khóa tài khoản (`FR-02`) kèm khôi phục trạng thái sạch của SQLite:

1. **Kiểm tra trạng thái bảng `users` ngay sau Stress và sau Spike:**
   ```powershell
   node -e "const s=require('sqlite3'); const db=new s.Database('./database.sqlite'); db.all('SELECT id, email, login_attempts, locked_until FROM users', (e,r)=>{ console.log(JSON.stringify(r)); db.close(); });"
   ```
   - **Kết quả thực tế sau Stress và Spike:** `[{"id":1,"email":"admin@eshop.com","login_attempts":0,"locked_until":null},{"id":2,"email":"test@eshop.com","login_attempts":0,"locked_until":null}]` (không có tài khoản nào bị khóa vì CSV dùng mật khẩu đúng và 0% lỗi `401`/`403`).
2. **Thực thi lệnh reset lockout phòng ngừa:**
   ```powershell
   node -e "const s=require('sqlite3'); const db=new s.Database('./database.sqlite'); db.run('UPDATE users SET login_attempts = 0, locked_until = NULL', function(){ console.log('RESET_LOCKOUT_CHANGES:', this.changes); db.close(); });"
   ```
   - **Kết quả:** `RESET_LOCKOUT_CHANGES: 2`.
3. **Khởi động lại backend (`node server.js`):** Để `database.js` chạy lại `initDatabase()`, đảm bảo bảng `users` và `categories` sạch hoàn toàn trước mỗi kịch bản mới.

### 3.4 Kết quả thực thi Load, Stress và Spike

#### a) Bảng tổng hợp chỉ số hiệu năng

| Kịch bản | Tổng Samples | Throughput (RPS) | Avg (ms) | Median / p50 (ms) | p90 (ms) | p95 (ms) | p99 (ms) | Error Rate (%) | CPU Peak (%) | RAM Peak (MB) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Load** (`20 VUs`, 3p) | `2,113` | `11.93` *(ổn định ~13.3)* | `7.89` | `10.00` | `13.00` | `15.00` | `19.00` | `0.00%` | `0.71%` | `58.98` |
| **Stress** (`150 VUs`, 4p) | `34,585` | `144.89` *(đỉnh ~181)* | `206.60` | `272.50` | `485.00` | `588.00` | `982.00` | `0.00%` | `3.30%` | `118.40` |
| **Spike** (`120 VUs`, 5s ramp, 1.5p) | `15,988` | `179.85` | `299.96` | `299.00` | `433.00` | `475.00` | `590.11` | `0.00%` | `3.23%` | `86.34` |

#### b) Chi tiết theo từng Endpoint (trích từ `statistics.json`)

| Endpoint | Load Avg / p95 (ms) | Stress Avg / p95 (ms) | Spike Avg / p95 (ms) | Endurance Avg / p95 (ms) | Error (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `01_POST_Login` | `2.59` / `6.00` | `202.68` / `498.30` | `296.79` / `475.00` | `2.52` / `9.00` | `0.00%` |
| `02_GET_Categories` | `2.15` / `7.00` | `195.55` / `487.00` | `282.30` / `468.00` | `2.18` / `8.00` | `0.00%` |
| `03_POST_Create_Category` | `11.86` / `16.00` | `209.22` / `512.00` | `300.99` / `474.00` | `11.97` / `18.60` | `0.00%` |
| `04_PUT_Update_Category` | `11.25` / `15.00` | `212.72` / `507.50` | `311.03` / `478.05` | `11.71` / `18.00` | `0.00%` |
| `05_DELETE_Category` | `11.78` / `18.00` | `212.99` / `514.40` | `309.11` / `477.00` | `12.19` / `19.00` | `0.00%` |

- **Nhận xét kỹ thuật:** Ở tải nhẹ (`Load` & `Endurance`), 3 thao tác ghi SQLite (`POST`/`PUT`/`DELETE`) mất ~`11–12 ms` (chi phí đồng bộ fsync mỗi transaction trên SSD) trong khi `Login` và `GET` chỉ ~`2.1–2.6 ms`. Khi tải tăng mạnh (`Stress` từ ~100–150 VUs và `Spike` 120 VUs), ngay cả `GET /api/categories` cũng tăng lên `195–282 ms` do cơ chế khóa độc quyền của SQLite ở chế độ rollback journal mặc định chặn cả luồng đọc khi hàng đợi ghi bão hòa (~`180 RPS`).

#### c) Bằng chứng thực thi (Ảnh công cụ + Resource Monitor cùng khung hình & Tệp xuất)

- **Load Testing:**
  - Raw log: `results/23120226_Load_20261130.jtl` (`372.8 KB`) | HTML Report: `reports/load_html/index.html`
  - Ảnh màn hình: `[Chèn ảnh tool + resource monitor cùng khung hình]`
- **Stress Testing:**
  - Raw log: `results/23120226_Stress_20261130.jtl` (`6,401.8 KB`) | HTML Report: `reports/stress_html/index.html`
  - Ảnh màn hình: `[Chèn ảnh tool + resource monitor cùng khung hình]`
- **Spike Testing:**
  - Raw log: `results/23120226_Spike_20261130.jtl` (`2,912.8 KB`) | HTML Report: `reports/spike_html/index.html`
  - Ảnh màn hình: `[Chèn ảnh tool + resource monitor cùng khung hình]`

### 3.5 Kiểm thử Độ bền (Endurance / Soak Test — 10–15 phút) & Ngưỡng chịu tải bền bỉ

- **Cấu hình chạy thực tế (`23120226_Endurance_20261130.jmx`):**
  - **Số VU / Threads:** `30`
  - **Ramp-up:** `60 s` (`0.5 VU/s`)
  - **Think-time:** `Uniform Random Timer` `1000–2000 ms` (TB `1.5 s`)
  - **Thời gian chạy (Duration):** `720 s` (`12 phút`: 1 phút ramp-up + 11 phút duy trì tải bền bỉ)
- **Ngưỡng chịu tải bền bỉ xác định thực nghiệm trên phần cứng cá nhân:**
  - **Tổng Samples:** `13,739` requests
  - **Maximum stable RPS (Throughput bền bỉ):** `19.14` req/s toàn phiên (duy trì ổn định `19.7–20.2` req/s trong suốt 11 phút plateau; ngưỡng trần ngắn hạn đo ở Stress/Spike là `~180` req/s nhưng độ trễ tăng >25×)
  - **p95 / p99 latency ổn định:** `16.00 ms` / `30.00 ms` (Mean `8.10 ms`, Median `9.00 ms`, Max `195 ms`)
  - **Error rate:** `0.00%` (`0` lỗi trên `13,739` samples)
  - **Trần bộ nhớ (Memory ceiling) & CPU của tiến trình Node backend:** RAM khởi đầu `53.45 MB` → trần đỉnh `62.74 MB` → cuối phiên `49.52 MB`; CPU trung bình `0.37%` / đỉnh `0.62%`
  - **Nhận xét memory leak / suy giảm theo thời gian:** Không phát hiện memory leak (V8 GC thu hồi bộ nhớ ổn định về `49.52 MB`) và không có độ trôi độ trễ (`Avg` duy trì đều `7–8 ms` từ phút 1 đến phút 12).
- **Bằng chứng:** Raw log `results/23120226_Endurance_20261130.jtl` (`2,498.4 KB`) | HTML Report `reports/endurance_html/index.html` | Ảnh màn hình: `[Chèn ảnh tool + resource monitor]`

### 3.6 Video Demo & Báo cáo lỗi / Vấn đề hiệu năng (GitHub Issues)

- **Link Video Demo (YouTube Unlisted, ≥ 6 phút, thuyết minh tiếng Việt, hiển thị công cụ + resource monitor cùng khung hình):** `[Điền link YouTube]`
- **Danh sách GitHub Issues đã ghi nhận (nếu có):** `[Bảng liệt kê Issue ID, mô tả, ảnh chụp màn hình và đường dẫn]`

---

## 4. Nhiệm vụ 2 — Phân tích bằng AI & Săn lỗi hiểu sai (AI Analysis & Misinterpretation Hunt)

### 4.1 Kết quả phân tích từ AI & Ngưỡng hiệu năng đề xuất

> `[Tóm tắt hoặc trích dẫn phân tích của AI dựa trên các tệp log .jtl thô và các ngưỡng hiệu năng AI đề xuất.]`

### 4.2 Phản biện & Săn lỗi hiểu sai (Misinterpretation Hunt)

| STT | Nội dung / Chỉ số AI phân tích sai | Giá trị AI nêu | Giá trị đúng trích từ raw `.jtl` | Giải thích nguyên nhân sai lệch |
| :---: | :--- | :---: | :---: | :--- |
| 1 | `[...]` | `[...]` | `[...]` | `[...]` |

### 4.3 Đánh giá các đề xuất tối ưu hóa của AI (Feasible vs. Hallucinated)

| STT | Đề xuất tối ưu hóa của AI | Phân loại | Lập luận gắn với kiến trúc thực tế của EShop (Node.js + Express + SQLite3) |
| :---: | :--- | :---: | :--- |
| 1 | `[VD: Bật SQLite WAL mode]` | `[Feasible / Hallucinated]` | `[...]` |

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
