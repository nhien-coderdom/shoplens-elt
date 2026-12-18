"""Nạp dữ liệu Olist vào OLTP nguồn (Neon) như một cửa hàng đang vận hành.

Ý tưởng "replay":
  * Chọn một ngày cutoff trong dữ liệu gốc (mặc định 2018-06-30).
  * Dịch mọi mốc thời gian lên `offset_days` ngày để cutoff rơi đúng vào "hôm qua".
  * Phần đã "xảy ra" tới hôm qua -> schema `shop` (mốc tương lai để NULL, trạng thái lùi lại).
  * Phần chưa xảy ra -> schema `replay_queue`; simulator (M3) phát hành dần mỗi ngày.

Cách chạy (từ gốc repo):
    uv run python source_db/load_initial.py --reset
    uv run python source_db/load_initial.py --reset --cutoff 2018-06-30 --data-dir data/raw

Cần 9 file CSV của bộ "Brazilian E-Commerce Public Dataset by Olist" (Kaggle) trong --data-dir.
"""

from __future__ import annotations

import argparse
import datetime as dt
import io
import os
import sys
import time
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DDL_PATH = Path(__file__).with_name("ddl.sql")

CSV_FILES = {
    "customers": "olist_customers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}

ORDER_TS = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
]
# Mốc có thể "chưa xảy ra" ở thời điểm cutoff (estimated_delivery là dự kiến, biết ngay khi mua)
ORDER_MILESTONES = [
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
]
ZIP_COLS = {
    "customers": "customer_zip_code_prefix",
    "sellers": "seller_zip_code_prefix",
    "geolocation": "geolocation_zip_code_prefix",
}
# Thứ tự nạp tôn trọng khóa ngoại
LOAD_ORDER = [
    "category_translation",
    "products",
    "sellers",
    "customers",
    "geolocation",
    "orders",
    "order_items",
    "order_payments",
    "order_reviews",
]


def log(msg: str) -> None:
    print(msg, flush=True)


# ---------------------------------------------------------------------------
# Đọc CSV
# ---------------------------------------------------------------------------
def read_csvs(data_dir: Path) -> dict[str, pd.DataFrame]:
    missing = [f for f in CSV_FILES.values() if not (data_dir / f).exists()]
    if missing:
        raise SystemExit(
            f"Thiếu file trong {data_dir}:\n  - "
            + "\n  - ".join(missing)
            + "\nTải bộ dữ liệu Olist từ Kaggle và giải nén vào thư mục này"
            + " (xem docs/BUILD_LOG.md, M2)."
        )
    frames: dict[str, pd.DataFrame] = {}
    for name, file in CSV_FILES.items():
        # utf-8-sig: file translation có BOM ở đầu
        dtype = {col: "string" for col in ZIP_COLS.values()}
        df = pd.read_csv(data_dir / file, encoding="utf-8-sig", dtype=dtype, keep_default_na=True)
        frames[name] = df
    for col in ORDER_TS:
        frames["orders"][col] = pd.to_datetime(frames["orders"][col])
    frames["order_items"]["shipping_limit_date"] = pd.to_datetime(
        frames["order_items"]["shipping_limit_date"]
    )
    for col in ("review_creation_date", "review_answer_timestamp"):
        frames["order_reviews"][col] = pd.to_datetime(frames["order_reviews"][col])
    # Cột số nguyên có NaN bị pandas đọc thành float (40.0) -> ép về Int64 để COPY vào INTEGER
    for col in [
        c
        for c in frames["products"].columns
        if c.startswith("product_") and c not in ("product_id", "product_category_name")
    ]:
        frames["products"][col] = frames["products"][col].astype("Int64")
    # zip prefix là mã 5 chữ số, CSV có thể đã mất số 0 đầu
    for name, col in ZIP_COLS.items():
        frames[name][col] = frames[name][col].str.zfill(5)
    return frames


# ---------------------------------------------------------------------------
# Biến đổi: dịch thời gian, tách phần đã phát hành / hàng đợi
# ---------------------------------------------------------------------------
def shift_times(frames: dict[str, pd.DataFrame], offset: pd.Timedelta) -> None:
    for col in ORDER_TS:
        frames["orders"][col] = frames["orders"][col] + offset
    frames["order_items"]["shipping_limit_date"] += offset
    for col in ("review_creation_date", "review_answer_timestamp"):
        frames["order_reviews"][col] = frames["order_reviews"][col] + offset


def status_at_cutoff(row: pd.Series) -> str:
    """Trạng thái đơn tại thời điểm cutoff, suy từ các mốc đã xảy ra."""
    truth = row["order_status"]
    if truth not in ("delivered", "shipped"):
        # canceled/unavailable/invoiced/processing/created/approved: giữ nguyên
        return truth
    if pd.notna(row["order_delivered_customer_date"]):
        return "delivered"
    if pd.notna(row["order_delivered_carrier_date"]):
        return "shipped"
    if pd.notna(row["order_approved_at"]):
        return "approved"
    return "created"


def split_release(
    frames: dict[str, pd.DataFrame], cutoff_end: pd.Timestamp
) -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame], pd.DataFrame]:
    """Trả về (shop, queue, order_updates)."""
    orders = frames["orders"]
    released_mask = orders["order_purchase_timestamp"] < cutoff_end
    rel_orders = orders[released_mask].copy()
    q_orders = orders[~released_mask].copy()
    rel_ids = set(rel_orders["order_id"])

    # Đơn đã phát hành: mốc trong tương lai -> NULL, trạng thái lùi lại
    truth = rel_orders[["order_id", "order_status", *ORDER_MILESTONES]].copy()
    future_any = pd.Series(False, index=rel_orders.index)
    for col in ORDER_MILESTONES:
        is_future = rel_orders[col] >= cutoff_end
        future_any |= is_future
        rel_orders.loc[is_future, col] = pd.NaT
    if future_any.any():
        rel_orders.loc[future_any, "order_status"] = rel_orders[future_any].apply(
            status_at_cutoff, axis=1
        )
    updates = truth[future_any]

    def by_order(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        mask = df["order_id"].isin(rel_ids)
        return df[mask], df[~mask]

    rel_items, q_items = by_order(frames["order_items"])
    rel_pay, q_pay = by_order(frames["order_payments"])

    cust_rel_ids = set(rel_orders["customer_id"])
    customers = frames["customers"]
    rel_cust = customers[customers["customer_id"].isin(cust_rel_ids)]
    q_cust = customers[~customers["customer_id"].isin(cust_rel_ids)]

    reviews = frames["order_reviews"]
    # Review được phát hành khi đã có câu trả lời (answer) trước cutoff;
    # thiếu answer thì xét theo ngày tạo review
    done_at = reviews["review_answer_timestamp"].fillna(reviews["review_creation_date"])
    rev_released = reviews["order_id"].isin(rel_ids) & (done_at < cutoff_end)
    rel_rev, q_rev = reviews[rev_released], reviews[~rev_released]

    shop = {
        "category_translation": frames["category_translation"],
        "products": frames["products"],
        "sellers": frames["sellers"],
        "geolocation": frames["geolocation"],
        "customers": rel_cust,
        "orders": rel_orders,
        "order_items": rel_items,
        "order_payments": rel_pay,
        "order_reviews": rel_rev,
    }
    queue = {
        "customers": q_cust,
        "orders": q_orders,
        "order_items": q_items,
        "order_payments": q_pay,
        "order_reviews": q_rev,
    }
    return shop, queue, updates


# ---------------------------------------------------------------------------
# Ghi vào Postgres bằng COPY (nhanh hơn INSERT nhiều lần)
# ---------------------------------------------------------------------------
def copy_df(cur: psycopg.Cursor, table: str, df: pd.DataFrame) -> int:
    if df.empty:
        return 0
    cols = list(df.columns)
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False, na_rep="\\N", date_format="%Y-%m-%d %H:%M:%S")
    buf.seek(0)
    col_sql = ", ".join(cols)
    with cur.copy(f"COPY {table} ({col_sql}) FROM STDIN WITH (FORMAT csv, NULL '\\N')") as copy:
        while chunk := buf.read(1 << 20):
            copy.write(chunk)
    return len(df)


def source_url() -> str:
    url = os.getenv("SOURCE_DB_URL") or os.getenv("DATABASE_URL")
    if not url:
        raise SystemExit("Thiếu DATABASE_URL (hoặc SOURCE_DB_URL) trong .env")
    return url


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--data-dir", type=Path, default=ROOT / "data" / "raw")
    p.add_argument(
        "--cutoff",
        type=dt.date.fromisoformat,
        default=dt.date(2018, 6, 30),
        help="ngày cuối cùng (theo dữ liệu gốc) coi như đã xảy ra; mặc định 2018-06-30",
    )
    p.add_argument(
        "--today",
        type=dt.date.fromisoformat,
        default=dt.date.today(),
        help="ngày 'hôm nay'; cutoff được dịch tới hôm qua (mặc định: ngày hiện tại)",
    )
    p.add_argument(
        "--geo-full",
        action="store_true",
        help="nạp cả dòng geolocation trùng lặp hoàn toàn (mặc định bỏ để tiết kiệm dung lượng)",
    )
    p.add_argument(
        "--reset", action="store_true", help="xóa và tạo lại schema shop + replay_queue (bắt buộc)"
    )
    p.add_argument(
        "--dry-run", action="store_true", help="chỉ tính toán và in số dòng, không ghi DB"
    )
    return p.parse_args()


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env")
    args = parse_args()
    if not args.reset and not args.dry_run:
        raise SystemExit("Script sẽ XÓA schema shop và replay_queue. Thêm --reset để xác nhận.")

    t0 = time.time()
    log(f"Đọc CSV từ {args.data_dir} ...")
    frames = read_csvs(args.data_dir)
    csv_counts = {k: len(v) for k, v in frames.items()}

    # Làm sạch nhỏ, có ghi số dòng bị loại
    dropped: dict[str, int] = {}
    geo = frames["geolocation"]
    if not args.geo_full:
        frames["geolocation"] = geo.drop_duplicates()
        dropped["geolocation (trùng hoàn toàn)"] = len(geo) - len(frames["geolocation"])
    rev = frames["order_reviews"]
    frames["order_reviews"] = rev.drop_duplicates(subset=["review_id", "order_id"])
    dropped["order_reviews (trùng khóa)"] = len(rev) - len(frames["order_reviews"])

    shifted_cutoff = args.today - dt.timedelta(days=1)
    offset_days = (shifted_cutoff - args.cutoff).days
    offset = pd.Timedelta(days=offset_days)
    cutoff_end = pd.Timestamp(shifted_cutoff) + pd.Timedelta(days=1)  # < 00:00 hôm nay
    log(
        f"Cutoff gốc {args.cutoff} -> {shifted_cutoff} (hôm qua), "
        f"dịch {offset_days} ngày; dữ liệu trước {cutoff_end} được phát hành."
    )
    shift_times(frames, offset)
    shop, queue, updates = split_release(frames, cutoff_end)

    # Bảng tóm tắt + kiểm tra cân đối số dòng
    log("\nBảng                    CSV       shop    replay_queue   bị loại")
    ok = True
    for name in LOAD_ORDER:
        n_csv = csv_counts[name]
        n_shop = len(shop[name])
        n_q = len(queue.get(name, ()))
        n_drop = sum(v for k, v in dropped.items() if k.startswith(name + " "))
        balanced = n_shop + n_q + n_drop == n_csv
        ok &= balanced
        flag = "" if balanced else "  <-- LỆCH"
        log(f"{name:<22}{n_csv:>8} {n_shop:>10} {n_q:>15} {n_drop:>9}{flag}")
    log(f"order_updates (đơn chờ cập nhật mốc): {len(updates)}")
    if not ok:
        log("Tổng số dòng không khớp CSV – dừng.")
        return 1
    if args.dry_run:
        log("\n--dry-run: không ghi gì vào database.")
        return 0

    log("\nKết nối database nguồn ...")
    with psycopg.connect(source_url(), connect_timeout=20) as conn:
        with conn.cursor() as cur:
            log("Tạo lại schema shop + replay_queue (ddl.sql) ...")
            cur.execute(DDL_PATH.read_text(encoding="utf-8"))
            for name in LOAD_ORDER:
                n = copy_df(cur, f"shop.{name}", shop[name])
                log(f"  shop.{name:<22} {n:>9} dòng")
            for name, df in queue.items():
                n = copy_df(cur, f"replay_queue.{name}", df)
                log(f"  replay_queue.{name:<14} {n:>9} dòng")
            n = copy_df(cur, "replay_queue.order_updates", updates)
            log(f"  replay_queue.order_updates  {n:>9} dòng")
            cur.execute(
                "INSERT INTO replay_queue.load_meta (original_cutoff, shifted_cutoff, offset_days)"
                " VALUES (%s, %s, %s)",
                (args.cutoff, shifted_cutoff, offset_days),
            )
            cur.execute("ANALYZE")
        conn.commit()

        # Kiểm tra sau khi nạp
        with conn.cursor() as cur:
            cur.execute("SELECT order_status, COUNT(*) FROM shop.orders GROUP BY 1 ORDER BY 2 DESC")
            log("\nTrạng thái đơn trong shop.orders:")
            for status, cnt in cur.fetchall():
                log(f"  {status:<12} {cnt:>8}")
            cur.execute(
                "SELECT MIN(order_purchase_timestamp), MAX(order_purchase_timestamp)"
                " FROM shop.orders"
            )
            lo, hi = cur.fetchone()
            log(f"Khoảng ngày đặt hàng: {lo} -> {hi}")
            cur.execute("SELECT pg_size_pretty(pg_database_size(current_database()))")
            log(f"Dung lượng database: {cur.fetchone()[0]}")

    log(f"\nXong trong {time.time() - t0:.0f}s. Khóa ngoại được Postgres kiểm khi COPY.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
