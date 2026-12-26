# Minh chứng bổ sung tuần 3 – chạy lại benchmark

Sinh viên: Lý Đông Thịnh – MSSV 24110337. Ngày thực nghiệm 26/12/2026, us-east-1. Yêu cầu GVHD: 2 lượt mới mỗi trường hợp, tổng 8 lệnh SSM, phân tích độ biến động trước khi khuyến nghị.

**Trạng thái: đã thực hiện 8/8 benchmark thành công và thu thập dữ liệu 8/8.** Dữ liệu tuần 2 và phân tích ban đầu tại [analysis](../analysis/) giữ nguyên; chỉ hai lượt mới được tính vào kết quả lặp bên dưới. Xem [phân tích và khuyến nghị cập nhật](../../../week-03/rebenchmark/RESULTS.md) và [hướng dẫn tái lập](../../../week-03/rebenchmark/README.md).

## Dữ liệu và các bước kiểm tra

- [Round 1](round-01/): [benchmark-summary.csv](round-01/benchmark-summary.csv), logs/, cloudwatch/, attempts/.
- [Round 2](round-02/): [benchmark-summary.csv](round-02/benchmark-summary.csv), logs/, cloudwatch/, attempts/, [runner.log](round-02/runner.log).
- [Preflight](preflight/): kiểm tra trước khi chạy, đúng 4 máy có 2 vCPU, mode CPU Credit, LabInstanceProfile, IMDSv2 bắt buộc, SG không inbound và tổng 48 GiB EBS.
- [Danh mục ảnh gốc](screenshots/README.md): 35 ảnh được giữ nguyên nội dung, gồm 8 ảnh SSM riêng, trạng thái EC2, CloudWatch, ngân sách, kết thúc phiên và kiểm thử Mac.

| Case | Command ID Round 1 | Command ID Round 2 |
|---|---|---|
| t3-standard | 31e77a03-5b9c-42c2-b1e5-d26677450a72 | 7bf0c4a5-f821-4f15-8b28-71e4173f77f8 |
| t3-unlimited | 3734f3bc-4411-4cd9-a86a-65d17033ad4c | 75006ea0-67fd-4793-a7b0-b1a1be613158 |
| m5-large | 4f45d3bf-c9f0-4648-b0f9-7c21be23d070 | 2ef5b2a5-b10c-4858-92a1-d7ae29aadb29 |
| c5-large | d60c5796-fed6-4e9b-a38d-273a1398ab33 | 7956d18a-0061-4207-ac56-a383266ca397 |

Cả 8 command có SSM Success, ResponseCode 0 và BENCHMARK_STATUS=success, thời lượng 960 giây. Round 1 bị gián đoạn runner sau khi các workload đã hoàn tất; lúc 11:51:56 UTC C5 đã Stopped và 3 máy còn Running. Sau khi sinh viên dừng máy còn lại, dùng register-manual để xác minh 4 command SSM thật và ghi lại trạng thái Stopped. Không có thời điểm yêu cầu stop đầy đủ, đáng tin cậy cho cả round, nên trường độ trễ stop để trống trong bảng phân tích. Giữ nguyên các attempt chưa hoàn tất. Round 2 runner tự động yêu cầu stop trong 6–8 giây sau khi benchmark kết thúc, xác nhận cả 4 Stopped lúc 12:29:33 UTC. Hai lượt đều thu thập lại CloudWatch thành công lúc 12:43 UTC.

## Kết quả phân tích

- [Kết quả từng lượt](comparison/per-run.csv), [độ biến động](comparison/variability.csv), [CloudWatch căn thời gian](comparison/aligned-cloudwatch.csv), [SHA-256 file nguồn](comparison/source-sha256.txt).
- [Bản kết quả tự sinh](comparison/findings.md) cùng các biểu đồ: [throughput](comparison/01-repeat-throughput.png), [credit balance](comparison/02-credit-balance.png), [credit usage](comparison/03-credit-usage.png), [CPU utilization](comparison/04-cpu-utilization.png).
- Sinh viên chạy trên Mac: 11 unit test OK; PASS 8 real runs, 41 metric rows, 82 source files. Kiểm chứng lại độc lập từ ZIP gốc cũng cho kết quả này. 41 dòng metric là các dòng timestamp theo từng lần đo, không phải 41 lượt benchmark hoặc 41 điểm cho mỗi metric.
- CSV/JSON/log/manifest trích xuất từ AWS được giữ nguyên; bảng và biểu đồ comparison được sinh lại bằng script, ảnh từ phiên thật. README được cập nhật sau khi có số liệu.

## Kết thúc phiên

Ảnh 28 thể hiện 4 EC2 Stopped; ảnh 30 cho thấy Learner Lab AWS đỏ, 00:00. Không có ảnh riêng hộp thoại End Lab (29). Chi phí Console Home tháng hiện tại $1.14 ở thời điểm ảnh chụp, dự báo cuối tháng $1.40; Learner Lab hiển thị $1.1/$50. Đây không phải hóa đơn riêng của 8 benchmark; EBS vẫn giữ cho tuần cuối.
