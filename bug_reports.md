# Bug Reports – HW05 (EShop SUT, MSSV 23120226)

Nội dung dưới đây dùng để tạo GitHub Issues. Số liệu trích từ raw `.jtl` trong `results/` và mã nguồn `eshop-sut/backend`.

---

## Issue 1 — [FR-02] Tài khoản bị khóa sau 2 lần đăng nhập sai (đề bài/FR-02 quy định 3 lần)

**GitHub Issue:** https://github.com/nndai/HW05_AI_Performance/issues/1
**Ảnh minh họa:** `evidence/github_issues/bug1_fr02_lockout_403.png`
**Labels:** `bug`, `FR-02`, `auth`
**Severity:** Medium (sai nghiệp vụ, gây khóa nhầm người dùng)

### Mô tả
Cơ chế khóa tài khoản khóa user chỉ sau **2** lần nhập sai mật khẩu, trong khi đề HW05 mô tả "3-fail login lockout". Nguyên nhân nằm ở `backend/server.js` dòng 54–58: mỗi lần sai cộng `login_attempts + 2` thay vì `+ 1`, rồi khóa khi `newAttempts >= 3`.

```js
const newAttempts = user.login_attempts + 2;   // lẽ ra phải là + 1
if (newAttempts >= 3) { lockedUntil = new Date(Date.now() + 180000).toISOString(); }
```

### Các bước tái hiện
1. Khởi động backend: `cd eshop-sut/backend && node server.js` (DB được seed lại, `test@eshop.com` / `Test1234!`).
2. Gửi lần 1, mật khẩu sai: `POST /api/login {"email":"test@eshop.com","password":"WrongPass1!"}` → `401`.
3. Gửi lần 2, mật khẩu sai: `{"password":"WrongPass2!"}` → `401`.
4. Gửi lần 3, **mật khẩu đúng** `Test1234!` → `403`, thông báo "Tài khoản đã bị khóa. Vui lòng thử lại sau."

### Kết quả thực tế / mong đợi
- Thực tế: sau 2 lần sai, tài khoản bị khóa 3 phút, đăng nhập đúng vẫn nhận `403`.
- Mong đợi: sau 2 lần sai vẫn đăng nhập được; chỉ khóa sau lần sai thứ 3.

### Dẫn chứng (tearDown trong `results/23120226_Stress_20261130.jtl`)
| Sampler | Mật khẩu | HTTP | elapsed | Timestamp (UTC) |
| :--- | :--- | :---: | :---: | :---: |
| `TD_01_POST_Login_WrongPass_1` | sai | 401 | 3 ms | `2026-12-01T18:04:46.702Z` |
| `TD_02_POST_Login_WrongPass_2` | sai | 401 | 10 ms | `2026-12-01T18:04:46.706Z` |
| `TD_03_POST_Login_LockedOut_403` | **đúng** | **403** | 10 ms | `2026-12-01T18:04:46.716Z` |

Trạng thái SQLite ngay sau test: `test@eshop.com` → `login_attempts: 4`, `locked_until` đặt sau `TD_02` đúng 3 phút (`+180000 ms`, 4 = 2 + 2 đúng với phép cộng `+ 2`).

### Đề xuất sửa
Đổi thành `user.login_attempts + 1`. Khi đăng nhập thành công hoặc hết hạn khóa thì reset `login_attempts`.

### Ghi chú
Giá trị `403` ở `TD_03` là lỗi **cố ý** từ tearDown để chứng minh lockout, cần tách khỏi tỷ lệ lỗi hiệu năng của luồng chính.

---

## Issue 2 — [Performance] Độ trễ vượt 500 ms khi tải Stress ≥ ~124 VUs (SQLite bão hòa)

**GitHub Issue:** https://github.com/nndai/HW05_AI_Performance/issues/2
**Ảnh minh họa:** `evidence/github_issues/bug2_stress_response_time_500ms.png`
**Labels:** `performance`, `stress`, `database`
**Severity:** High (không có lỗi HTTP nhưng vi phạm SLA, độ trễ tăng ~30–80 lần so với Load)

### Mô tả
Dưới kịch bản Stress (150 VUs, ramp-up 150 s, 240 s, Duration Assertion 500 ms), hệ thống không trả lỗi HTTP nhưng thời gian phản hồi vượt 500 ms. Throughput chạm trần ~184 RPS rồi giảm xuống 157.70 RPS, p95 tăng mạnh.

### Các bước tái hiện
1. Khởi động backend sạch: `node server.js` (cổng 3000; nếu lỗi `EACCES` trên Windows thì `net stop winnat && net start winnat` bằng quyền Admin).
2. Chạy:
   ```powershell
   jmeter -n -t 23120226_Stress_20261130.jmx -l results\23120226_Stress_20261130.jtl -e -o reports\stress_html
   ```
   (CSV `data/admin_categories.csv`, luồng login → GET → POST → PUT → DELETE `/api/categories`, think-time 300–700 ms, `Duration Assertion` 500 ms).
3. Quan sát cột `success`/`failureMessage` trong `.jtl`.

### Số liệu dẫn chứng (tính từ raw `.jtl` bằng `analyze_jtl.py`, 34,365 samples)
- Tổng: `143.43 RPS`, Mean `221.80 ms`, Med `95 ms`, p90 `702 ms`, **p95 `831 ms`**, **p99 `1,032 ms`**, Max **`1,358 ms`**.
- **`6,145`** mẫu vi phạm "lasted too long > 500 ms" (`17.88%` trên `34,362` mẫu luồng chính), toàn bộ vẫn trả HTTP 200 (`0` lỗi 4xx/5xx ở luồng chính).
- Vi phạm đầu tiên: **`+121.84 s`**, **`124` active VUs**, `02_GET_Categories = 542 ms`.
- Theo endpoint (Stress, raw nearest-rank): `03_POST_Create_Category` `37.52%` vi phạm (p95 `958 ms`), `04_PUT_Update_Category` `30.50%` (p95 `916 ms`), `02_GET_Categories` `11.01%` (p95 `716 ms`), `01_POST_Login` `6.80%` (p95 `555 ms`), `05_DELETE_Category` `3.15%` (p95 `380 ms`).
- Theo cửa sổ 30 s: RPS đạt đỉnh `184.17` (`[150–180 s]`) rồi giảm `175.20 → 157.70` (`[210–240 s]`), p95 lên tới `1,004 ms`.
- So với Load (20 VUs): p95 chỉ `12 ms`, 0 lỗi → độ trễ tăng gần 70 lần.

### Nguyên nhân khả dĩ
- SQLite ở chế độ journal mặc định, khóa ghi cấp tệp (`database.js` dòng 5–11, không bật WAL), làm cả `GET` bị chậm khi hàng đợi ghi bão hòa. Cột `Connect` có `mean = 0.0139 ms`, `p95 = 0 ms`, `max = 23 ms` nên độ trễ nằm ở xử lý backend/DB, không phải mạng.
- `GET /api/categories` trả toàn bảng, không phân trang (`server.js` dòng 243–247). Do `POST`/`PUT` vi phạm SLA làm `startnextloop` bỏ qua `DELETE` (`7,823 POST` vs `3,395 DELETE`), bảng tồn dư `4,428` bản ghi, `bytes` trung bình của GET tăng từ `1,525 B` lên `236,048 B` (`Max = 266,833 B`).
- `POST /api/login` luôn `UPDATE users` kể cả khi đăng nhập đúng (`server.js` dòng 47–50).

### Đề xuất khắc phục
Bật WAL + `busy_timeout`, phân trang `GET /api/categories`, cache danh mục, chỉ `UPDATE users` khi `login_attempts > 0`. SLA đề xuất: p95 ≤ 450–500 ms ở tải đỉnh, ≤ 15–30 ms ở tải thường.

### Tệp đính kèm cho issue
`results/23120226_Stress_20261130.jtl`, `reports/stress_html/index.html`, `evidence/stress_resource_monitor.png` và ảnh chụp trang Aggregate/Response Times của report.
