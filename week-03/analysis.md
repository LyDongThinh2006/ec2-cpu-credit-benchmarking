# Tuần 3 – Phân tích CPU Credit và so sánh EC2

Sinh viên: Lý Đông Thịnh – MSSV 24110337.

## 1. Dữ liệu và phương pháp

Sử dụng lại dữ liệu benchmark ngày 18/12/2026 (giờ Việt Nam) tại us-east-1, lưu trong [evidence/week-02](../evidence/week-02/README.md). Commit nguồn đã nộp tuần 2: [ad3caf0](https://github.com/LyDongThinh2006/ec2-cpu-credit-benchmarking/commit/ad3caf0560efe5adacbcee75a4cc773fdbf951e0).

Bốn trường hợp đều dùng Ubuntu 24.04.5 LTS, 2 vCPU, sysbench 1.0.20 và stress-ng 0.17.06. Mỗi lần đo gồm stress-ng 10% mục tiêu trong 5 phút, sysbench 1 phút, stress-ng 100% mục tiêu trong 10 phút. Mỗi case có một lượt đo.

Script [analyze_week3.py](scripts/analyze_week3.py) đối chiếu ID, trạng thái SSM, log, metadata, CSV và JSON CloudWatch gốc, sau đó xuất [bảng kết quả](../evidence/week-03/analysis/comparison.csv). Có 21 timestamp CloudWatch và 21 file nguồn đã được kiểm tra; [SHA-256](../evidence/week-03/analysis/source-sha256.txt) giúp đối chiếu dữ liệu. Không sửa dữ liệu tuần 2.

Biểu đồ dùng thời gian tương đối tính từ lúc bắt đầu benchmark từng máy. Các điểm CloudWatch là thống kê theo bucket 5 phút, không phải CPU tức thời; bucket có thể giao với nhiều giai đoạn. Nền xám là tải thấp (0–5 phút), vàng là sysbench (5–6 phút), xanh là tải cao (6–16 phút). Đường nối chỉ hỗ trợ đọc xu hướng. Điểm âm là bucket bắt đầu trước benchmark.

## 2. Kết quả hiệu năng

| Trường hợp | vCPU / RAM | Sysbench (events/s) | Latency TB (ms) | Stress-ng tải cao (bogo ops/s) | CPU TB (%) | CPU cao nhất (%) |
|---|---|---:|---:|---:|---:|---:|
| T3 Standard | 2 / 4 GiB | 645,27 | 3,10 | 658,98 | 25,40 | 51,46 |
| T3 Unlimited | 2 / 4 GiB | 644,90 | 3,10 | 1.703,76 | 58,48 | 99,99 |
| M5 Large | 2 / 8 GiB | 642,20 | 3,11 | 1.697,50 | 58,36 | 99,96 |
| C5 Large | 2 / 4 GiB | 748,47 | 2,67 | 1.936,82 | 72,01 | 99,94 |

CPU TB là trung bình số học của các bucket 5 phút giao với bài đo, không phải trung bình chính xác trong 16 phút hay riêng tải cao. Bogo ops/s lấy cột real time từ log stress-ng; không so trực tiếp về đơn vị với events/s.

![CPU bốn trường hợp](../evidence/week-03/analysis/01-cpu-comparison.png)

![So sánh throughput](../evidence/week-03/analysis/04-benchmark-throughput.png)

- Sysbench chạy ngắn nên T3 Standard và Unlimited cho kết quả gần bằng nhau.
- Khi stress-ng tải cao kéo dài, Standard thấp hơn Unlimited khoảng 61,3% về bogo ops/s. C5 có kết quả sysbench cao hơn M5 khoảng 16,5% và stress-ng cao hơn khoảng 14,1%.
- Kết quả của C5 tốt nhất trong bài đo CPU này, không có nghĩa C5 luôn nhanh nhất trong mọi ứng dụng. CPU model trên các máy khác nhau; M5 có RAM lớn hơn, nhưng bài đo này chưa kiểm tra RAM.

## 3. Phân tích cơ chế CPU Credit

t3.medium có 2 vCPU, baseline 20%, nhận 24 credit mỗi giờ. Một credit tương đương một vCPU hoạt động 100% trong một phút. Với mức dùng CPU 10% trên 2 vCPU trong một giờ, về lý thuyết dùng 12 credit, tích lũy ròng 12 credit nếu chưa đạt giới hạn. Khi cả 2 vCPU chạy ở 100% thì dùng 120 credit/giờ, vượt mức nhận 96 credit/giờ.

| Chỉ số (credit) | T3 Standard | T3 Unlimited |
|---|---:|---:|
| Mẫu đầu quan sát được | 1,19 | 1,35 |
| Mẫu lớn nhất | 4,08 | 2,31 |
| Mẫu cuối quan sát được | 0,0125 | 0 |
| Surplus balance cuối | Không áp dụng | 10,48 |
| Surplus charged – tổng các mẫu gốc được trả về | Không áp dụng | 0 |

![CPUCreditBalance và CPUCreditUsage](../evidence/week-03/analysis/02-t3-credit-comparison.png)

- Standard: từ bucket 19:00 UTC (17/12), balance giảm còn 0,0124 credit; CPUUtilization ở bucket này 26,77%, tiếp theo là 14,84%. Mức CPU giảm về quanh baseline khi không còn đủ credit để burst lâu.
- Unlimited: ở bucket 19:50 UTC, balance đã bằng 0 nhưng CPUUtilization vẫn đạt 99,99%. Đến mẫu cuối, surplus balance là 10,48 credit. Đây là credit dùng vượt mức có thể phải trả thêm nếu không bù bằng credit nhận được. Khi dừng máy, phần surplus chưa bù có thể bị tính phí.
- M5 và C5 không dùng cơ chế CPU Credit. Không vẽ đường CPUCreditBalance = 0 cho hai máy này, vì chỉ số không áp dụng.
- Mẫu CPUSurplusCreditsCharged bằng 0 trong dữ liệu gốc **không chứng minh chi phí thực tế bằng 0**. Tuần 3 truy vấn lại đúng T3 Unlimited và ghi nhận 14,443473516666666 credit bị tính phí tại bucket 19:55 UTC ngày 17/12; ba mẫu đầu bằng 0. Kết quả mới khác ở cùng bucket so với lần xuất tuần 2. Không thay đổi dữ liệu gốc, xem [đối chiếu CSV](../evidence/week-03/analysis/surplus-charged-followup.csv) và [giải thích kiểm chứng](../evidence/week-03/analysis/verification.md). Với giá tham khảo 0,05 USD/vCPU-giờ, riêng số credit này tương ứng khoảng 0,01204 USD, không phải hóa đơn.

![Surplus credit](../evidence/week-03/analysis/03-t3-unlimited-surplus.png)

## 4. Chi phí và lựa chọn theo workload

Dùng giá tham khảo để minh họa phép tính: T3 0,0416 USD/giờ; M5 0,096; C5 0,085; surplus T3 Linux 0,05 USD/vCPU-giờ. Các mức giá base là giả định so sánh, cần đối chiếu với AWS Pricing Calculator khi chốt báo cáo. Không phải hóa đơn Learner Lab. Giả định tải ổn định lâu dài, credit tích lũy đã hết, phần vượt baseline không được bù, không gồm EBS, IPv4, S3, thuế và các phí khác.

Phí surplus ước tính mỗi giờ = 2 × max(0, mức dùng CPU − 0,20) × 0,05.

| Mức CPU giả định | T3 Standard (USD/h) | T3 Unlimited (USD/h) | M5 (USD/h) | C5 (USD/h) |
|---|---:|---:|---:|---:|
| 10% | 0,0416 | 0,0416 | 0,096 | 0,085 |
| 20% | 0,0416 | 0,0416 | 0,096 | 0,085 |
| 40% | Không duy trì lâu* | 0,0616 | 0,096 | 0,085 |
| 70% | Không duy trì lâu* | 0,0916 | 0,096 | 0,085 |
| 100% | Không duy trì lâu* | 0,1216 | 0,096 | 0,085 |

\* Standard vẫn có giá base như trên nhưng không duy trì được mức tải vượt baseline sau khi cạn credit. Mô hình so giá theo giờ với mức CPU giả định, không khẳng định các máy hoàn thành cùng workload trong cùng thời gian. Theo giả định này, Unlimited có thể vượt giá C5 ở khoảng 63,4% CPU và M5 ở 74,4% CPU. Xem [CSV kịch bản chi phí](../evidence/week-03/analysis/cost-scenarios-estimate.csv).

| Workload ví dụ | Đề xuất | Lý do / điều kiện |
|---|---|---|
| Web test, API ít truy cập, môi trường dev | T3 Standard | Tải nhẹ phần lớn thời gian, burst ngắn; chấp nhận giảm hiệu năng nếu hết credit. |
| Web/API có đợt truy cập tăng bất ngờ | T3 Unlimited | Có thể tiếp tục burst; cần theo dõi surplus và chi phí. |
| Backend chạy thường xuyên, nhiều service, cần RAM | M5 Large | Hiệu năng CPU không phụ thuộc credit; 8 GiB RAM. |
| Xử lý ảnh, mã hóa, tính toán batch | C5 Large | Bài benchmark CPU cho throughput tốt; kiểm tra đủ RAM 4 GiB và đo workload thật. |

Không sử dụng benchmark CPU để kết luận trực tiếp về mạng, RAM, I/O, độ trễ ứng dụng hay toàn bộ workload thực tế. Cần đo nhiều lượt, quan sát nhiều tuần và tính chi phí theo lượng công việc hoàn thành nếu phát triển thành hệ thống rightsizing.

## 5. Tích hợp, bảo mật và giám sát

Luồng dữ liệu tích hợp: SSM Run Command → log sysbench/stress-ng → CloudWatch → CSV/JSON tuần 2 → script phân tích tuần 3 → bảng và biểu đồ. Dùng lại source tuần 2, không cần tạo thêm EC2 hoặc thuê hệ thống khác. Script [audit_aws.py](scripts/audit_aws.py) chỉ đọc cấu hình và metric lịch sử của 4 instance, không thay đổi tài nguyên. [Checklist AWS](aws-checklist.md) dùng để hoàn thiện minh chứng thật. Không phải triển khai IaC mới, vì tuần này tập trung vào tự động hóa phân tích và kiểm tra cấu hình.

**Kết quả kiểm tra tuần 3:** Audit ngày 25/12/2026 (giờ Việt Nam) xác nhận cả bốn instance Stopped, đúng mode T3, tags EC2/SG, LabInstanceProfile, IMDSv2 required, 0 inbound và 48 GiB gp3 (4 volume, 12 GiB/volume). Lần kiểm tra đầu thiếu tag trên EBS. Sau khi bổ sung bằng AWS CLI, audit lúc 01:38:06 cùng ngày và ảnh kiểm tra xác nhận cả 4 volume có đủ Project/Owner. Volume vẫn chưa mã hóa và ở trạng thái in-use. Không thấy general purpose S3 bucket. Ảnh AWS Console Home hiển thị Current month 0,89 USD và Forecasted month end 1,20 USD; đây không phải chi phí riêng đề tài. Xem [minh chứng kiểm tra](../evidence/week-03/aws-audit/notes.md). Chưa có xác nhận End Lab hoặc ảnh Learner Lab budget trong dữ liệu gửi.

## Tài liệu đối chiếu AWS

- [CPU credits và baseline](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-credits-baseline-concepts.html)
- [CloudWatch metrics của EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/viewing_metrics_with_cloudwatch.html)
- [T3](https://aws.amazon.com/ec2/instance-types/t3/), [M5](https://aws.amazon.com/ec2/instance-types/m5/), [C5](https://aws.amazon.com/ec2/instance-types/c5/)
- [On-Demand pricing và surplus CPU credits](https://aws.amazon.com/ec2/pricing/on-demand/)
- [AWS Pricing Calculator](https://calculator.aws/)
