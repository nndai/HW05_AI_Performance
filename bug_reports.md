# Bug Reports – HW05 (EShop SUT, MSSV 23120226)

Nội dung dưới đây dùng để tạo GitHub Issues. Số liệu trích từ raw `.jtl` trong `results/` và mã nguồn `eshop-sut/backend`.

---

## Issue 1 — [FR-02] Tài khoản bị khóa sau 2 lần đăng nhập sai (đề bài/FR-02 quy định 3 lần)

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
| Sampler | Mật khẩu | HTTP | elapsed |
| :--- | :--- | :---: | :---: |
| `TD_01_POST_Login_WrongPass_1` | sai | 401 | 3 ms |
| `TD_02_POST_Login_WrongPass_2` | sai | 401 | 14 ms |
| `TD_03_POST_Login_LockedOut_403` | **đúng** | **403** | 9 ms |

Trạng thái SQLite ngay sau test: `test@eshop.com` → `login_attempts: 4`, `locked_until: "2026-11-30T11:52:35.452Z"` (4 = 2 + 2, đúng với phép cộng `+ 2`).

### Đề xuất sửa
Đổi thành `user.login_attempts + 1`. Khi đăng nhập thành công hoặc hết hạn khóa thì reset `login_attempts`.

### Ghi chú
Giá trị `403` ở `TD_03` là lỗi **cố ý** từ tearDown để chứng minh lockout, cần tách khỏi tỷ lệ lỗi hiệu năng của luồng chính.

---

## Issue 2 — [Performance] Độ trễ vượt 500 ms khi tải Stress ≥ ~138 VUs (SQLite bão hòa)

**Labels:** `performance`, `stress`, `database`
**Severity:** High (không có lỗi HTTP nhưng vi phạm SLA, độ trễ tăng ~25–130 lần so với Load)

### Mô tả
Dưới kịch bản Stress (150 VUs, ramp-up 150 s, 240 s, Duration Assertion 500 ms), hệ thống không trả lỗi HTTP nhưng thời gian phản hồi vượt 500 ms. Throughput chạm trần ~180–183 RPS rồi giảm xuống 164.61 RPS, p95 tăng mạnh.

### Các bước tái hiện
1. Khởi động backend sạch: `node server.js` (cổng 3000; nếu lỗi `EACCES` trên Windows thì `net stop winnat && net start winnat` bằng quyền Admin).
2. Chạy:
   ```powershell
   jmeter -n -t 23120226_Stress_20261130.jmx -l results\23120226_Stress_20261130.jtl -e -o reports\stress_html
   ```
   (CSV `data/admin_categories.csv`, luồng login → GET → POST → PUT → DELETE `/api/categories`, think-time 300–700 ms, `Duration Assertion` 500 ms).
3. Quan sát cột `success`/`failureMessage` trong `.jtl`.

### Số liệu dẫn chứng (tính từ raw `.jtl`, 34,735 samples)
- Tổng: 145.33 RPS, Mean 209.47 ms, Med 101 ms, p90 652 ms, **p95 802 ms**, **p99 979 ms**, Max **1,322 ms**.
- **5,253** mẫu vi phạm "lasted too long > 500 ms", toàn bộ vẫn trả HTTP 200 (0 lỗi 4xx/5xx ở luồng chính).
- Vi phạm đầu tiên: **+135.84 s**, **138 active VUs**, `01_POST_Login` = 514 ms.
- Theo endpoint (Stress): `03_POST_Create_Category` 31.74% vi phạm (p95 915 ms), `04_PUT_Update_Category` 26.17% (p95 895 ms), `02_GET_Categories` 8.84% (p95 619 ms), `01_POST_Login` 6.02% (p95 533 ms), `05_DELETE_Category` 2.48% (p95 388.8 ms).
- Theo cửa sổ 30 s: RPS đỉnh 182.95 (120–150 s) rồi giảm 180.32 → 174.15 → 164.61; tỷ lệ vi phạm 1.15% → 29.78% → 32.48% → 37.54%.
- So với Load (20 VUs): p95 chỉ 16 ms, 0 lỗi → độ trễ tăng hàng chục lần.

### Nguyên nhân khả dĩ
- SQLite ở chế độ journal mặc định, khóa ghi cấp tệp (`database.js` dòng 5–11, không bật WAL), làm cả `GET` bị chậm khi hàng đợi ghi bão hòa. `AvgConn` chỉ 0.02 ms và `AvgLat ≈ Mean` nên độ trễ nằm ở xử lý backend/DB, không phải mạng.
- `GET /api/categories` trả toàn bảng, không phân trang (`server.js` dòng 243–247). Do `POST`/`PUT` vi phạm SLA làm `startnextloop` bỏ qua `DELETE` (7,748 POST vs 3,904 DELETE), bảng tồn dư ~3,844 bản ghi, `bytes` của GET tăng từ 815 B lên 203,523 B (Max 232,413 B).
- `POST /api/login` luôn `UPDATE users` kể cả khi đăng nhập đúng (`server.js` dòng 47–50).

### Đề xuất khắc phục
Bật WAL + `busy_timeout`, phân trang `GET /api/categories`, cache danh mục, chỉ `UPDATE users` khi `login_attempts > 0`. SLA đề xuất: p95 ≤ 450–500 ms ở tải đỉnh, ≤ 15–30 ms ở tải thường.

### Tệp đính kèm cho issue
`results/23120226_Stress_20261130.jtl`, `reports/stress_html/index.html` và ảnh chụp trang Aggregate/Response Times của report (cần tự chụp).
