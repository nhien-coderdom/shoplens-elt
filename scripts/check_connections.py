"""Kiểm tra kết nối tới OLTP nguồn (Neon) và warehouse (Supabase).

Cách chạy:
    uv run python scripts/check_connections.py

Đọc biến môi trường (hoặc file .env ở gốc repo). In OK/FAIL cho từng database,
thoát mã 1 nếu có kết nối hỏng để dùng được trong CI.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
CONNECT_TIMEOUT = 10


def _require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise KeyError(f"thiếu biến môi trường {name}")
    return value


def source_conninfo() -> str:
    # SOURCE_DB_URL (nếu đặt) ghi đè, ví dụ khi dev bằng docker-compose.
    # Mặc định dùng DATABASE_URL mà Neon CLI (`neon deploy`) ghi vào .env.
    return os.getenv("SOURCE_DB_URL") or _require("DATABASE_URL")


def warehouse_conninfo() -> str:
    return psycopg.conninfo.make_conninfo(
        host=_require("WAREHOUSE_HOST"),
        port=os.getenv("WAREHOUSE_PORT", "5432"),
        dbname=os.getenv("WAREHOUSE_DB", "postgres"),
        user=_require("WAREHOUSE_USER"),
        password=_require("WAREHOUSE_PASSWORD"),
        sslmode=os.getenv("WAREHOUSE_SSLMODE", "require"),
    )


def check(label: str, get_conninfo) -> bool:
    try:
        conninfo = get_conninfo()
        with (
            psycopg.connect(conninfo, connect_timeout=CONNECT_TIMEOUT) as conn,
            conn.cursor() as cur,
        ):
            cur.execute("SELECT current_database(), current_user, split_part(version(), ' ', 2)")
            db, user, version = cur.fetchone()
        print(f"[OK]   {label:<22} db={db} user={user} postgres={version}")
        return True
    except Exception as exc:  # noqa: BLE001 – in mọi lỗi cho người dùng
        print(f"[FAIL] {label:<22} {type(exc).__name__}: {exc}")
        return False


def main() -> int:
    # Console Windows (cp1252/cp1258) không in được tiếng Việt có dấu → ép UTF-8.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env")
    results = [
        check("Source (Neon)", source_conninfo),
        check("Warehouse (Supabase)", warehouse_conninfo),
    ]
    if all(results):
        print("Tất cả kết nối OK.")
        return 0
    print("Có kết nối lỗi – kiểm tra lại .env (xem .env.example).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
