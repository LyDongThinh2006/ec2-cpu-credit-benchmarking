# BÁO CÁO CUỐI KỲ — ĐIỆN TOÁN ĐÁM MÂY
## Benchmarking EC2 Instance Families: Burstable (t3) and Fixed (m5, c5) – the CPU Credit Mechanism

- Sinh viên: Lý Đông Thịnh (24110337)
- GVHD: Huỳnh Xuân Phụng
- Đề tài: 695 — Networking & Compute
- Học kỳ 1, đợt 2, năm học 2026–2027
- Trạng thái: đã hoàn thành kiểm thử kỹ thuật và cleanup trong phạm vi đề tài; đã lưu minh chứng và End Lab.

## Tóm tắt
Đề tài tìm hiểu sự khác nhau giữa instance burstable và instance có hiệu năng CPU không phụ thuộc CPU Credit, thông qua bốn cấu hình EC2 cùng 2 vCPU: T3 Standard, T3 Unlimited, M5 Large và C5 Large. Workload gồm stress-ng tải thấp, sysbench và stress-ng tải cao; AWS Systems Manager dùng để chạy lệnh từ xa, CloudWatch dùng để theo dõi CPU và credit theo bucket 5 phút. Dữ liệu chạy tuần 2 là cơ sở khảo sát; 8 lượt mới ngày 26/12/2026 (2 lượt mỗi case) dùng để tổng hợp và đánh giá độ biến động. Kết quả tải cao cho thấy T3 Standard đạt throughput thấp hơn rõ rệt khi credit hạn chế, T3 Unlimited duy trì throughput gần M5 nhưng phát sinh surplus credit, C5 cao nhất trong phạm vi thí nghiệm. Báo cáo phân biệt số đo thực và mô hình ước tính chi phí, đưa ra khuyến nghị theo workload và nêu rõ giới hạn.

## 1. Đặt vấn đề và mục tiêu
Việc lựa chọn EC2 chỉ dựa trên số vCPU hoặc giá theo giờ có thể không phù hợp với đặc điểm tải. Instance T3 có cơ chế CPU Credit để tăng hiệu năng CPU trong giai đoạn ngắn; Standard và Unlimited khác nhau khi số credit tích lũy không đủ đáp ứng workload. Mục tiêu:
- Tìm hiểu baseline, tích lũy/tiêu thụ credit, chế độ Standard và Unlimited.
- Xây dựng bài đo CPU có cùng kịch bản, số worker và thời gian trên bốn trường hợp.
- Thu thập log, CPUUtilization, CPUCreditBalance, CPUCreditUsage, surplus (nếu áp dụng); đối chiếu và phân tích.
- So sánh throughput và độ biến động qua hai lượt mới mỗi trường hợp, ước tính phí surplus quan sát và đề xuất cách chọn EC2.
- Giới hạn tài nguyên trong Learner Lab, giám sát quyền truy cập, lưu minh chứng và dọn tài nguyên do đề tài tạo.

Không đánh giá toàn diện RAM, I/O, network, SLA ứng dụng web hoặc mọi thế hệ EC2. Các kết luận chỉ áp dụng cho cấu hình và workload đã đo.

## 2. Cơ sở lý thuyết
EC2 cung cấp tài nguyên tính toán ảo hóa. T3 là burstable general-purpose; t3.medium có 2 vCPU và baseline 20% mỗi vCPU. Một CPU credit tương đương một vCPU sử dụng 100% trong một phút. Với 2 vCPU, mức tích lũy baseline tương ứng 24 credit/giờ. Khi tải thấp hơn baseline, credit có thể tăng; khi vượt baseline, credit giảm.
- Standard: có thể burst khi còn credit, nhưng khi không đủ credit, CPU được điều tiết về baseline theo cơ chế AWS; không được suy ra CPU tức thời luôn đúng 20% từ bucket 5 phút.
- Unlimited: có thể dùng surplus credit để tiếp tục burst khi hết credit tích lũy. Surplus chưa được bù có thể bị tính phí, trong đó Stop/Terminate là một điều kiện tính phí. CPUSurplusCreditBalance là số surplus đang dùng chưa bù; CPUSurplusCreditsCharged là số credit đã được tính phí.
- M5 và C5 không dùng CPU Credit. M5 tổng quát, C5 thiên về CPU. Không nên đồng nhất việc không dùng credit với hiệu năng vật lý tuyệt đối không thay đổi.

CloudWatch: CPUUtilization dùng Average; CPUCreditBalance dùng Average; CPUCreditUsage và CPUSurplusCreditsCharged dùng Sum cho các bucket 5 phút. Điểm thiếu được giữ là thiếu, không gán 0. M5/C5 không có credit metric nên ghi N/A.

## 3. Môi trường và phương pháp
### 3.1. Cấu hình
| Case | Instance type | vCPU | RAM | Chế độ |
|---|---|---:|---:|---|
| T3 Standard | t3.medium | 2 | 4 GiB | Standard |
| T3 Unlimited | t3.medium | 2 | 4 GiB | Unlimited |
| M5 Large | m5.large | 2 | 8 GiB | Không dùng credit |
| C5 Large | c5.large | 2 | 4 GiB | Không dùng credit |

Region us-east-1, AZ us-east-1a, Ubuntu 24.04.5 LTS, sysbench 1.0.20, stress-ng 0.17.06. AMI và vùng giống nhau trong lần kiểm tra trước benchmark bổ sung. Sử dụng SSM AWS-RunShellScript và IAM Instance Profile LabInstanceProfile; IMDSv2 required; Security Group dự án không có inbound rules tại thời điểm kiểm tra tuần 3, tag Project=EC2-Benchmarking và Owner=24110337. EBS 4 volume gp3, 12 GiB/volume, tổng 48 GiB theo audit tuần 3. Máy có thể có public IPv4 khi chạy; không suy từ ảnh máy Stopped rằng lúc chạy không có public IPv4.

### 3.2. Luồng triển khai
1. CloudShell/CLI gọi EC2 để kiểm tra cấu hình, trạng thái và credit mode; chờ status checks và SSM Online.
2. SSM Run Command thực thi cùng script trên từng instance. Bài đo gồm 5 phút stress-ng tải thấp (10%), 1 phút sysbench và 10 phút stress-ng tải cao (100%), 2 worker/thread. Mỗi lệnh kéo dài 16 phút; ghi UTC, Command ID và mã phản hồi.
3. Sau Success, dừng EC2, thu CloudWatch theo cửa sổ có bucket trước/sau khi có dữ liệu, lưu CSV và JSON gốc.
4. Tái tạo kết quả từ log và CSV trên máy local; kiểm tra số lượt, Command ID, tính nhất quán, không dùng fixture như dữ liệu AWS.
5. Phân tích theo từng round, tính trung bình và độ chênh tương đối. Bài đo tuần 2 không trộn vào trung bình hai lượt mới.

Luồng dữ liệu: CloudShell → EC2/SSM Run Command → workload sysbench/stress-ng → SSM log; CloudWatch → metrics 5 phút → CSV/JSON; Python local → bảng, biểu đồ → báo cáo & demo offline.

### 3.3. Lịch sử thí nghiệm
Tuần 2: khảo sát bốn case một lần, lấy log và CloudWatch. Tuần 3 trong khung: phân tích dữ liệu tuần 2 và audit AWS tại commit 5da9942. Sau hạn nộp tuần 3, ngày 26/12 chạy bổ sung hai lượt mới cho mỗi case, commit 7c4ccb8 lúc 20:31:55 +07. Thầy đã đối chiếu số liệu CSV và duyệt tuần 3; không đổi mốc lịch sử.
- Round 1: gián đoạn runner CloudShell sau workload; sinh viên dừng các instance còn Running, đăng ký lại từng Command ID thật thành công, kiểm tra Stopped. Không có độ trễ stop chính xác cho các lần ghi nhận thủ công.
- Round 2: runner nohup; mỗi case Success và yêu cầu stop trong khoảng 6–8 giây sau kết thúc workload; 4/4 Stopped theo log.
Cả 8 lệnh khác nhau có Success, response code 0; dữ liệu phân tích 41 dòng chỉ số, 82 tệp nguồn. Không cần chạy thêm chỉ để trình diễn.

## 4. Kết quả thực nghiệm
### 4.1. Sysbench (events/s)
| Case | Lượt 1 | Lượt 2 | Trung bình | Biến động |
|---|---:|---:|---:|---:|
| T3 Standard | 644,46 | 635,83 | 640,14 | 1,35% |
| T3 Unlimited | 644,11 | 644,60 | 644,36 | 0,08% |
| M5 Large | 642,59 | 642,95 | 642,77 | 0,06% |
| C5 Large | 705,03 | 704,77 | 704,90 | 0,04% |

Sysbench chạy ngắn trong 1 phút, hai cấu hình T3 và M5 có kết quả khá gần nhau; C5 có trung bình cao nhất. Bài ngắn không chứng minh được khả năng duy trì throughput khi credit cạn.

### 4.2. Stress-ng tải cao (bogo ops/s)
| Case | Lượt 1 | Lượt 2 | Trung bình | Biến động |
|---|---:|---:|---:|---:|
| T3 Standard | 576,29 | 673,11 | 624,70 | 15,50% |
| T3 Unlimited | 1.699,18 | 1.703,22 | 1.701,20 | 0,24% |
| M5 Large | 1.692,74 | 1.727,82 | 1.710,28 | 2,05% |
| C5 Large | 1.863,78 | 1.863,59 | 1.863,68 | 0,01% |

Trung bình = (lượt 1 + lượt 2)/2. Độ biến động tương đối = (max − min)/trung bình × 100%. Đây là khoảng chênh tương đối hai lượt, không phải CV/độ lệch chuẩn.

![Thông lượng hai lượt](../evidence/week-03/rebenchmark/comparison/01-repeat-throughput.png)

T3 Standard thấp hơn T3 Unlimited khoảng 63,28% trong bài tải cao. Độ biến động của Standard cao nhất (15,50%); Unlimited gần M5 và C5 có throughput cao nhất, biến động thấp nhất (0,01%) trong hai lượt. Các kết quả phù hợp cơ chế credit, nhưng không cô lập hoàn toàn ảnh hưởng credit và không suy rộng sang workload khác hoặc các instance khác.

### 4.3. CPUUtilization và CPU Credit
| Case | CPU max L1 | CPU max L2 | Credit đầu/cuối L1 | Credit đầu/cuối L2 |
|---|---:|---:|---|---|
| T3 Standard | 54,76% | 39,93% | 1,2513 / 1,6704 | 4,1572 / 0,0459 |
| T3 Unlimited | 99,92% | 100,00% | 0,9775 / 0 | 1,2830 / 0 |
| M5 Large | 99,97% | 99,55% | N/A | N/A |
| C5 Large | 99,96% | 99,95% | N/A | N/A |

![CPUUtilization](../evidence/week-03/rebenchmark/comparison/04-cpu-utilization.png)
![CPUCreditBalance](../evidence/week-03/rebenchmark/comparison/02-credit-balance.png)
![CPUCreditUsage](../evidence/week-03/rebenchmark/comparison/03-credit-usage.png)

CPU max là giá trị cao nhất của các bucket CPU Average giao bài đo, không phải peak tức thì. Credit đầu/cuối là mẫu quan sát ở biên cửa sổ truy vấn; Lượt 2 không có bucket trước benchmark trọn vẹn. Credit cuối của Standard ở lượt 1 có thể tăng trở lại do idle sau bài đo và dừng chậm. Hai lượt không có cùng credit ban đầu. CloudWatch và throughput cho thấy Standard chịu hạn chế khi thiếu credit, trong khi Unlimited tiếp tục đạt mức CPU gần 100% ở một số bucket.

### 4.4. Chi phí
CPUSurplusCreditsCharged của T3 Unlimited lần lượt là 11,1937 và 15,3993 credit. Tính trên CSV đầy đủ trước làm tròn, tổng 26,5931 credit. Với mức tham khảo 0,05 USD/vCPU-giờ:
Phí surplus quan sát ước tính = 26,5931 / 60 × 0,05 ≈ 0,02216 USD.
Không cộng CPUCreditUsage như một khoản phí riêng. Đây không phải tổng hóa đơn, không gồm compute, EBS, IPv4 hoặc thuế. Ảnh Console Home ngày 26/12 cho thấy chi phí tài khoản tháng là 1,14 USD, không phải chi phí riêng bài đo.

Mô hình minh họa theo tải CPU duy trì: giá tham khảo T3 0,0416 USD/giờ, M5 0,096, C5 0,085; nếu T3 Unlimited hết credit và tải trung bình là u (0–1), giá mô hình = 0,0416 + 2 × max(0, u − 0,2) × 0,05. Với các giả định đó, mức bằng C5 khoảng 63,4% và M5 khoảng 74,4%. Không dùng những ngưỡng này như quy tắc tối ưu chung vì giá/hiệu năng thực tế và tải biến động khác nhau. Xem demo offline để minh họa.

### 4.5. Khả năng lặp và hạn chế
Chỉ hai lượt mới mỗi case, không đủ kiểm định thống kê; CPU model M5 đổi Xeon Platinum 8175M sang 8259CL, credit đầu khác nhau; Round 1 có dừng chậm; dữ liệu CloudWatch lấy theo bucket 5 phút. M5 có RAM 8 GiB nhưng chưa benchmark RAM, do đó không đưa ra kết luận hiệu năng RAM. C5 có kết quả CPU tốt nhất trong phạm vi bài đo này, không khẳng định luôn nhanh nhất. Không so sánh trực tiếp events/s và bogo ops/s.

## 5. Rà soát và vận hành
### 5.1. Khả năng tái tạo và demo
Code tuần 2 xuất và dựng biểu đồ; phân tích tuần 3 đối chiếu log/JSON/CSV, lọc bucket và tính chi phí; runner bổ sung tuần 3 kiểm tra account/scope, ghi command ID, log và stop. Các bộ kiểm thử kiểm tra trường hợp thiếu dữ liệu, sai ID, tamper, lỗi gửi lệnh, không dừng instance ngoài đề tài.
Demo mới trong week-04/demo.html mở bằng trình duyệt, trình bày dữ liệu thực (8 lượt) và mô hình giả định tách riêng; không cần truy cập AWS. Nguồn số liệu được ghi hash nhằm hỗ trợ đối chiếu, không phải chứng nhận độc lập.
Kết quả chạy lại tại repo trên MacBook ngày 01/01/2027 (GMT+7): 75/75 unit test Python (6 tuần 2, 7 tuần 3, 11 rebenchmark, 17 tuần 4 và 34 recovery), 13/13 assertions JavaScript/DOM giả lập; xác minh 3 CSV và 3 PNG nhúng demo đạt. Ba PNG trong repo khác byte ZIP nguồn nhưng khớp commit 7c4ccb8. Demo được mở trên máy và có ảnh minh chứng; chưa kiểm thử tự động layout trình duyệt thực.

Kiểm tra offline tại repo thực đạt toàn bộ 75 test Python, 13 assertions JS, đối chiếu dữ liệu và 37 ảnh. Xem [kết quả kiểm tra](review.md) và [demo](demo.html).

### 5.2. Tái triển khai hạ tầng theo cấu hình
Module recovery dùng AWS CLI + Python lưu các tham số thực tế của bốn máy gốc khi Stopped (AMI, subnet, AZ, credits, IAM, IMDSv2, EBS và SG), kiểm tra quyền bằng DryRun, tạo mới theo tag RecoveryRun nếu được yêu cầu, kiểm tra SSM và Stop. Adapter tái sử dụng workload, kiểm tra hash source, đọc ID mới và lưu dữ liệu theo run-id riêng. Không duy trì snapshot/AMI riêng hoặc EC2 chỉ để phòng trường hợp bổ sung. Môi trường có thể tái cấu hình nếu tài khoản/quyền/AMI/subnet vẫn khả dụng; không đảm bảo CPU model, số dư credit, package version hay kết quả số liệu giống nhau.
Export config thật trước Terminate, lưu backup trên MacBook, validate offline khớp SHA-256; 5 kiểm tra quyền DryRun đạt. Plan trước dọn bị chặn đúng vì tài nguyên gốc còn tồn tại; plan sau dọn PLAN_READY, launchable_now=true (4 EC2, 8 vCPU, 48 GiB EBS dự kiến). Chưa deploy recovery hoặc benchmark mới trên AWS; DryRun và plan không đảm bảo launch thật, capacity hay SSM readiness.

### 5.3. Kiểm tra tài nguyên và dọn AWS
Lịch sử tuần 3: 4 EC2 Stopped sau benchmark, 48 GiB EBS; SG không có inbound, IMDSv2 required, IAM LabInstanceProfile. Stop khác Terminate: Stop không xóa EBS. Terminate không thể hoàn tác; các volume DeleteOnTermination được xóa theo cấu hình.
Tuần 4 kiểm kê trước dọn đúng account/region và ID/tag; sao lưu dữ liệu; Terminate các instance dự án nếu còn và không cần lại; kiểm tra volume, SG, EIP/snapshot, S3/dashboard; chỉ xóa tài nguyên xác minh của đề tài, không xóa IAM/VPC lab. Kiểm tra sau dọn với script chỉ đọc; ghi AccessDenied hoặc mismatch nếu có.
Kiểm kê trước: 01/01/2027 01:24:48 GMT+7; kiểm kê sau: 01/01/2027 01:48:28 GMT+7. Region us-east-1, đúng account lab.

4 EC2 gốc đã Terminated, 4 EBS gp3 (tổng 48 GiB) và SG của đề tài không còn (NotFound). Không thấy Elastic IP/snapshot có hai tag của đề tài; truy vấn S3 và CloudWatch dashboard trong phiên lab trả về danh sách rỗng. Audit after: KNOWN_EC2_SCOPE_CLEAR_MANUAL_REVIEW_PENDING; kết luận chỉ trong phạm vi EC2 đã biết, không chứng minh toàn bộ tài khoản hay mọi region sạch.

Ảnh Cost and usage ghi 2,03 USD lũy kế tháng, dự báo 2,05 USD (chi phí toàn tài khoản, không phải hóa đơn riêng đề tài). Learner Lab hiển thị Used 2 USD of 50 USD (làm tròn), AWS chấm đỏ và 00:00 sau End Lab.

Xem [audit, recovery và ảnh trước/sau](../evidence/week-04/README.md).

## 6. Kết luận và khuyến nghị
| Đặc điểm workload | Lựa chọn cân nhắc |
|---|---|
| Ít CPU, burst ngắn có thời gian nghỉ | T3 Standard: theo dõi credit, không kỳ vọng CPU cao liên tục khi thiếu credit |
| Tải biến động nhưng cần burst cao hơn baseline khi thiếu credit | T3 Unlimited: theo dõi surplus, đối chiếu phí thực tế |
| Ứng dụng tổng quát và cần RAM nhiều hơn | M5: không phụ thuộc credit, 8 GiB RAM; lợi thế RAM là cấu hình, chưa được đo |
| Tải CPU-bound kéo dài | C5: cao nhất và ổn định nhất trong hai lượt đo này; cân nhắc giá, RAM, loại CPU |

Đề tài đã chứng minh được các khác biệt quan sát giữa Standard, Unlimited và M5/C5 trên workload CPU ngắn, có log và số liệu tái lập. Có thể mở rộng bằng nhiều lần lặp, kiểm soát credit đầu, dùng cùng CPU model nếu khả thi, đo workload ứng dụng/tài nguyên khác và đối chiếu billing. Không phát sinh thêm benchmark trong tuần cuối nếu chỉ cần bảo vệ kết quả.

## 7. Mã nguồn, minh chứng, tài liệu tham khảo
- Repository: https://github.com/LyDongThinh2006/ec2-cpu-credit-benchmarking
- Tuần 2: https://github.com/LyDongThinh2006/ec2-cpu-credit-benchmarking/commit/ad3caf0560efe5adacbcee75a4cc773fdbf951e0
- Tuần 3 trong khung: https://github.com/LyDongThinh2006/ec2-cpu-credit-benchmarking/commit/5da99426dcfcbd0162f819dd8b853b8545269558
- Tuần 3 bổ sung: https://github.com/LyDongThinh2006/ec2-cpu-credit-benchmarking/commit/7c4ccb8e8614769042bc809983961c9758dff0b0
- [per-run.csv](../evidence/week-03/rebenchmark/comparison/per-run.csv), [variability.csv](../evidence/week-03/rebenchmark/comparison/variability.csv), [aligned-cloudwatch.csv](../evidence/week-03/rebenchmark/comparison/aligned-cloudwatch.csv).
- [Kết quả tuần 3 bổ sung](../week-03/rebenchmark/RESULTS.md), [audit tuần 3](../evidence/week-03/aws-audit/audit.json), [README minh chứng tuần 4](../evidence/week-04/README.md).
- AWS: [Unlimited mode concepts](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-performance-instances-unlimited-mode-concepts.html); [Monitor CPU credits](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-performance-instances-monitoring-cpu-credits.html); [Terminate instances](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/terminating-instances.html); [Stop/start and costs](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/how-ec2-instance-stop-start-works.html).
- [Minh chứng tuần 4](../evidence/week-04/README.md). Mã commit chứa báo cáo này được lấy từ Git sau push và nộp trên hệ thống; không ghi hash tự tham chiếu vào file.
