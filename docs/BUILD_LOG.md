# ShopLens – Nhật ký xây dựng

File này ghi lại **những gì đã thực hiện** ở từng module, theo kế hoạch 13 module (M0–M12).
Mỗi module ghi: mục tiêu, giải thích cho người mới, việc đã làm, file tạo ra, cách kiểm tra,
quyết định kỹ thuật, và việc còn treo.

| Module | Trạng thái | PR | Ngày |
|---|---|---|---|
| M0. Repo & hạ tầng | ✅ Merged | [#1](https://github.com/nhien-coderdom/shoplens-elt/pull/1) | 2026-12-16 |
| M1. Business Requirements | ✅ Merged | [#2](https://github.com/nhien-coderdom/shoplens-elt/pull/2) | 2026-12-16 |
| M2. OLTP nguồn | ✅ Đã nạp Neon, chờ bạn push | – | 2026-12-18 |
| M3. Simulator | ⚪ Chưa bắt đầu | | |
| M4. Ingestion dlt | ⚪ Chưa bắt đầu | | |
| M5. Bronze & Staging | ⚪ Chưa bắt đầu | | |
| M6. Intermediate & Snapshot | ⚪ Chưa bắt đầu | | |
| M7. Gold (star schema) | ⚪ Chưa bắt đầu | | |
| M8. Platinum (marts) | ⚪ Chưa bắt đầu | | |
| M9. Data quality | ⚪ Chưa bắt đầu | | |
| M10. Dashboards | ⚪ Chưa bắt đầu | | |
| M11. Orchestration & CI/CD | ⚪ Chưa bắt đầu | | |
| M12. Tài liệu & portfolio | ⚪ Chưa bắt đầu | | |

---

## M0. Repo & hạ tầng

**Mục tiêu:** có repo chạy được và kết nối được cả hai database trước khi viết dòng SQL đầu tiên.

### Giải thích cho người mới

- **Vì sao hai database?** Neon đóng vai *database vận hành* của cửa hàng (OLTP): app ghi/sửa từng đơn, chỉ giữ
  trạng thái hiện tại. Supabase đóng vai *warehouse* (OLAP) của team data: nhận bản sao dữ liệu, giữ lịch sử,
  tối ưu cho câu hỏi tổng hợp. Không chạy truy vấn phân tích nặng trên DB production để khỏi làm chậm app.
- **Vì sao dùng cloud?** Pipeline chạy trên GitHub Actions (máy chủ trên internet), nên database phải truy cập
  được qua internet; laptop không bật 24/7. Docker local chỉ để thử offline.
- **uv / uv.lock**: quản lý Python và thư viện; file lock đảm bảo mọi máy cài cùng phiên bản.
- **Linter (ruff, sqlfluff)**: tự kiểm tra code đúng chuẩn. **CI**: GitHub tự chạy linter mỗi khi mở PR.
- **.env**: chứa mật khẩu, không bao giờ commit; `.env.example` là mẫu để sao chép.

### Việc đã làm

1. **Khởi tạo project Python bằng uv**
   - `pyproject.toml` với Python 3.12, `package = false` (đây là project ứng dụng, không phải thư viện).
   - Dependency chính: `dlt[postgres]`, `dbt-core` 1.10, `dbt-postgres`, `psycopg[binary]` 3, `pandas`, `python-dotenv`.
   - Nhóm dev: `ruff`, `sqlfluff`, `sqlfluff-templater-dbt`, `pre-commit`.
   - `uv.lock` được commit để CI và máy khác cài đúng phiên bản (`uv sync --locked`).
   - Phiên bản thực tế lúc khóa: dlt 1.33.0, dbt-core 1.10.23, dbt-postgres 1.11.0, psycopg 3.3.10, sqlfluff 4.6.0, ruff 0.17.7.
2. **Quản lý bí mật**
   - `.env.example` liệt kê `SOURCE_DB_URL` và `WAREHOUSE_HOST/PORT/DB/USER/PASSWORD/SSLMODE`.
   - `.gitignore` chặn `.env*` (trừ `.env.example`), `profiles.yml`, `.dlt/secrets.toml`, dữ liệu CSV thô.
   - `pre-commit` có hook `detect-private-key`.
3. **PostgreSQL local** – `docker-compose.yml` dựng Postgres 16, script `docker/init/01_create_warehouse.sql`
   tạo thêm database `warehouse` cạnh `shop` để mô phỏng hai hệ thống khi làm offline.
4. **Lint**
   - `.sqlfluff`: dialect postgres, keyword viết HOA, dòng tối đa 120. Tạm dùng `templater = jinja`; sẽ
     đổi sang `templater = dbt` ở M5 khi có dbt project.
   - Ruff cấu hình trong `pyproject.toml` (rule E, F, W, I, B, UP, SIM; dòng 100).
5. **CI bản đầu** – `.github/workflows/ci.yml` chạy khi mở PR và push vào `main`:
   `uv sync --locked` → `ruff check` → `ruff format --check` → `sqlfluff lint` các file `.sql` đã track.
6. **Script kiểm tra kết nối** – `scripts/check_connections.py` đọc `.env`, kết nối hai database bằng
   psycopg, in `[OK]`/`[FAIL]` kèm tên database, user, phiên bản Postgres; trả mã thoát 1 nếu lỗi.
7. **README khung** – mục đích, sơ đồ kiến trúc (Mermaid), bảng tech stack, cách cài, cấu trúc repo,
   quy ước nhánh/commit. **PR template** nhắc cập nhật nhật ký này.
8. Thư mục giữ chỗ cho các module sau: `source_db/`, `generator/`, `ingestion/`, `docs/images/`.

### File tạo ra

```
.env.example  .gitignore  .python-version  .sqlfluff  .sqlfluffignore  .pre-commit-config.yaml
pyproject.toml  uv.lock  docker-compose.yml  docker/init/01_create_warehouse.sql
scripts/check_connections.py  .github/workflows/ci.yml  .github/pull_request_template.md
README.md  docs/BUILD_LOG.md
```

### Kiểm tra

| Kiểm tra | Kết quả |
|---|---|
| `uv sync` từ đầu | ✅ cài 106 package |
| `ruff check .` + `ruff format --check .` | ✅ pass |
| `sqlfluff lint` | ✅ pass |
| `check_connections.py` với 2 database Postgres 16 local | ✅ cả hai `[OK]`, exit 0 |
| `check_connections.py` với mật khẩu sai | ✅ báo `[FAIL]` đúng database lỗi, exit 1 |
| `check_connections.py` với Neon + Supabase thật | ⏳ chờ tạo project |
| CI xanh trên PR đầu tiên | ✅ PR #1 xanh, merge 2026-12-16 |

### Quyết định kỹ thuật

- **Supabase dùng Session pooler (IPv4)**, không dùng direct connection `db.<ref>.supabase.co` vì host đó
  chỉ có IPv6, runner GitHub Actions không kết nối được. Port 5432 (session mode) để dbt/dlt dùng được
  prepared statements và transaction bình thường.
- **Warehouse khai báo theo từng biến** (`WAREHOUSE_HOST`, ...) thay vì một URL, vì `profiles.yml` của dbt
  cần từng trường riêng; nguồn dùng một URL vì dlt nhận connection string trực tiếp.
- **SQLFluff templater jinja ở M0**, chuyển sang dbt ở M5, tránh lỗi "không tìm thấy dbt project".

### Còn treo (cần tài khoản của bạn)

- [x] Tạo project **Neon** `shoplens_db` (database mặc định `neondb`, branch `production`) → `DATABASE_URL` trong `.env`.
- [ ] Tạo project **Supabase** (warehouse) → điền `WAREHOUSE_*` (Session pooler).
- [ ] Chạy `check_connections.py` ra OK cho cả hai (Neon đã OK).

### Sự cố khi cài trên Windows (2026-12-16) và cách xử lý

| # | Sự cố | Nguyên nhân | Cách xử lý |
|---|---|---|---|
| 1 | Neon CLI không cài được plugin cho Codex / VS Code | Tích hợp tùy chọn của Neon cho công cụ AI | Bỏ qua – không ảnh hưởng pipeline |
| 2 | Neon agent skills cần Node ≥ 22.20 (máy có 20.19) | Tùy chọn của Neon CLI | Bỏ qua, hoặc `nvm install 22` → `nvm use 22` |
| 3 | `failed to resolve host 'aws-0-REGION.pooler.supabase.com'` | `WAREHOUSE_*` còn là giá trị mẫu | Tạo project Supabase, điền Session pooler vào `.env` |
| 4 | `UnicodeEncodeError` khi chạy `check_connections.py` | Console Windows dùng cp1258, không in được tiếng Việt | Script ép `sys.stdout` sang UTF-8 |
| 5 | `'uv' is not recognized` | Cài uv bằng `pip --user`, thư mục Scripts không nằm trong PATH | Cài bằng trình cài chính thức (README), tự thêm PATH |
| 6 | Neon cấp database `neondb`, tài liệu ghi `shop` | Neon tạo sẵn `neondb` cho mỗi project | Dùng luôn `neondb`; script đọc `DATABASE_URL` do `neon deploy` tạo, `SOURCE_DB_URL` chỉ để ghi đè |

Ghi chú: `neon init/deploy` còn tạo `neon.ts`, `package.json`, `node_modules/`, `.neon` (cấu hình app Node + Neon
Realtime). Pipeline ShopLens là Python nên **không dùng** các file này; `.neon` và `node_modules/` đã vào
`.gitignore`, `neon.ts`/`package.json` không commit.
- [ ] Bảo vệ nhánh `main` (Settings → Branches: require PR + status check `Lint (ruff + sqlfluff)`),
      bật Secret scanning / Push protection.

---

## M1. Business Requirements

**Mục tiêu:** chốt phạm vi trước khi code, để mọi model sau này đều truy được về một câu hỏi Q.

### Giải thích cho người mới

- **Business requirements** là bản thỏa thuận với người dùng nghiệp vụ: ai dùng dữ liệu, họ cần trả lời câu hỏi
  gì, và cái gì *không* làm. Thiếu bước này, dự án dễ "phình" vô tận và dashboard không ai dùng.
- **Metric definitions**: một định nghĩa duy nhất cho mỗi KPI. Ví dụ "GMV có trừ đơn hủy không?", "khách hàng là
  `customer_id` hay `customer_unique_id`?". Ghi rõ từ đầu để mọi biểu đồ ra cùng một con số.
- **Grain**: mức chi tiết của một dòng dữ liệu (ở đây: 1 sản phẩm trong 1 đơn). Sai grain là nguồn gốc của lỗi
  đếm trùng phổ biến nhất.
- **Ma trận truy vết Q → mart → dashboard**: bảo đảm mỗi câu hỏi có nơi tính (mart) và nơi hiển thị
  (dashboard); dùng lại ở M8 (exposures) và M10.

### Việc đã làm

1. `docs/business_requirements.md`
   - Document control, bối cảnh, 5 mục tiêu, phạm vi trong/ngoài.
   - Bảng stakeholder → quyết định cần đưa ra → câu hỏi → dashboard.
   - Q1–Q15 kèm kỹ thuật SQL và mart nguồn; **ma trận truy vết Q → mart → dashboard → loại biểu đồ**.
   - 11 metric policies (đơn hợp lệ, ghi nhận theo ngày đặt, `safe_divide`, cờ tháng chưa hết…).
   - **12 giả định đã chốt v1 (G1–G12)**, ví dụ: đơn `unavailable` không tính vào cancel rate mà báo riêng;
     đúng hạn so theo ngày; mỗi đơn giữ 1 review mới nhất; quy tắc hòa cho top 3 sản phẩm.
   - Tóm tắt yêu cầu chất lượng dữ liệu và mục Phần mở rộng.
2. `docs/metric_definitions.md`
   - 20 KPI, mỗi KPI có công thức SQL, bộ lọc, đơn vị, grain, model nguồn, mart, câu hỏi liên quan.
   - Quy tắc chấm điểm và 7 phân khúc RFM.
   - Phụ lục macro `safe_divide` và các dbt var (`min_orders_seller`, `min_reviews_product`, `review_keyword`,
     `price_buckets`).
3. README: thêm mục Tài liệu trỏ tới hai file trên.

### File tạo ra / sửa

```
docs/business_requirements.md   docs/metric_definitions.md   docs/BUILD_LOG.md   README.md
```

### Kiểm tra

| Kiểm tra | Kết quả |
|---|---|
| Mỗi Q1–Q15 có mart và dashboard trong ma trận | ✅ 15/15 |
| Mỗi KPI ở kế hoạch A3 có định nghĩa trong metric_definitions | ✅ 11/11 (+9 KPI phụ, gồm payment mix cho Q6) |
| Mọi giả định còn mở đã có quyết định | ✅ G1–G12 |
| CI lint | ⏳ trên PR #2 |

### Quyết định kỹ thuật

- Q15 tách ra mart riêng `mart_order_heatmap` (kế hoạch ghi là bảng phụ của `mart_sales_monthly`) vì grain khác
  (thứ × giờ, không theo tháng).
- Khoảng giá Q6 đặt thành var `price_buckets` để đổi mà không sửa SQL.

### Còn treo

- [ ] Bạn đọc lại G1–G12 và metric policies; muốn đổi gì thì sửa trước khi merge PR #2, sau đó coi như "chốt v1".

---

## M2. OLTP nguồn

**Mục tiêu:** 9 bảng Olist nằm trong Neon như một database production thật, có ràng buộc và cột audit.

### Giải thích cho người mới

- **DDL** (Data Definition Language) là các lệnh `CREATE TABLE …` mô tả cấu trúc bảng: cột, kiểu dữ liệu,
  khóa chính (PK – định danh duy nhất mỗi dòng), khóa ngoại (FK – dòng con phải trỏ tới dòng cha có thật).
- **Cột audit** `created_at`, `updated_at`, `is_deleted`: database thật luôn có. `updated_at` được trigger tự cập
  nhật mỗi khi sửa dòng – nhờ đó ở M4 dlt chỉ cần chép các dòng có `updated_at` mới hơn lần trước (incremental).
  `is_deleted` là "xóa mềm": đánh dấu thay vì xóa thật, để vẫn giữ lịch sử.
- **Replay**: Olist là dữ liệu 2016–2018 đã "đóng băng". Để giả lập một cửa hàng đang chạy, ta dịch toàn bộ thời
  gian lên cho ngày cutoff (mặc định 2018-06-30) trùng với *hôm qua*. Phần trước cutoff nạp vào `shop` như đã xảy
  ra; phần sau cutoff cất vào `replay_queue`, mỗi ngày simulator (M3) "phát hành" thêm một ngày.
- **Schema** là "thư mục" trong một database. Neon cấp database `neondb`, ta tạo 2 schema: `shop` (dữ liệu cửa
  hàng) và `replay_queue` (dữ liệu tương lai).

### Việc đã làm

1. `source_db/ddl.sql`
   - Schema `shop`: 9 bảng giữ nguyên tên cột Olist (kể cả lỗi chính tả `lenght`), thêm 3 cột audit cho mọi bảng.
   - Khóa chính: `order_items (order_id, order_item_id)`, `order_payments (order_id, payment_sequential)`,
     `order_reviews (review_id, order_id)` vì `review_id` bị trùng giữa các đơn; `geolocation` thêm `geo_id`
     tự tăng.
   - Khóa ngoại: order_items → orders, products, sellers; orders → customers; payments, reviews → orders.
   - CHECK: `order_status` thuộc 8 trạng thái, tiền không âm, `review_score` 1–5.
   - Trigger `set_updated_at` trên cả 9 bảng; index trên `updated_at` (cho dlt) và các cột join.
   - Schema `replay_queue`: `customers`, `orders`, `order_items`, `order_payments`, `order_reviews` (chưa phát
     hành), `order_updates` (đơn đã phát hành nhưng còn mốc tương lai, lưu trạng thái "thật"), `load_meta`
     (cutoff gốc, cutoff sau dịch, số ngày dịch – M3 cần).
2. `source_db/load_initial.py`
   - Đọc 9 CSV, chuẩn hóa: zip prefix đủ 5 chữ số, cột số nguyên có NaN ép về `Int64`, file translation có BOM.
   - Dịch thời gian `offset_days = (hôm qua − cutoff)` cho mọi cột thời gian.
   - Đơn đặt trước 00:00 hôm nay → `shop`; mốc `approved/carrier/delivered` rơi vào tương lai → `NULL`, trạng thái
     lùi tương ứng (delivered → shipped → approved → created), bản "thật" lưu vào `replay_queue.order_updates`.
   - Đơn sau cutoff (kèm khách, items, payments) → `replay_queue`. Review chỉ phát hành khi đã có câu trả lời
     (`review_answer_timestamp`) trước cutoff.
   - Bỏ dòng `geolocation` trùng hoàn toàn (tiết kiệm dung lượng free tier; `--geo-full` để giữ).
   - In bảng cân đối **CSV = shop + replay_queue + bị loại** cho từng bảng; lệch thì dừng, không ghi DB.
   - Ghi bằng `COPY` (nhanh), trong **một transaction**: lỗi giữa chừng thì không để lại dữ liệu dở dang.
   - Bắt buộc `--reset` (vì xóa schema cũ); `--dry-run` để xem số dòng mà không ghi.

### Cách chạy

1. Tải bộ dữ liệu [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
   (cần tài khoản Kaggle), giải nén 9 file CSV vào `data/raw/` (thư mục này đã bị `.gitignore` chặn).
2. Xem trước: `uv run python source_db/load_initial.py --dry-run`
3. Nạp thật: `uv run python source_db/load_initial.py --reset`

### Kiểm tra

| Kiểm tra | Kết quả |
|---|---|
| `ruff`, `sqlfluff lint source_db/ddl.sql` | ✅ pass |
| Chạy trên dữ liệu giả lập 2.000 đơn (cùng cấu trúc Olist) với Postgres 16 local | ✅ cân đối 9/9 bảng, COPY qua FK không lỗi |
| Không đơn nào trong `shop.orders` có mốc ≥ hôm nay | ✅ 0 dòng |
| Review nhiều dòng / có dấu ngoặc kép, zip 5 chữ số, cột số nguyên | ✅ |
| Trigger `updated_at` đổi khi UPDATE | ✅ |
| Nạp dữ liệu Olist thật vào Neon (2026-12-18, 33 giây) | ✅ cân đối 9/9 bảng, không lỗi khóa ngoại |
| Dung lượng database Neon sau khi nạp | 247 MB |

### Quyết định kỹ thuật

- **Dùng schema `shop` trong database `neondb`** thay vì tạo database riêng `shop`: gói free của Neon đủ dùng,
  connection string giữ nguyên.
- **Cutoff mặc định 2018-06-30**: sau ngày này còn ~2 tháng dữ liệu dày, đủ cho simulator chạy hằng ngày khoảng
  2 tháng; đổi bằng `--cutoff`.
- **Phát hành review theo ngày trả lời** (không theo ngày tạo) để review đã nạp luôn đầy đủ, không phải cập nhật lại.
- **Đơn `canceled`/`unavailable`/`invoiced`/`processing` giữ nguyên trạng thái** khi lùi thời gian: Olist không
  có mốc thời gian cho các trạng thái này nên không suy ngược được.
- **Không nạp `category_translation` bằng dlt ở M4** (sẽ là seed dbt), nhưng vẫn có trong `shop` cho đủ 9 bảng.

### Kết quả nạp thật (2026-12-18)

Cutoff gốc 2018-06-30 → 2026-12-17, dịch 3.092 ngày. Đơn trong `shop` có ngày đặt từ 2025-02-21 tới 2026-12-17.

| Bảng | CSV | shop | replay_queue | Bị loại |
|---|---:|---:|---:|---:|
| category_translation | 71 | 71 | 0 | 0 |
| products | 32.951 | 32.951 | 0 | 0 |
| sellers | 3.095 | 3.095 | 0 | 0 |
| customers | 99.441 | 86.617 | 12.824 | 0 |
| geolocation | 1.000.163 | 738.332 | 0 | 261.831 (trùng hoàn toàn) |
| orders | 99.441 | 86.617 | 12.824 | 0 |
| order_items | 112.650 | 98.309 | 14.341 | 0 |
| order_payments | 103.886 | 90.661 | 13.225 | 0 |
| order_reviews | 99.224 | 83.907 | 15.317 | 0 |

`replay_queue.order_updates`: 1.713 đơn chờ lấp mốc thời gian.

Trạng thái trong `shop.orders`: delivered 82.262 · shipped 2.206 · unavailable 584 · canceled 481 · approved 455 ·
processing 300 · invoiced 278 · created 51.

Nhận xét: `review_id` trùng nhưng khóa ghép `(review_id, order_id)` không trùng dòng nào (0 bị loại); 26% dòng
geolocation là bản sao y hệt nên bỏ đi giảm đáng kể dung lượng.

**Tiêu chí "Hoàn thành khi" đạt:** CSV = shop + replay_queue + bị loại cho cả 9 bảng; COPY qua đủ khóa ngoại;
số dòng thật đã ghi vào Document Control.
