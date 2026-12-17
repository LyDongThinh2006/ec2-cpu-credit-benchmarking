# Kết quả benchmark tuần 2

Sinh viên: Lý Đông Thịnh – MSSV 24110337.

## Môi trường và cách đo

Thực hiện trên AWS Learner Lab tại us-east-1. Cả 4 lần chạy dùng Ubuntu 24.04.5 LTS, x86_64, 2 vCPU, sysbench 1.0.20 và stress-ng 0.17.06. SSM Run Command thực hiện cùng 3 giai đoạn:

1. stress-ng: 2 CPU worker, phương thức sqrt, tải mục tiêu 10% trong 300 giây.
2. sysbench CPU: 2 threads, prime 20000, trong 60 giây.
3. stress-ng: 2 CPU worker, phương thức sqrt, tải mục tiêu 100% trong 600 giây.

Mỗi case chạy một lần. Mức tải trong stress-ng là mục tiêu, CPU sử dụng thực tế được xem qua CloudWatch. Dữ liệu nguồn: [evidence tuần 2](../evidence/week-02/README.md).

## Bảng kết quả

| Instance / chế độ | Sysbench (events/s) | Độ trễ TB (ms) | Stress-ng tải cao (bogo ops/s) | CPU TB (%)* | CPU cao nhất (%) |
|---|---:|---:|---:|---:|---:|
| t3.medium Standard | 645,27 | 3,10 | 658,98 | 25,40 | 51,46 |
| t3.medium Unlimited | 644,90 | 3,10 | 1.703,76 | 58,48 | 99,99 |
| m5.large | 642,20 | 3,11 | 1.697,50 | 58,36 | 99,96 |
| c5.large | 748,47 | 2,67 | 1.936,82 | 72,01 | 99,94 |

\* CPU TB = trung bình các bucket CPUUtilization Average 5 phút giao với khoảng thời gian benchmark, không phải trung bình chính xác của các giây chạy tải cao. Bogo ops/s lấy theo cột real time từ log stress-ng, không so sánh trực tiếp với đơn vị events/s của sysbench.

![So sánh hiệu năng](../evidence/week-02/derived/benchmark-throughput.png)

![CPUUtilization từng instance](../evidence/week-02/derived/cpu-utilization.png)

## CPU Credit

| Chỉ số | T3 Standard | T3 Unlimited |
|---|---:|---:|
| CPUCreditBalance – mẫu đầu | 1,19 | 1,35 |
| CPUCreditBalance – mẫu cao nhất | 4,08 | 2,31 |
| CPUCreditBalance – mẫu cuối | 0,0125 | 0 |
| CPUSurplusCreditBalance – mẫu cuối | Không áp dụng | 10,48 |

![CPUCreditBalance](../evidence/week-02/derived/t3-credit-balance.png)

![CPUCreditUsage](../evidence/week-02/derived/t3-credit-usage.png)

![Surplus credit của T3 Unlimited](../evidence/week-02/derived/t3-unlimited-surplus.png)

## Nhận xét ban đầu

- T3 Standard có kết quả gần T3 Unlimited trong bài sysbench 60 giây. Khi chạy tải cao, Standard giảm xuống còn 658,98 bogo ops/s, thấp hơn khoảng 61,3% so với Unlimited. CPUCreditBalance gần 0 từ bucket 19:00 UTC; CPUUtilization giảm ở giai đoạn tải cao.
- Unlimited hết credit ở các bucket 19:50 và 19:55 UTC nhưng vẫn duy trì tải cao; CPUUtilization đạt gần 100% tại 19:50. Surplus balance tăng đến 10,48 credit nên cần theo dõi khả năng phát sinh phí.
- M5 và C5 không dùng cơ chế CPU Credit. C5 đạt kết quả cao nhất trong bài đo này; events/s cao hơn M5 khoảng 16,5%.
- Đây là kết quả của một máy mỗi loại và một lượt đo ngắn, chưa đủ để kết luận cho mọi phần cứng, mọi workload hoặc chi phí dài hạn. Các CPU model ghi nhận trong log không hoàn toàn giống nhau. Mức tải và số credit ban đầu cũng cần được cân nhắc khi so sánh.

## Hướng chọn instance sơ bộ

- T3 Standard: tác vụ nhẹ, tải CPU tăng không thường xuyên; hạn chế chạy tải cao kéo dài.
- T3 Unlimited: tải CPU tăng đột biến cần duy trì hiệu năng, nhưng phải theo dõi surplus credit và chi phí.
- M5: tác vụ tổng quát, tải thường xuyên và cần tài nguyên ổn định.
- C5: tác vụ tính toán nặng CPU. Cần kiểm tra yêu cầu RAM và giá thực tế trước khi quyết định.

## Trạng thái tài nguyên

Ảnh cuối phiên xác nhận cả 4 instance Stopped. Chưa có minh chứng ngân sách cuối phiên trong bộ ảnh này; CPUSurplusCreditsCharged bằng 0 tại các mẫu đã xuất không đồng nghĩa với không phát sinh phí sau lúc Stop. Chi phí cần được kiểm tra lại trong Learner Lab trước khi tổng kết.
