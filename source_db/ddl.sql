-- ShopLens – OLTP nguồn (Neon)
--
-- Schema `shop`        : 9 bảng Olist như database production của cửa hàng.
-- Schema `replay_queue`: dữ liệu "tương lai" chưa phát hành; simulator (M3) lấy dần mỗi ngày.
--
-- Quy ước:
--   * Giữ nguyên tên cột gốc của Olist (kể cả lỗi chính tả `lenght`); staging (M5) mới đổi tên.
--   * Mọi bảng `shop.*` có 3 cột audit: created_at, updated_at, is_deleted.
--   * Trigger tự cập nhật updated_at khi UPDATE, để dlt (M4) nạp incremental theo updated_at.
--
-- File này được chạy bởi source_db/load_initial.py --reset (xóa và tạo lại cả hai schema).

DROP SCHEMA IF EXISTS replay_queue CASCADE;
DROP SCHEMA IF EXISTS shop CASCADE;
CREATE SCHEMA shop;
CREATE SCHEMA replay_queue;

-- ---------------------------------------------------------------------------
-- Trigger dùng chung: updated_at = now() mỗi khi dòng bị sửa
-- ---------------------------------------------------------------------------
CREATE FUNCTION shop.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$;

-- ---------------------------------------------------------------------------
-- Danh mục (master data)
-- ---------------------------------------------------------------------------
CREATE TABLE shop.category_translation (
    product_category_name TEXT PRIMARY KEY,
    product_category_name_english TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE shop.products (
    product_id TEXT PRIMARY KEY,
    product_category_name TEXT,
    product_name_lenght INTEGER,
    product_description_lenght INTEGER,
    product_photos_qty INTEGER,
    product_weight_g INTEGER,
    product_length_cm INTEGER,
    product_height_cm INTEGER,
    product_width_cm INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE shop.sellers (
    seller_id TEXT PRIMARY KEY,
    seller_zip_code_prefix TEXT NOT NULL,
    seller_city TEXT,
    seller_state CHAR(2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE shop.customers (
    customer_id TEXT PRIMARY KEY,
    customer_unique_id TEXT NOT NULL,
    customer_zip_code_prefix TEXT NOT NULL,
    customer_city TEXT,
    customer_state CHAR(2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE
);

-- geolocation gốc không có khóa: thêm geo_id tự tăng
CREATE TABLE shop.geolocation (
    geo_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    geolocation_zip_code_prefix TEXT NOT NULL,
    geolocation_lat DOUBLE PRECISION,
    geolocation_lng DOUBLE PRECISION,
    geolocation_city TEXT,
    geolocation_state CHAR(2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE
);

-- ---------------------------------------------------------------------------
-- Giao dịch
-- ---------------------------------------------------------------------------
CREATE TABLE shop.orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES shop.customers (customer_id),
    order_status TEXT NOT NULL,
    order_purchase_timestamp TIMESTAMP NOT NULL,
    order_approved_at TIMESTAMP,
    order_delivered_carrier_date TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT orders_status_chk CHECK (
        order_status IN (
            'created', 'approved', 'invoiced', 'processing',
            'shipped', 'delivered', 'canceled', 'unavailable'
        )
    )
);

CREATE TABLE shop.order_items (
    order_id TEXT NOT NULL REFERENCES shop.orders (order_id),
    order_item_id INTEGER NOT NULL,
    product_id TEXT NOT NULL REFERENCES shop.products (product_id),
    seller_id TEXT NOT NULL REFERENCES shop.sellers (seller_id),
    shipping_limit_date TIMESTAMP,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    freight_value NUMERIC(12, 2) NOT NULL CHECK (freight_value >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE shop.order_payments (
    order_id TEXT NOT NULL REFERENCES shop.orders (order_id),
    payment_sequential INTEGER NOT NULL,
    payment_type TEXT NOT NULL,
    payment_installments INTEGER NOT NULL,
    payment_value NUMERIC(12, 2) NOT NULL CHECK (payment_value >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (order_id, payment_sequential)
);

-- review_id bị trùng giữa nhiều đơn → khóa ghép (review_id, order_id)
CREATE TABLE shop.order_reviews (
    review_id TEXT NOT NULL,
    order_id TEXT NOT NULL REFERENCES shop.orders (order_id),
    review_score SMALLINT NOT NULL CHECK (review_score BETWEEN 1 AND 5),
    review_comment_title TEXT,
    review_comment_message TEXT,
    review_creation_date TIMESTAMP,
    review_answer_timestamp TIMESTAMP,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (review_id, order_id)
);

-- ---------------------------------------------------------------------------
-- Index cho truy vấn incremental (dlt lọc theo updated_at) và join hay dùng
-- ---------------------------------------------------------------------------
CREATE INDEX ix_orders_updated_at ON shop.orders (updated_at);
CREATE INDEX ix_orders_customer_id ON shop.orders (customer_id);
CREATE INDEX ix_order_items_updated_at ON shop.order_items (updated_at);
CREATE INDEX ix_order_items_product_id ON shop.order_items (product_id);
CREATE INDEX ix_order_items_seller_id ON shop.order_items (seller_id);
CREATE INDEX ix_order_payments_updated_at ON shop.order_payments (updated_at);
CREATE INDEX ix_order_reviews_updated_at ON shop.order_reviews (updated_at);
CREATE INDEX ix_order_reviews_order_id ON shop.order_reviews (order_id);
CREATE INDEX ix_customers_updated_at ON shop.customers (updated_at);
CREATE INDEX ix_products_updated_at ON shop.products (updated_at);
CREATE INDEX ix_sellers_updated_at ON shop.sellers (updated_at);
CREATE INDEX ix_geolocation_zip ON shop.geolocation (geolocation_zip_code_prefix);

-- ---------------------------------------------------------------------------
-- Trigger updated_at cho mọi bảng
-- ---------------------------------------------------------------------------
CREATE TRIGGER trg_category_translation_updated_at BEFORE UPDATE ON shop.category_translation
FOR EACH ROW EXECUTE FUNCTION shop.set_updated_at();
CREATE TRIGGER trg_products_updated_at BEFORE UPDATE ON shop.products
FOR EACH ROW EXECUTE FUNCTION shop.set_updated_at();
CREATE TRIGGER trg_sellers_updated_at BEFORE UPDATE ON shop.sellers
FOR EACH ROW EXECUTE FUNCTION shop.set_updated_at();
CREATE TRIGGER trg_customers_updated_at BEFORE UPDATE ON shop.customers
FOR EACH ROW EXECUTE FUNCTION shop.set_updated_at();
CREATE TRIGGER trg_geolocation_updated_at BEFORE UPDATE ON shop.geolocation
FOR EACH ROW EXECUTE FUNCTION shop.set_updated_at();
CREATE TRIGGER trg_orders_updated_at BEFORE UPDATE ON shop.orders
FOR EACH ROW EXECUTE FUNCTION shop.set_updated_at();
CREATE TRIGGER trg_order_items_updated_at BEFORE UPDATE ON shop.order_items
FOR EACH ROW EXECUTE FUNCTION shop.set_updated_at();
CREATE TRIGGER trg_order_payments_updated_at BEFORE UPDATE ON shop.order_payments
FOR EACH ROW EXECUTE FUNCTION shop.set_updated_at();
CREATE TRIGGER trg_order_reviews_updated_at BEFORE UPDATE ON shop.order_reviews
FOR EACH ROW EXECUTE FUNCTION shop.set_updated_at();

-- ---------------------------------------------------------------------------
-- replay_queue: dữ liệu chưa phát hành (không có khóa ngoại, simulator tự kiểm)
-- ---------------------------------------------------------------------------
-- Đơn đặt sau ngày cutoff, kèm khách, items, payments của đơn đó
CREATE TABLE replay_queue.customers (LIKE shop.customers INCLUDING DEFAULTS);
CREATE TABLE replay_queue.orders (LIKE shop.orders INCLUDING DEFAULTS);
CREATE TABLE replay_queue.order_items (LIKE shop.order_items INCLUDING DEFAULTS);
CREATE TABLE replay_queue.order_payments (LIKE shop.order_payments INCLUDING DEFAULTS);
-- Review có review_answer_timestamp sau cutoff (kể cả review của đơn đã phát hành)
CREATE TABLE replay_queue.order_reviews (LIKE shop.order_reviews INCLUDING DEFAULTS);

-- Đơn ĐÃ phát hành nhưng còn mốc thời gian trong tương lai:
-- lưu trạng thái/mốc "thật" để simulator lấp dần khi tới ngày
CREATE TABLE replay_queue.order_updates (
    order_id TEXT PRIMARY KEY,
    order_status TEXT NOT NULL,
    order_approved_at TIMESTAMP,
    order_delivered_carrier_date TIMESTAMP,
    order_delivered_customer_date TIMESTAMP
);

-- Thông tin lần nạp ban đầu (simulator cần offset và cutoff)
CREATE TABLE replay_queue.load_meta (
    id SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    original_cutoff DATE NOT NULL,
    shifted_cutoff DATE NOT NULL,
    offset_days INTEGER NOT NULL,
    loaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX ix_rq_orders_purchase ON replay_queue.orders (order_purchase_timestamp);
CREATE INDEX ix_rq_reviews_answer ON replay_queue.order_reviews (review_answer_timestamp);
