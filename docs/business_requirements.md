# ShopLens – Business Requirements

> **Trạng thái: chốt v1 (2026-12-16).** Từ nay mọi ý tưởng mới ghi vào mục [Phần mở rộng](#8-phần-mở-rộng-sau-v10),
> không sửa Q1–Q15 hay metric policies nếu chưa tăng phiên bản (v1.1, v2…).
>
> Tài liệu liên quan: [`metric_definitions.md`](metric_definitions.md) (công thức chi tiết từng KPI).

**Tài liệu này để làm gì?** Đây là bản "hợp đồng" giữa người làm dữ liệu và người dùng nghiệp vụ.
Nó trả lời: ai dùng, họ cần biết điều gì (Q1–Q15), mỗi con số được tính thế nào, và cái gì **không** làm.
Mọi model dbt về sau phải truy được ngược về ít nhất một câu hỏi Q ở đây; model nào không phục vụ câu hỏi nào
thì không cần tồn tại.

---

## 1. Document Control

| Mục | Nội dung |
|---|---|
| Business domain | Thương mại điện tử dạng marketplace (nhiều người bán) |
| Business owner | Phòng Commercial & Operations của sàn |
| Primary users | CEO/Head of Commercial, Category Manager, Operations/Logistics Lead, CRM/Marketing, Seller Success |
| Source | Database OLTP `shop` (PostgreSQL trên Neon), 9 bảng Olist |
| Grain chính | Một dòng = một sản phẩm trong một đơn (`order_id` + `order_item_id`) |
| Kích thước | 99.441 đơn, 112.650 order items, 103.886 thanh toán, 99.224 review, 32.951 sản phẩm, 3.095 người bán *(đếm từ CSV gốc ở M2, 2026-12-18; sau replay: 86.617 đơn đã phát hành, 12.824 đơn trong hàng đợi)* |
| Đơn vị tiền | BRL (Real Brazil), không quy đổi |
| Delivery style | Dashboard định kỳ, scorecard, phân khúc khách hàng, phân tích ad-hoc |
| Tần suất cập nhật | Hằng ngày (pipeline chạy mỗi sáng trên GitHub Actions) |
| Phiên bản | v1 – chốt 2026-12-16 |

## 2. Bối cảnh và mục tiêu

Ban lãnh đạo thấy doanh số tăng nhưng điểm đánh giá giảm và chưa biết nguyên nhân nằm ở **danh mục**,
**người bán** hay **khâu giao hàng**. Dữ liệu có giao dịch, thanh toán, giao hàng và đánh giá, nhưng **không có**
giá vốn, chi phí marketing hay lượt truy cập, nên dự án không tính lợi nhuận và không tính conversion rate từ traffic.

**Mục tiêu**

1. Một nguồn số liệu thống nhất cho GMV, số đơn, AOV theo ngày / tháng / danh mục / vùng.
2. Đo hiệu quả giao hàng (đúng hạn, số ngày giao) và mối liên hệ với điểm đánh giá.
3. Phân khúc khách hàng (RFM), đo tỷ lệ mua lại và cohort retention.
4. Scorecard người bán để đội Seller Success ưu tiên hỗ trợ.
5. Pipeline tự chạy hằng ngày, có test và cảnh báo khi dữ liệu trễ hoặc sai.

**Trong phạm vi:** replay dữ liệu, ingestion incremental, dbt (staging → marts), snapshot trạng thái đơn,
15 câu hỏi Q1–Q15, 3 dashboard, dbt Docs.

**Ngoài phạm vi:** lợi nhuận/margin, attribution marketing, dự báo bằng ML, phân tích văn bản nâng cao
(chỉ tìm từ khóa).

## 3. Stakeholders và nhu cầu

| Người dùng | Họ cần quyết định gì | Câu hỏi chính | Dashboard |
|---|---|---|---|
| CEO / Head of Commercial | Tăng trưởng có bền không, tập trung vào đâu | Q1, Q2, Q13 | Executive Sales Overview |
| Category Manager | Danh mục / sản phẩm nào kéo doanh số hay kéo điểm review xuống | Q2, Q12, Q14 | Executive Sales Overview |
| Operations / Logistics Lead | Vùng nào giao chậm, phí ship có hợp lý không | Q3, Q4, Q5, Q11, Q15 | Operations & Delivery |
| CRM / Marketing | Nhóm khách nào cần giữ chân, khách có quay lại không | Q7, Q8, Q9 | Customer & Seller |
| Seller Success | Người bán nào cần hỗ trợ trước | Q10 | Customer & Seller |
| Finance | Khách trả tiền bằng cách nào | Q6 | Executive Sales Overview |

## 4. Stakeholder Questions (Q1–Q15)

| ID | Câu hỏi | Kỹ thuật SQL | Mart nguồn |
|---|---|---|---|
| Q1 | GMV, số đơn, AOV theo tháng và tăng trưởng MoM / YoY | Gộp theo thời gian, `LAG` | `mart_sales_monthly` |
| Q2 | Top 10 danh mục theo GMV và tỷ trọng | `RANK`, tỷ lệ trên tổng | `mart_category_performance` |
| Q3 | Phễu trạng thái đơn và tỷ lệ hủy theo tháng | Đếm có điều kiện (`FILTER`) | `mart_order_funnel` |
| Q4 | Tỷ lệ giao đúng hạn và số ngày giao theo bang | Hiệu ngày, `PERCENTILE_CONT` | `mart_delivery_performance` |
| Q5 | Đơn giao trễ có điểm review thấp hơn không | So sánh nhóm, kèm cỡ mẫu | `mart_review_insights` |
| Q6 | Cơ cấu phương thức thanh toán và số kỳ trả góp theo khoảng giá | `CASE` chia nhóm | `mart_payment_mix` |
| Q7 | Tỷ lệ khách mua lại | Đếm theo `customer_unique_id` | `mart_customer_rfm` |
| Q8 | Cohort retention theo tháng mua đầu tiên | Cohort, ma trận tháng | `mart_cohort_retention` |
| Q9 | Phân khúc RFM (Champions, Loyal, At Risk, Lost…) | `NTILE(5)` | `mart_customer_rfm` |
| Q10 | Scorecard người bán: GMV, đơn, điểm review, tỷ lệ trễ | Ngưỡng đơn tối thiểu là tham số | `mart_seller_scorecard` |
| Q11 | Tỷ lệ phí vận chuyển trên giá theo bang và danh mục | Tỷ lệ, `safe_divide` | `mart_delivery_performance` |
| Q12 | Top 3 sản phẩm mỗi danh mục, có quy tắc hòa | `ROW_NUMBER` + tie-breaker | `mart_category_performance` |
| Q13 | GMV theo bang; tỷ lệ đơn mà người bán và khách cùng bang | Join địa lý | `mart_geo_sales` |
| Q14 | Tìm review chứa từ khóa (tham số lúc chạy); tỷ lệ review xấu theo danh mục | `ILIKE`, dbt var | `analyses/q14_review_keyword.sql` + `mart_review_insights` |
| Q15 | Heatmap đặt hàng theo thứ trong tuần × giờ | `EXTRACT(dow / hour)` | `mart_sales_monthly` (bảng phụ `mart_order_heatmap`) |

### Ma trận truy vết Q → mart → dashboard

Dùng lại ở M8 (`exposures.yml`) và M10 (kiểm tra không câu hỏi nào bị bỏ trống).

| ID | Mart | Dashboard | Biểu đồ dự kiến |
|---|---|---|---|
| Q1 | `mart_sales_monthly` | Executive Sales Overview | KPI tiles + đường GMV theo tháng, cột MoM % |
| Q2 | `mart_category_performance` | Executive Sales Overview | Bar ngang top 10 danh mục, nhãn tỷ trọng |
| Q3 | `mart_order_funnel` | Operations & Delivery | Phễu trạng thái + đường cancel rate theo tháng |
| Q4 | `mart_delivery_performance` | Operations & Delivery | Bảng/bản đồ on-time rate & lead time P50/P90 theo bang |
| Q5 | `mart_review_insights` | Operations & Delivery | Cột so sánh điểm review: đúng hạn vs trễ (kèm n) |
| Q6 | `mart_payment_mix` | Executive Sales Overview | Stacked bar phương thức thanh toán theo khoảng giá |
| Q7 | `mart_customer_rfm` | Customer & Seller | KPI tile repeat purchase rate |
| Q8 | `mart_cohort_retention` | Customer & Seller | Heatmap cohort × tháng thứ n |
| Q9 | `mart_customer_rfm` | Customer & Seller | Bar số khách & GMV theo phân khúc RFM |
| Q10 | `mart_seller_scorecard` | Customer & Seller | Bảng scorecard, lọc theo ngưỡng đơn |
| Q11 | `mart_delivery_performance` | Operations & Delivery | Heatmap freight ratio bang × danh mục |
| Q12 | `mart_category_performance` | Executive Sales Overview | Bảng top 3 sản phẩm mỗi danh mục |
| Q13 | `mart_geo_sales` | Executive Sales Overview | Bản đồ GMV theo bang + KPI % cùng bang |
| Q14 | `mart_review_insights` (+ analysis) | Operations & Delivery | Bar bad review rate theo danh mục (kèm n) |
| Q15 | `mart_order_heatmap` | Operations & Delivery | Heatmap thứ × giờ |

## 5. Metric policies (quy tắc chung)

1. Tiền tệ BRL, **làm tròn 2 chữ số chỉ ở tầng hiển thị**; trong warehouse giữ nguyên `NUMERIC`.
2. Thời gian theo giờ địa phương của nguồn (America/Sao_Paulo), **không đổi múi giờ**.
3. Khách hàng luôn đếm bằng `customer_unique_id`, không dùng `customer_id` (mỗi đơn sinh một `customer_id` mới).
4. Doanh số được ghi nhận theo **ngày đặt hàng** (`order_purchase_timestamp`).
5. Đơn **hợp lệ** = mọi trạng thái trừ `canceled` và `unavailable`. GMV, số đơn, AOV, RFM, cohort, repeat rate
   đều chỉ tính đơn hợp lệ.
6. Khi xếp hạng theo điểm review, luôn hiện số review; ngưỡng tối thiểu là var trong `dbt_project.yml`:
   `min_orders_seller = 30`, `min_reviews_product = 10`.
7. Tăng trưởng của kỳ đầu tiên (không có kỳ trước) trả về `NULL`, không phải 0.
8. Q5 chỉ mô tả **mối liên hệ** giữa giao trễ và điểm review, không kết luận nhân quả.
9. Đơn nhiều người bán: GMV chia theo order item, nên tổng GMV theo người bán = tổng GMV toàn sàn.
10. Phép chia luôn dùng macro `safe_divide` (mẫu số 0 → `NULL`).
11. Tháng hiện tại (chưa hết tháng) được gắn cờ `is_partial_month = true` để dashboard không so sánh nhầm.

## 6. Giả định đã chốt v1

Những điểm kế hoạch để ngỏ, nay chốt như sau (có thể xem lại ở v2):

| # | Vấn đề | Quyết định v1 | Lý do |
|---|---|---|---|
| G1 | Đơn `unavailable` có tính vào cancel rate không? | **Không.** Cancel rate chỉ đếm `canceled`. `unavailable` báo riêng thành *unavailable rate* trong `mart_order_funnel`. | Hủy do khách/sàn khác bản chất với hết hàng; gộp lại sẽ che mất vấn đề tồn kho. |
| G2 | Đơn `created`, `processing`, `invoiced` (chưa giao) có tính GMV không? | **Có**, vì là đơn hợp lệ đã đặt. | GMV đo giá trị đặt hàng, không phải giá trị đã giao. |
| G3 | "Đúng hạn" so theo giờ hay theo ngày? | **Theo ngày**: `delivered_customer_date::date <= estimated_delivery_date::date`. | Ngày dự kiến trong Olist không có giờ thật (luôn 00:00). |
| G4 | Lead time tính từ mốc nào? | Từ `order_purchase_timestamp` tới `order_delivered_customer_date`, đơn vị ngày (số thực, 1 chữ số thập phân). | Góc nhìn của khách: từ lúc bấm mua tới lúc nhận. |
| G5 | Một đơn có nhiều review, hoặc một `review_id` gắn nhiều đơn? | `fct_reviews` giữ **1 review mới nhất cho mỗi đơn** (theo `review_answer_timestamp`, rồi `review_creation_date`). | Q5 / Q10 / Q14 phân tích ở mức đơn; tránh đếm trùng. |
| G6 | Payment `not_defined` | Giữ lại, hiện thành nhóm "Không xác định" trong Q6; không loại. | Chỉ vài dòng; loại đi làm lệch đối soát tiền. |
| G7 | Khoảng giá cho Q6 | Theo GMV của đơn: `< 50`, `50–100`, `100–200`, `200–500`, `≥ 500` BRL. | Chia gần đều số đơn trên dữ liệu Olist; xem lại ở M8. |
| G8 | Ngày tham chiếu cho Recency (RFM) | Ngày chạy pipeline (= ngày dữ liệu mới nhất sau replay). | Dữ liệu được replay tới "hôm qua", nên hôm nay là mốc tự nhiên. |
| G9 | RFM tính trên khoảng thời gian nào? | Toàn bộ lịch sử đơn hợp lệ. | Dữ liệu chỉ ~2 năm, cắt 12 tháng sẽ quá ít khách mua lại. |
| G10 | Top 3 sản phẩm hòa nhau (Q12) | Thứ tự: GMV giảm dần → số đơn giảm dần → `product_id` tăng dần. | Kết quả ổn định, chạy lại không đổi. |
| G11 | Đơn có người bán và khách cùng bang (Q13) | Tính ở mức order item, rồi một đơn được coi "cùng bang" nếu **mọi** item cùng bang với khách. | Đơn nhiều người bán ít; quy tắc chặt dễ giải thích. |
| G12 | Danh mục null hoặc không có bản dịch | Gán `unknown`. | Không mất GMV khi gộp theo danh mục. |

## 7. Yêu cầu dữ liệu và chất lượng (tóm tắt)

Chi tiết ở kế hoạch A4 và A8; sẽ hiện thực ở M5 (staging tests) và M9 (data quality).

- Khóa chính unique + not_null ở source, staging, fact; khóa ghép dùng `dbt_utils.unique_combination_of_columns`.
- `relationships` cho mọi FK: order item → order, product, seller; order → customer.
- `accepted_values`: `order_status` (8 trạng thái), `payment_type`, `review_score` 1–5.
- Không có `price`, `freight_value`, `payment_value` âm.
- Singular tests: ngày giao ≥ ngày mua; đơn `delivered` phải có ngày giao; tổng thanh toán khớp tổng order items
  trong sai số 1% (warn).
- Freshness `raw_shop.orders`: warn sau 26 giờ, error sau 48 giờ.

## 8. Phần mở rộng (sau v1.0)

Ý tưởng mới ghi vào đây, **không** đưa vào v1:

- Dự báo GMV theo tuần.
- Phân tích basket (sản phẩm hay mua cùng nhau).
- Semantic layer bằng dbt metrics / MetricFlow.
- Elementary để theo dõi chất lượng dữ liệu theo thời gian; cảnh báo qua Slack/email.
