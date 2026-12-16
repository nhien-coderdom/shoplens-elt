# ShopLens – Metric Definitions

> **Trạng thái: chốt v1 (2026-12-16).** Quy tắc chung (đơn hợp lệ, tiền tệ, múi giờ…) nằm ở
> [`business_requirements.md` §5–6](business_requirements.md#5-metric-policies-quy-tắc-chung).

**Vì sao cần file này?** Hai người cùng tính "doanh thu tháng 3" rất dễ ra hai số khác nhau: người thì trừ đơn hủy,
người thì không; người tính cả phí ship, người thì không. File này ghi **một định nghĩa duy nhất** cho mỗi KPI, để
dashboard, SQL ad-hoc và báo cáo đều ra cùng một con số.

Mỗi KPI ghi: **công thức**, **bộ lọc**, **đơn vị**, **grain** (mức chi tiết thấp nhất có thể tính), **model nguồn**
(nơi lấy dữ liệu ở tầng Gold) và **mart** (nơi KPI được tính sẵn cho BI).

Ký hiệu dùng chung:

- **Đơn hợp lệ**: `order_status NOT IN ('canceled', 'unavailable')`
- **Đơn đã giao**: `order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL`

---

## 1. Doanh số

### GMV (Gross Merchandise Value)

| | |
|---|---|
| Công thức | `SUM(price + freight_value)` |
| Bộ lọc | Đơn hợp lệ |
| Đơn vị | BRL |
| Grain | Order item |
| Model nguồn | `fct_order_items` (join `fct_orders` để lọc trạng thái) |
| Mart | `mart_sales_monthly`, `mart_category_performance`, `mart_geo_sales`, `mart_seller_scorecard` |
| Câu hỏi | Q1, Q2, Q10, Q12, Q13 |
| Ghi chú | Luôn báo cáo kèm **Product Revenue** = `SUM(price)` (không có phí ship). |

### Product Revenue

`SUM(price)` – cùng bộ lọc và nguồn với GMV. Đơn vị BRL.

### Số đơn (Orders)

| | |
|---|---|
| Công thức | `COUNT(DISTINCT order_id)` |
| Bộ lọc | Đơn hợp lệ |
| Đơn vị | đơn |
| Model nguồn | `fct_orders` |
| Câu hỏi | Q1, Q2, Q10, Q13 |

### AOV (Average Order Value)

| | |
|---|---|
| Công thức | `safe_divide(GMV, Số đơn)` |
| Bộ lọc | Đơn hợp lệ |
| Đơn vị | BRL / đơn |
| Câu hỏi | Q1 |
| Ghi chú | Không lấy trung bình của AOV từng ngày; luôn tính lại từ tổng GMV / tổng đơn của kỳ. |

### Items per order

`safe_divide(COUNT(*) order items, COUNT(DISTINCT order_id))` – đơn hợp lệ, nguồn `fct_order_items`.

### Tăng trưởng MoM / YoY

| | |
|---|---|
| Công thức | `safe_divide(GMV_kỳ_này - GMV_kỳ_trước, GMV_kỳ_trước)` với `LAG(gmv, 1)` (MoM) và `LAG(gmv, 12)` (YoY) theo tháng |
| Đơn vị | % |
| Mart | `mart_sales_monthly` |
| Ghi chú | Kỳ đầu tiên → `NULL`. Tháng chưa kết thúc gắn `is_partial_month = true`. |

## 2. Vận hành đơn hàng

### Cancel rate

| | |
|---|---|
| Công thức | `safe_divide(COUNT(*) FILTER (WHERE order_status = 'canceled'), COUNT(*))` |
| Bộ lọc | **Mọi** đơn được tạo trong kỳ (mẫu số gồm cả đơn hủy) |
| Đơn vị | % |
| Model nguồn | `fct_orders` |
| Mart | `mart_order_funnel` |
| Câu hỏi | Q3 |

### Unavailable rate

Như cancel rate nhưng tử số là `order_status = 'unavailable'` (quyết định G1).

### Phễu trạng thái (Order funnel)

Số đơn đã đi qua từng mốc, theo tháng đặt hàng:
`created` (mọi đơn) → `approved` (`order_approved_at IS NOT NULL`) → `shipped` (`order_delivered_carrier_date IS NOT NULL`)
→ `delivered` (đơn đã giao). Nguồn `fct_orders`, mart `mart_order_funnel`, câu hỏi Q3.

## 3. Giao hàng

### On-time delivery rate

| | |
|---|---|
| Công thức | `safe_divide(COUNT(*) FILTER (WHERE delivered_customer_date::date <= estimated_delivery_date::date), COUNT(*))` |
| Bộ lọc | Đơn đã giao |
| Đơn vị | % |
| Model nguồn | `fct_orders` (cột `is_late` = phủ định điều kiện trên) |
| Mart | `mart_delivery_performance` |
| Câu hỏi | Q4, Q10 (dạng late rate = 1 − on-time) |

### Delivery lead time

| | |
|---|---|
| Công thức | `EXTRACT(EPOCH FROM delivered_customer_date - purchase_timestamp) / 86400` |
| Bộ lọc | Đơn đã giao |
| Đơn vị | ngày (1 chữ số thập phân) |
| Thống kê báo cáo | **Trung vị (P50) và P90** bằng `PERCENTILE_CONT`, trung bình chỉ để tham khảo |
| Model nguồn | `fct_orders.lead_time_days` |
| Câu hỏi | Q4 |

### Freight ratio

| | |
|---|---|
| Công thức | `safe_divide(SUM(freight_value), SUM(price))` |
| Bộ lọc | Đơn hợp lệ |
| Đơn vị | % |
| Model nguồn | `fct_order_items` |
| Mart | `mart_delivery_performance` |
| Câu hỏi | Q11 |

## 4. Khách hàng

### Repeat purchase rate

| | |
|---|---|
| Công thức | `safe_divide(COUNT(*) FILTER (WHERE so_don >= 2), COUNT(*))` trên bảng 1 dòng / khách |
| Bộ lọc | Đơn hợp lệ; khách = `customer_unique_id` |
| Đơn vị | % |
| Model nguồn | `int_customer_orders` → `dim_customer` |
| Mart | `mart_customer_rfm` |
| Câu hỏi | Q7 |

### Cohort retention

| | |
|---|---|
| Định nghĩa cohort | Tháng của đơn hợp lệ **đầu tiên** của khách |
| Công thức | `retention(cohort, n) = số khách của cohort có đơn hợp lệ ở tháng thứ n / số khách của cohort` |
| Đơn vị | % (tháng 0 luôn = 100%) |
| Mart | `mart_cohort_retention` (1 dòng = cohort × month_number) |
| Câu hỏi | Q8 |

### RFM

| Thành phần | Định nghĩa |
|---|---|
| Recency | Số ngày từ đơn hợp lệ gần nhất tới ngày tham chiếu (G8) |
| Frequency | Số đơn hợp lệ |
| Monetary | Tổng GMV của khách |
| Điểm | `NTILE(5)` cho từng thành phần (R: càng gần càng cao; F, M: càng lớn càng cao) |

Phân khúc (theo điểm R và trung bình điểm F+M):

| Phân khúc | Điều kiện |
|---|---|
| Champions | R ≥ 4 và FM ≥ 4 |
| Loyal | R ≥ 3 và FM ≥ 3 |
| Potential | R ≥ 4 và FM < 3 |
| At Risk | R ≤ 2 và FM ≥ 3 |
| Hibernating | R ≤ 2 và 2 ≤ FM < 3 |
| Lost | R ≤ 2 và FM < 2 |
| Others | còn lại |

Lưu ý: ~97% khách Olist chỉ mua 1 lần, nên điểm F gần như không phân biệt được; đây là đặc điểm dữ liệu, sẽ nêu
trong insights report. Mart `mart_customer_rfm`, câu hỏi Q9.

## 5. Đánh giá

### Average review score

`AVG(review_score)` trên `fct_reviews` (1 review mới nhất / đơn, G5). Thang 1–5. **Luôn hiện số review.** Q5, Q10.

### Bad review rate

`safe_divide(COUNT(*) FILTER (WHERE review_score <= 2), COUNT(*))` trên `fct_reviews`. Q5, Q14.

## 6. Thanh toán

### Payment mix (Q6)

| | |
|---|---|
| Grain | 1 dòng / `price_bucket` × `payment_type` |
| `price_bucket` | Theo GMV của đơn (tổng `price + freight_value` các item), chia bằng var `price_buckets` (G7) |
| `orders` | `COUNT(DISTINCT order_id)` có ít nhất một lần thanh toán bằng `payment_type` đó |
| `payment_value` | `SUM(payment_value)` theo `payment_type` |
| `payment_share` | `safe_divide(payment_value, SUM(payment_value) OVER (PARTITION BY price_bucket))` |
| `avg_installments` | `AVG(payment_installments)` chỉ trên dòng `payment_type = 'credit_card'` (các loại khác luôn = 1) |
| `installments_dist` | Số đơn theo nhóm kỳ trả góp `1`, `2–3`, `4–6`, `7–10`, `> 10` (chỉ thẻ tín dụng) |
| Bộ lọc | Đơn hợp lệ; `not_defined` giữ lại, hiển thị "Không xác định" (G6) |
| Đơn vị | BRL, %, kỳ |
| Model nguồn | `fct_payments` join `fct_orders` (trạng thái) và `fct_order_items` (GMV đơn) |
| Mart | `mart_payment_mix` |
| Ghi chú | Một đơn trả bằng nhiều phương thức được đếm ở mỗi phương thức, nên tổng `orders` theo `payment_type` có thể > tổng số đơn; tỷ trọng tính theo `payment_value` để cộng đủ 100%. |

## 7. Người bán

### Seller scorecard (Q10)

1 dòng / người bán, chỉ xếp hạng người bán có `orders >= var('min_orders_seller')` (mặc định 30):

| Cột | Định nghĩa |
|---|---|
| `gmv` | GMV các item của người bán |
| `orders` | Số đơn hợp lệ có ít nhất 1 item của người bán |
| `avg_review_score`, `review_count` | Trên các đơn của người bán |
| `late_rate` | 1 − on-time rate trên các đơn đã giao của người bán |
| `is_ranked` | `orders >= min_orders_seller` |

## 8. Địa lý

### Same-state rate (Q13)

`safe_divide(số đơn hợp lệ mà mọi item có seller_state = customer_state, số đơn hợp lệ)` – quyết định G11.
Nguồn `fct_order_items` + `dim_seller` + `dim_customer`, mart `mart_geo_sales`.

---

## Phụ lục: macro và biến dbt

| Tên | Loại | Giá trị / định nghĩa |
|---|---|---|
| `safe_divide(a, b)` | macro | `CASE WHEN b = 0 OR b IS NULL THEN NULL ELSE a::numeric / b END` |
| `min_orders_seller` | var | 30 |
| `min_reviews_product` | var | 10 |
| `review_keyword` | var | (truyền lúc chạy cho Q14) |
| `price_buckets` | var | `[50, 100, 200, 500]` (G7) |
