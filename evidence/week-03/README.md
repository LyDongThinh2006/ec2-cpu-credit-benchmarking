# Minh chứng tuần 3

## Phân tích dữ liệu thực tế

Dữ liệu gốc: [evidence/week-02](../week-02/README.md). Các bảng/biểu đồ tạo bằng script tuần 3, không phải ảnh tự dựng thay cho AWS Console.

- [Bảng so sánh benchmark](analysis/comparison.csv)
- [Dữ liệu thời gian tương đối](analysis/aligned-cloudwatch.csv)
- [CPUUtilization bốn case](analysis/01-cpu-comparison.png)
- [CPUCreditBalance và CPUCreditUsage của hai T3](analysis/02-t3-credit-comparison.png)
- [Surplus balance T3 Unlimited](analysis/03-t3-unlimited-surplus.png)
- [Throughput sysbench và stress-ng](analysis/04-benchmark-throughput.png)
- [Kịch bản giá giả định](analysis/cost-scenarios-estimate.csv)
- [SHA-256 các file nguồn](analysis/source-sha256.txt)
- [Kiểm tra tính đúng và giới hạn](analysis/verification.md)
- [Đối chiếu CPUSurplusCreditsCharged tuần 2 và lần truy vấn tuần 3](analysis/surplus-charged-followup.csv)
- [Phân tích và khuyến nghị](../../week-03/analysis.md)

## Minh chứng AWS tuần 3

- [Audit JSON sau bổ sung tag](aws-audit/audit.json), [audit summary](aws-audit/audit-summary.txt), [audit JSON trước bổ sung tag](aws-audit/audit-before-tags.json), [summary trước bổ sung tag](aws-audit/audit-summary-before-tags.txt), [ghi nhận và việc cần xử lý](aws-audit/notes.md): kết quả thật ngày 25/12/2026 (giờ Việt Nam).
- [Danh sách ảnh và SHA-256](screenshots/screenshot-index.csv): 19 ảnh gốc định dạng WebP, chỉ đổi tên. Không chỉnh nội dung.

| File | Nội dung |
|---|---|
| [00](screenshots/00-local-analysis-and-tests.webp) | Chạy script local, 7/7 test OK |
| [01](screenshots/01-console-cost-before.webp) | Chi phí tháng hiển thị trên AWS Console đầu phiên |
| [02](screenshots/02-ec2-states.webp) | Trạng thái EC2 |
| [03](screenshots/03-account-region-time.webp) | Account, region, UTC |
| [04](screenshots/04-audit-results.webp), [04b](screenshots/04b-audit-after-tags.webp) | Audit CloudShell trước và sau bổ sung tag |
| [05a](screenshots/05a-iam.webp), [05b](screenshots/05b-tags.webp) | IAM, IMDSv2, tags instance |
| [06](screenshots/06-sg-inbound.webp), [07](screenshots/07-sg-outbound.webp) | Inbound, outbound của SG |
| [08](screenshots/08-ebs-volumes.webp), [08b](screenshots/08b-ebs-tags.webp) | 4 gp3 volume, 48 GiB; xác nhận đã bổ sung đủ Project/Owner |
| [09](screenshots/09-s3-no-buckets.webp) | Không có general purpose S3 bucket |
| [10](screenshots/10-cloudwatch-credit-balance.webp), [11](screenshots/11-cloudwatch-credit-usage.webp), [12](screenshots/12-cloudwatch-cpu.webp) | CloudWatch Console, lịch sử benchmark |
| [13](screenshots/13-ssm-history.webp) | 4 lệnh SSM Success |
| [14](screenshots/14-console-cost-after.webp) | Chi phí tháng hiển thị cuối phiên |
| [15](screenshots/15-final-ec2-state.webp) | 4 EC2 Stopped |

Ảnh chi phí Console Home không phải ảnh ngân sách Learner Lab. Audit sau bổ sung tag lúc 01:38:06 ngày 25/12/2026 (giờ Việt Nam) đã xác nhận cả 4 volume có đủ tag. Chưa có xác nhận End Lab trong các minh chứng đã gửi.
