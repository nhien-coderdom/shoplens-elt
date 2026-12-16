# ShopLens – Nhật ký xây dựng

File này ghi lại **những gì đã thực hiện** ở từng module, theo kế hoạch 13 module (M0–M12).
Mỗi module ghi: mục tiêu, việc đã làm, file tạo ra, cách kiểm tra, quyết định kỹ thuật,
và việc còn treo.

| Module | Trạng thái | PR | Ngày |
|---|---|---|---|
| M0. Repo & hạ tầng | 🟡 Code xong, chờ tạo Neon/Supabase | – | 2026-12-14 |
| M1. Business Requirements | ⚪ Chưa bắt đầu | | |
| M2. OLTP nguồn | ⚪ Chưa bắt đầu | | |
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
| CI xanh trên PR đầu tiên | ⏳ chờ repo GitHub |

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
