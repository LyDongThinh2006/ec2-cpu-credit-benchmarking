# Kiểm tra tính đúng của kết quả tuần 3

## 1. Nguồn dữ liệu
- Nguồn benchmark: dữ liệu thực tuần 2 trong `evidence/week-02`, không phải dữ liệu mô phỏng. Bốn Command ID và Instance ID trong ảnh SSM/CloudWatch tuần 3 khớp với dữ liệu gốc.
- `week-03/scripts/analyze_week3.py` đọc benchmark-summary.csv, mỗi case đọc 1 CSV, 1 raw JSON, 1 metadata JSON, 1 log, 1 SSM JSON.
- Chạy lại kiểm tra 4 case, 21 hàng thời gian của các case, 21 file nguồn; tất cả SHA-256 trong source-sha256.txt khớp bản dữ liệu tuần 2 được dùng làm nguồn. Chạy lại 7 unit test: OK. Tái tạo 8 file kết quả ban đầu, byte-for-byte giống bản package đã chuẩn bị (trên môi trường kiểm tra). Ảnh terminal của sinh viên cho thấy script và 7 test cũng chạy thành công trên Mac; chưa đối chiếu byte của các file đầu ra trên Mac vì không có bản gửi riêng.

## 2. Cách kiểm tra số liệu hiệu năng
| Case | CPU TB các bucket giao bài đo | CPU max | Sysbench (events/s) | Stress-ng tải cao (bogo ops/s) |
|---|---:|---:|---:|---:|
| T3 Standard | 25,3988% | 51,4566% | 645,27 | 658,98 |
| T3 Unlimited | 58,4795% | 99,9890% | 644,90 | 1703,76 |
| M5 Large | 58,3600% | 99,9620% | 642,20 | 1697,50 |
| C5 Large | 72,0119% | 99,9373% | 748,47 | 1936,82 |

Ví dụ: T3 Standard có 4 bucket CPUUtilization Average giao thời gian chạy; (8,52784 + 51,45662 + 26,77373 + 14,83710)/4 = 25,3988%. Đây không phải trung bình chính xác theo từng giây hoặc riêng pha tải cao. T3 Standard giảm khoảng 61,32% bogo ops/s so với Unlimited; C5 có events/s cao hơn M5 khoảng 16,55%. Dùng giá trị trong log, không suy ra từ độ cao đồ thị.

CloudWatch Console dùng thời gian UTC thật (4 lượt chạy khác nhau). Biểu đồ offline dùng số phút tương đối từ lúc bắt đầu từng lượt, dựa vào log và timestamp bucket. Với T3 Standard bắt đầu 18:52:13 UTC, mẫu 19:00:00 nằm tại phút +7,7833. Dữ liệu giữa các điểm không được đo liên tục. Không biến ô trống của M5/C5 thành 0 credit.

## 3. Cập nhật thông tin phí surplus từ lượt audit thật

Dữ liệu CPUSurplusCreditsCharged tuần 2 lưu 0 tại cả bốn timestamp. Truy vấn lại bằng AWS CLI trong tuần 3 cho cùng instance T3 Unlimited, khoảng 17/12/2026 19:35–20:30 UTC, Sum, 300 giây, trả bốn điểm. Tại bucket bắt đầu 19:55:00 UTC, chỉ số mới là 14,443473516666666 credit, ba điểm trước đó bằng 0. Dữ liệu mới chứng minh có credit bị tính phí trong khoảng truy vấn. Giá trị cũ/mới khác nhau ở cùng bucket; có thể do số liệu được cập nhật sau lần xuất đầu tiên, không đủ bằng chứng xác định thời điểm ghi nhận hoặc nguyên nhân chính xác. Không sửa CSV/JSON gốc của tuần 2 và không bỏ số 0 lịch sử trong bảng so sánh dựa trên nguồn gốc. Xem [đối chiếu CSV](surplus-charged-followup.csv) và [audit.json](../aws-audit/audit.json).

Theo bảng giá AWS, T3 Unlimited Linux tính 0,05 USD/vCPU-giờ cho surplus credit bị tính phí. Một credit là 1 vCPU-phút: 14,443473516666666 / 60 × 0,05 ≈ 0,01204 USD. Đây chỉ là **ước tính khoản CPU surplus dựa trên metric**, chưa đối chiếu hóa đơn. CPUSurplusCreditBalance và CPUSurplusCreditsCharged là hai chỉ số khác nhau. Balance cuối 10,4801 trong dữ liệu tuần 2 không phải số credit bị tính phí thực tế.

Chi phí theo kịch bản trong cost-scenarios-estimate.csv là mô hình giả định, không phải giá đã thanh toán. AWS Console Home ghi Current month 0,89 USD (account-level), Forecasted month end 1,20 USD; không được cộng/trừ hai con số này để suy ra chi phí benchmark.

## 4. Kiểm tra lại cấu hình EBS

Đối chiếu hai file audit lúc 00:58:46 và 01:38:06 ngày 25/12/2026 (giờ Việt Nam): đủ bốn volume ID trùng nhau, mỗi volume gp3 12 GiB; từ không có tag sang đủ hai tag Project=EC2-Benchmarking, Owner=24110337. Trạng thái, dung lượng và mức mã hóa không thay đổi. Các trường EC2, security group và dữ liệu surplus credit giống nhau giữa hai lần audit. Xem [audit trước](../aws-audit/audit-before-tags.json), [audit sau](../aws-audit/audit.json), [ảnh xác nhận](../screenshots/08b-ebs-tags.webp).

## 5. Phạm vi kết luận

Kết quả phản ánh bốn lần benchmark ngắn, một lượt mỗi case. Phần số liệu đã được kiểm tra tính nhất quán với dữ liệu nguồn và ảnh thật; không chứng minh hiệu năng mọi workload. Snapshot audit mới không chứng minh toàn bộ account đạt mọi điều kiện hoặc chi phí đã chốt.

Nguồn AWS:
- https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/viewing_metrics_with_cloudwatch.html
- https://aws.amazon.com/ec2/pricing/on-demand/
