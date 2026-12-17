# Minh chứng thực nghiệm tuần 2

Sinh viên: Lý Đông Thịnh – MSSV 24110337.

Thực nghiệm trên AWS Learner Lab, region us-east-1, ngày 18/12/2026 theo giờ Việt Nam. Log và CSV sử dụng UTC (ngày 17/12/2026). Cả 4 lần chạy AWS Systems Manager đều Success, ResponseCode = 0.

## Dữ liệu và cách kiểm tra

- [benchmark-summary.csv](benchmark-summary.csv): tổng hợp kết quả sysbench và CloudWatch.
- [logs/](logs/): log thực và JSON kết quả SSM, chia theo 4 case/Command ID.
- [cloudwatch/](cloudwatch/): CSV, raw JSON và metadata của từng case.
- [screenshots/](screenshots/): 78 ảnh chụp thật, chia theo case; ảnh được đổi tên nhưng không sửa nội dung.
- [screenshot-index.csv](screenshot-index.csv): tên ảnh mới, tên gốc và SHA-256 để đối chiếu.
- [derived/](derived/): biểu đồ được vẽ từ CSV/log thật, không phải ảnh chụp AWS Console. Source vẽ ở [plot-results.py](../../week-02/scripts/plot-results.py).
- [Kết quả thực nghiệm](../../week-02/results.md): bảng so sánh, nhận xét và giới hạn của bài đo.

## Instance và Command ID

| Case | Instance ID | SSM Command ID | Benchmark (UTC, 17/12) |
|---|---|---|---|
| t3-standard | i-0c8e45e0a399bd9d7 | c6c99dc6-fc34-4820-aace-48897b13f269 | 18:52:13 – 19:08:14 |
| t3-unlimited | i-00a914733efd4537f | 0508a041-076f-450f-86d5-fbd997e7f36b | 19:42:08 – 19:58:08 |
| m5-large | i-00ec27e9ec66ca32b | 4729283a-631a-420a-b8b0-6ecb50e31046 | 20:19:21 – 20:35:21 |
| c5-large | i-0d2152d74892424b9 | d7be69e1-c354-4665-8f05-8573ad66224b | 20:50:06 – 21:06:07 |

## Ảnh minh chứng chính

| Nội dung | Ảnh chụp |
|---|---|
| Account, region, thời gian | [CloudShell](screenshots/general/02-account-region-utc.jpg) |
| T3 Standard – mode đã kiểm tra qua CLI | [Credit mode](screenshots/t3-standard/12-credit-mode-cli.jpg) |
| T3 Standard – SSM | [Success](screenshots/t3-standard/16-ssm-success.jpg) |
| T3 Unlimited – SSM | [Success](screenshots/t3-unlimited/32-ssm-success.jpg) |
| M5 – SSM | [Success](screenshots/m5-large/48-ssm-success.jpg) |
| C5 – SSM | [Success](screenshots/c5-large/63-ssm-success.jpg) |
| T3 Standard – CloudWatch | [CPUUtilization](screenshots/t3-standard/28-cloudwatch-cpu-utilization.jpg), [CPUCreditBalance](screenshots/t3-standard/29-cloudwatch-cpu-credit-balance.jpg), [CPUCreditUsage](screenshots/t3-standard/30-cloudwatch-cpu-credit-usage-sum.jpg) |
| T3 Unlimited – CloudWatch | [CPUUtilization](screenshots/t3-unlimited/45-cloudwatch-cpu-utilization.jpg), [CPUCreditBalance](screenshots/t3-unlimited/46-cloudwatch-cpu-credit-balance.jpg), [CPUCreditUsage](screenshots/t3-unlimited/47-cloudwatch-cpu-credit-usage-average.jpg) |
| M5 – CloudWatch | [CPUUtilization và surplus T3](screenshots/m5-large/62-cloudwatch-cpu-utilization-and-t3-surplus.jpg) |
| C5 – CloudWatch | [CPUUtilization](screenshots/c5-large/77-cloudwatch-cpu-utilization.jpg) |
| Dừng toàn bộ EC2 | [4 instance Stopped](screenshots/cleanup/78-all-instances-stopped.jpg) |

## Lưu ý khi đối chiếu

- Ảnh CPUCreditUsage của Unlimited đang chọn Average; CSV gốc sử dụng Sum với period 300 giây. Biểu đồ [CPUCreditUsage](derived/t3-credit-usage.png) được vẽ đúng từ cột Sum.
- Ảnh CloudWatch M5 hiển thị đồng thời CPUUtilization M5 và CPUSurplusCreditBalance T3 Unlimited. Biểu đồ [CPUUtilization](derived/cpu-utilization.png) tách riêng bốn trường hợp, và [surplus balance](derived/t3-unlimited-surplus.png) tách riêng dữ liệu surplus.
- Biểu đồ dẫn xuất chỉ nối các điểm có dữ liệu, không tạo thêm số liệu. Các điểm CloudWatch là bucket 5 phút; phần giao với bài đo có thể bao gồm thời gian trước/sau benchmark tại hai đầu.
- Một cặp log/SSM JSON của Unlimited từng bị lưu trùng trong thư mục Standard đã được loại khỏi thư mục sai; bản đúng trong Unlimited được giữ nguyên.
- Ảnh cuối phiên xác nhận 4 EC2 ở trạng thái Stopped; không dùng ảnh này để suy ra chi phí cuối cùng hoặc thời điểm dừng chính xác từng máy.
