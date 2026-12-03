# Bài thực hành trực tuyến B03 (ORWA)

![Tests](https://github.com/khoibut/orwa-b03-assignment/actions/workflows/test.yml/badge.svg)

## 1. Cấu trúc bài nộp

- `orders.csv` - Dữ liệu đơn hàng đầu vào (50 dòng dữ liệu)
- `process_orders.py` - Script làm sạch, loại trùng, quy đổi tiền tệ và tổng hợp cho Bài 1
- `clean.csv` - Danh sách đơn hợp lệ (`order_id,customer_id,revenue_vnd`)
- `excluded.csv` - Danh sách dòng bị loại (`row,order_id,reason`)
- `summary.json` - Tổng số đơn hợp lệ, tổng doanh thu và doanh thu theo từng khách hàng
- `v1.py` - Chương trình CLI tính thanh toán phiên bản v1 (Bài 2)
- `v2.py` - Chương trình CLI tính thanh toán phiên bản v2 có thêm `eligible` (Bài 3)
- `test_b03.py` - Bộ kiểm thử tự động (`unittest`) cho cả 3 bài
- `sample_v1.json`, `sample_v2.json` - Dữ liệu mẫu

---

## 2. Hướng dẫn chạy

Yêu cầu Python 3.8+ (chỉ dùng thư viện chuẩn; trên macOS/Linux có thể thay `python` bằng `python3`). `test_b03.py` tự dùng `sys.executable` nên chạy được với cả `python` và `python3`.

```bash
# Bài 1: Tạo clean.csv, excluded.csv, summary.json
python process_orders.py

# Bài 2 & Bài 3: Đọc từ file hoặc stdin
python v1.py sample_v1.json
python v2.py sample_v2.json
python v1.py < sample_v1.json
python v2.py < sample_v2.json

# Kiểm thử tự động
python -m unittest -v test_b03.py
```

---

## 3. Bài 1: Kiểm tra `report.txt` và phân tích

### Kết quả sau khi làm sạch (`summary.json`)
- Tổng số dòng dữ liệu: `50` (`20` hợp lệ + `30` bị loại)
- Số đơn hợp lệ (`valid_orders`): `20` (giữ nguyên đơn `O030` có `amount = 0`)
- Tổng doanh thu đúng (`revenue_vnd`): `9,738,900` VND (báo cáo nháp ghi `21,770,146` VND)
- Khách hàng doanh thu cao nhất: `C02` (`2,470,000` VND)
- Doanh thu theo khách hàng:
  `C01`: `1,060,000` | `C02`: `2,470,000` | `C03`: `1,110,000` | `C04`: `480,000` | `C05`: `1,170,000` | `C06`: `1,830,000` | `C07`: `1,618,900` (VND)

### Sai sót trong `report.txt`
Báo cáo nháp cộng thẳng cột `amount` của cả 50 dòng (`21,770,146` VND), dẫn đến 5 lỗi:
1. Tính cả đơn chưa hoàn tất (`STATUS`, 22 dòng): Cộng cả đơn `PENDING`, `CANCELLED`, `REFUNDED`.
2. Tính trùng đơn (`DUPLICATE`, 5 dòng): Lặp ở các dòng `17` (`O030`), `29` (`O006`), `31` (`O002`), `40` (`O012`), `51` (`O001`). Riêng dòng `40` (`O012`) vừa trùng vừa thiếu tiền nhưng được gắn `DUPLICATE` theo thứ tự ưu tiên.
3. Tính cả số âm (`NEGATIVE_AMOUNT`, 1 dòng): Dòng `22` (`O018`, `-100` VND).
4. Không quy đổi tiền tệ (`CURRENCY`, 1 dòng + `USD` chưa nhân tỷ giá): Dòng `7` (`O006`, `23 USD`) bị cộng thô là `23` thay vì `23 * 24,300 = 558,900` VND; dòng `35` (`O024`, `200 EUR`) dùng tiền tệ không hỗ trợ.
5. Bỏ qua lỗi thiếu số tiền (`MISSING_AMOUNT`, 1 dòng): Dòng `27` (`O012`) trống `amount`, cần loại bỏ chứ không tự điền.

### Đối chiếu chênh lệch từng đồng (`21,770,146` -> `9,738,900` VND)
- Tổng thô trong `report.txt`: `21,770,146` VND
- Trừ `STATUS` (22 dòng): `-11,570,000` VND (`PENDING` `4,280,000` | `CANCELLED` `3,930,000` | `REFUNDED` `3,360,000`)
- Trừ `DUPLICATE` (5 dòng): `-1,020,023` VND
- Trừ `CURRENCY` (1 dòng `O024`, `200 EUR`): `-200` VND
- Bỏ `NEGATIVE_AMOUNT` (1 dòng `O018`, `-100` VND): `+100` VND
- Cộng chênh lệch quy đổi `USD` (`O006`, `23 USD` -> `558,900` VND): `+558,877` VND
- Kết quả sau đối chiếu: `9,738,900` VND (khớp `clean.csv` và tổng `revenue_by_customer`)

### Có xác định được lợi nhuận và cách phân bổ ngân sách không?
Không. Doanh thu cao nhất không đồng nghĩa với lợi nhuận cao nhất hay hiệu quả ngân sách ưu đãi cao nhất:
- Doanh thu gộp không phản ánh biên lợi nhuận hay chi phí vận hành/hoàn trả; ngay trong dữ liệu mẫu, `C02` dẫn đầu tổng doanh thu (`2,470,000` VND qua 4 đơn hợp lệ, AOV `617,500` VND) nhưng vẫn có đơn hủy và hoàn tiền, trong khi `C06` đạt `1,830,000` VND chỉ qua 2 đơn hợp lệ (AOV `915,000` VND).
- Nếu dồn hết ngân sách ưu đãi cho khách mua nhiều nhất hiện tại, rất dễ trợ giá cho những đơn họ vốn đã tự đặt, trong khi bỏ lỡ nhóm khách hàng còn nhiều dư địa tăng trưởng.

Dữ liệu cần bổ sung:
- Giá vốn (COGS) hoặc biên lợi nhuận theo sản phẩm / đơn hàng
- Chi phí giao hàng thực tế, phí thanh toán, chi phí khuyến mãi và chi phí hoàn/hủy đơn
- Tần suất đặt hàng, vòng đời khách hàng (LTV) và mức tăng trưởng đơn hàng khi có ưu đãi (uplift / A/B test)

### Cách đối chiếu kết quả
- Bảo toàn số dòng: `len(clean.csv) + len(excluded.csv) = 20 + 30 = 50` dòng dữ liệu.
- Khớp tổng doanh thu và bảng đối chiếu chênh lệch: tổng `revenue_vnd` trong `clean.csv` bằng tổng `revenue_by_customer` trong `summary.json` và khớp từng hạng mục loại trừ từ `21,770,146` về `9,738,900` VND.
- Kiểm tra trực tiếp các ca biên: `O030` (dòng 3 giữ `0` VND, dòng 17 `DUPLICATE`), `O006` (dòng 7 = `558,900` VND, dòng 29 `DUPLICATE`), `O012` (dòng 27 `MISSING_AMOUNT`, dòng 40 `DUPLICATE`), `O018` (dòng 22 `NEGATIVE_AMOUNT`), `O024` (dòng 35 `CURRENCY`).

---

## 4. Bài 2 (`v1.py`) & Bài 3 (`v2.py`)

### Kết quả chạy mẫu (`sample_v1.json` và `sample_v2.json`)
Cả `python v1.py sample_v1.json` và `python v2.py sample_v2.json` đều trả về:
```json
[
  {
    "id": "S1",
    "automatic_discount": 0,
    "voucher_discount": 0,
    "shipping": 30000,
    "total": 30000
  },
  {
    "id": "S2",
    "automatic_discount": 0,
    "voucher_discount": 0,
    "shipping": 30000,
    "total": 30000
  },
  {
    "id": "S3",
    "automatic_discount": 0,
    "voucher_discount": 0,
    "shipping": 30000,
    "total": 30001
  }
]
```

### Ví dụ minh họa đủ các quy tắc (`v1.py` và `v2.py`)
Do `sample_v1.json` và `sample_v2.json` chỉ có `subtotal = 0` và `1`, bảng dưới đây ghi nhận kết quả chạy thực tế cho từng mốc giảm giá, mức giảm tối đa 15%, miễn phí giao hàng, `eligible` và `INVALID_INPUT`:

| Trường hợp | Đầu vào chính | `automatic_discount` | `voucher_discount` | `shipping` | `total` / `error` |
| --- | --- | ---: | ---: | ---: | --- |
| `R1` (`v1`) | `subtotal=500,000`, `shipping=30,000`, `voucher=false` | `55,000` | `0` | `30,000` | `475,000` |
| `R2` (`v1`) | `subtotal=800,000`, `shipping=20,000`, `voucher=false` | `80,000` | `0` | `20,000` | `740,000` |
| `R3` (`v1`) | `subtotal=695,000`, `shipping=25,000`, `voucher=true` | `76,450` | `27,800` | `25,000` | `615,750` |
| `R4` (`v1`) | `subtotal=990,000`, `shipping=25,000`, `voucher=true` | `80,000` | `68,500` | `0` | `841,500` |
| `R5` (`v2`) | `subtotal=1,200,000`, `eligible=700,000`, `shipping=40,000`, `voucher=true` | `77,000` | `28,000` | `0` | `1,095,000` |
| `R6` (`v1`) | `subtotal=true`, `shipping=0`, `voucher=false` | `-` | `-` | `-` | `error: INVALID_INPUT` |

### Kết quả test (`python -m unittest -v test_b03.py`)
```text
test_randomized_invariants_and_decimal_crosscheck (test_b03.TestInvariants.test_randomized_invariants_and_decimal_crosscheck) ... ok
test_part1_outputs_and_reconciliation (test_b03.TestPart1Orders.test_part1_outputs_and_reconciliation) ... ok
test_process_orders_direct_and_priority_rules (test_b03.TestPart1Orders.test_process_orders_direct_and_priority_rules) ... ok
test_v1_invalid_inputs_and_batch_isolation (test_b03.TestPart2V1.test_v1_invalid_inputs_and_batch_isolation) ... ok
test_v1_pricing_boundaries (test_b03.TestPart2V1.test_v1_pricing_boundaries) ... ok
test_v1_sample_cli_file_and_stdin (test_b03.TestPart2V1.test_v1_sample_cli_file_and_stdin) ... ok
test_v2_cli_batch_isolation (test_b03.TestPart3V2.test_v2_cli_batch_isolation) ... ok
test_v2_invalid_and_missing_eligible (test_b03.TestPart3V2.test_v2_invalid_and_missing_eligible) ... ok
test_v2_matches_v1_when_eligible_equals_subtotal (test_b03.TestPart3V2.test_v2_matches_v1_when_eligible_equals_subtotal) ... ok
test_v2_partial_eligible_rules (test_b03.TestPart3V2.test_v2_partial_eligible_rules) ... ok
test_v2_sample_cli (test_b03.TestPart3V2.test_v2_sample_cli) ... ok

----------------------------------------------------------------------
Ran 11 tests in 0.517s

OK
```

### Thay đổi từ `v1` sang `v2`
- Kiểm tra đầu vào: `v2.py` yêu cầu thêm `eligible` là số nguyên hợp lệ (không nhận boolean, float, chuỗi, null) trong khoảng `[0, subtotal]`.
- Cơ sở tính ưu đãi: Ngưỡng và mức giảm tự động (`> 460,000`, `11%` tối đa `80,000`), điều kiện voucher (`>= 695,000`), và mức giảm tối đa `15%` đều dùng `eligible` thay cho `subtotal`.
- Giữ nguyên logic cũ: Điều kiện miễn phí giao hàng (`subtotal >= 990,000`) và công thức `total` vẫn tính trên `subtotal` đầy đủ; mình đã kiểm thử để chắc chắn khi `eligible = subtotal` thì `v2` cho kết quả giống hệt `v1`.

---

## 5. Giả định, thiết kế & cách sử dụng AI

### Giả định và thiết kế
- Dùng phép chia nguyên (`// 100`) thay vì nhân số thực để tránh sai số làm tròn của `float`.
- Trong Python, `bool` kế thừa từ `int` nên `is_strict_int` phải loại trừ rõ `isinstance(value, bool)`.
- `id` bắt buộc là chuỗi không rỗng; các trường dư trong JSON được bỏ qua; khi một phần tử lỗi thì trả `INVALID_INPUT` riêng cho phần tử đó chứ không dừng cả mảng.
- Ở Bài 1, `seen_order_ids` ghi nhận `order_id` ngay lần gặp đầu tiên để các dòng trùng lặp về sau luôn bị loại với lý do `DUPLICATE` đúng theo thứ tự ưu tiên.
- `process_orders.py`, `v1.py` và `v2.py` đều đọc file bằng `utf-8-sig` (tránh lỗi BOM khi mở/xuất file từ Excel trên Windows); `process_orders.py` cũng nhận thêm đường dẫn CSV tùy chọn qua tham số dòng lệnh.
- `v1.py` và `v2.py` được giữ độc lập hoàn toàn (không import module dùng chung) để hệ thống chấm có thể copy từng file riêng lẻ và chạy mà không bị lỗi thiếu file.

### Giới hạn
- `process_orders.py` dùng tỷ giá cố định `1 USD = 24,300 VND` và khử trùng lặp trên file CSV; trong hệ thống thực tế cần tra tỷ giá theo ngày đặt hàng và ràng buộc unique ở lớp database.
- `v1.py` và `v2.py` đọc cả mảng JSON vào RAM (`json.load`); nếu sau này xử lý file vài GB thì cần đổi sang đọc luồng (NDJSON / streaming parser).
- Theo yêu cầu đề bài, `id` được giả định là duy nhất trong một batch; nếu JSON sai cú pháp hoặc root không phải mảng thì chương trình báo lỗi parse thay vì trả `INVALID_INPUT` theo từng dòng.

### Sử dụng AI và kiểm tra
- Mình dùng AI để dựng code Python ban đầu, sinh thêm các ca kiểm thử biên và rà soát lại phần trình bày cho gọn. Toàn bộ phần thiết kế, chỉnh sửa và review code đều do mình trực tiếp kiểm tra lại trước khi chốt bản cuối cùng.
- Sau đó mình tự đối chiếu lại các chỗ AI dễ làm sót: chặn `bool` trong `is_strict_int`, kiểm tra dòng `40` (`O012`) phải ra `DUPLICATE` trước `MISSING_AMOUNT`, hỗ trợ `utf-8-sig` BOM, và sửa một lỗi tính nhẩm ở ca biên `subtotal=460,001` khi viết test.
- Mình chạy kiểm chứng lại toàn bộ bằng `orders.csv`, `sample_v1.json`, `sample_v2.json`, đối chiếu 500 ca ngẫu nhiên bằng `Decimal` độc lập trong `test_b03.py` (`11/11` tests đạt) và kiểm tra bảng đối chiếu từng đồng từ `21,770,146` về `9,738,900` VND.
