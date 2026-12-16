# ShopLens – ELT end-to-end cho thương mại điện tử

> Dự án Data Analytics cá nhân: dựng một pipeline ELT hoàn chỉnh trên dữ liệu
> Olist (Brazilian E-Commerce), từ database vận hành tới dashboard, chạy tự động mỗi ngày.

**Trạng thái:** 🚧 đang xây dựng – xem tiến độ từng module ở [`docs/BUILD_LOG.md`](docs/BUILD_LOG.md).

## Kiến trúc (nháp)

```mermaid
flowchart LR
    subgraph Source["OLTP nguồn · Neon"]
        SIM["generator/simulate_daily.py<br/>(giả lập đơn mới mỗi ngày)"] --> SHOP[("shop<br/>9 bảng Olist")]
    end
    subgraph Ingest["Ingestion · GitHub Actions"]
        DLT["dlt<br/>incremental + merge"]
    end
    subgraph WH["Warehouse · Supabase Postgres"]
        RAW[("raw_shop")] --> STG["silver: staging / intermediate"]
        STG --> GOLD["gold: dim_* / fct_*"]
        GOLD --> PLAT["platinum: mart_*"]
    end
    SHOP --> DLT --> RAW
    PLAT --> BI["Dashboards"]
```

| Lớp | Công cụ |
|---|---|
| OLTP nguồn | Neon (PostgreSQL serverless) |
| Ingestion (EL) | [dlt](https://dlthub.com) chạy trên GitHub Actions |
| Warehouse | Supabase (PostgreSQL) |
| Transform (T) | dbt-core + dbt-postgres |
| Chất lượng | dbt tests, dbt_expectations, SQLFluff |
| Orchestration / CI | GitHub Actions |
| Quản lý môi trường | uv |

## Cài đặt

Yêu cầu: Python 3.12, [uv](https://docs.astral.sh/uv/), (tùy chọn) Docker.

Cài uv trên Windows (PowerShell) – trình cài chính thức tự thêm uv vào PATH:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
# mở lại terminal rồi kiểm tra
uv --version
```

```bash
git clone https://github.com/<you>/shoplens-elt.git
cd shoplens-elt
uv sync                       # tạo .venv và cài toàn bộ dependency theo uv.lock
cp .env.example .env          # điền DATABASE_URL (Neon) và WAREHOUSE_* (Supabase)
uv run python scripts/check_connections.py
```

Kết quả mong đợi:

```
[OK]   Source (Neon)          db=neondb user=neondb_owner postgres=17.x
[OK]   Warehouse (Supabase)   db=postgres user=... postgres=17.x
Tất cả kết nối OK.
```

### Phát triển offline với Docker

```bash
docker compose up -d          # Postgres 16 với 2 database: shop và warehouse
# dùng khối "Dev local" trong .env.example
```

## Tài liệu

- [Business requirements (Q1–Q15)](docs/business_requirements.md)
- [Metric definitions](docs/metric_definitions.md)
- [Nhật ký xây dựng theo module](docs/BUILD_LOG.md)

## Cấu trúc repo

```
shoplens-elt/
├── .github/workflows/ci.yml   # lint khi mở PR
├── scripts/                   # tiện ích (check_connections.py, ...)
├── source_db/                 # M2: DDL + nạp dữ liệu ban đầu vào Neon
├── generator/                 # M3: simulator đơn hàng hằng ngày
├── ingestion/                 # M4: pipeline dlt
├── docs/                      # yêu cầu nghiệp vụ, metric, nhật ký build
└── docker-compose.yml         # Postgres local
```

## Quy ước làm việc

- Mỗi module (M0–M12) là một nhánh `feat/mX-...` và một PR vào `main`.
- `main` được bảo vệ: bắt buộc PR + CI xanh.
- Commit theo [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `ci:`, `chore:`).
- Không commit bí mật: `.env`, `profiles.yml`, `.dlt/secrets.toml` đều đã nằm trong `.gitignore`.

## Lint

```bash
uv run ruff check . && uv run ruff format --check .
uv run sqlfluff lint <file.sql>
uv run pre-commit install    # tùy chọn: chạy lint tự động trước mỗi commit
```
