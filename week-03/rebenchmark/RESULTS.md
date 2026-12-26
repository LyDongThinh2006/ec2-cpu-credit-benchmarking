# Tuần 3 – Kết quả bổ sung sau hai lượt đo mới

Sinh viên: Lý Đông Thịnh – MSSV 24110337.

## 1. Phạm vi và tính hợp lệ

Ngày 26/12/2026, thực hiện lại 4 case cũ mỗi case 2 lần bằng SSM và thu thập CloudWatch. Dùng cùng nội dung bài đo (5 phút stress-ng tải thấp, 1 phút sysbench, 10 phút stress-ng tải cao), 2 vCPU, Ubuntu 24.04.5 LTS, sysbench 1.0.20 và stress-ng 0.17.06. Cả 8 lần đều Success, response code 0; log xác nhận thời lượng 16 phút. Dữ liệu lần đo tuần 2 và phân tích ban đầu tuần 3 giữ nguyên để đối chiếu và không được tính vào trung bình 2 lần mới.

[Minh chứng và Command ID](../../evidence/week-03/rebenchmark/README.md) | [Dữ liệu từng lần](../../evidence/week-03/rebenchmark/comparison/per-run.csv) | [Bảng độ biến động](../../evidence/week-03/rebenchmark/comparison/variability.csv).

Round 1: runner bị gián đoạn sau khi workload kết thúc; 3 instance còn Running tại 11:51:56 UTC. Sinh viên đã dừng các máy còn lại và xác minh lại 4 Command ID thật bằng register-manual, status 4/4 Stopped. Không tính độ trễ dừng chính xác từ manifest đăng ký thủ công. Round 2: chạy runner với nohup, cả 4 lệnh Success rồi được yêu cầu stop trong 6–8 giây sau khi workload hoàn thành; 4/4 Stopped trước 12:29:34 UTC. Giữ cả attempt chưa hoàn thành ở Round 1 để không che giấu sự cố.

Kết quả kiểm thử 11/11, phân tích PASS: 8 real runs, 41 metric rows, 82 source files. Không sử dụng fixture làm minh chứng AWS.

## 2. Thông lượng và biến động

| Case | Sysbench lượt 1 (events/s) | Lượt 2 | TB | Biến động | Stress-ng cao lượt 1 (bogo ops/s) | Lượt 2 | TB | Biến động |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| T3 Standard | 644,46 | 635,83 | 640,14 | 1,35% | 576,29 | 673,11 | 624,70 | 15,50% |
| T3 Unlimited | 644,11 | 644,60 | 644,36 | 0,08% | 1.699,18 | 1.703,22 | 1.701,20 | 0,24% |
| M5 Large | 642,59 | 642,95 | 642,77 | 0,06% | 1.692,74 | 1.727,82 | 1.710,28 | 2,05% |
| C5 Large | 705,03 | 704,77 | 704,90 | 0,04% | 1.863,78 | 1.863,59 | 1.863,68 | 0,01% |

Biến động = (max - min) / trung bình × 100%. Là độ chênh tương đối giữa hai lượt, không phải độ lệch chuẩn hay kiểm định thống kê. Các giá trị làm tròn theo script. Hai benchmark có đơn vị khác nhau, không so trực tiếp events/s với bogo ops/s.

![Thông lượng hai lượt](../../evidence/week-03/rebenchmark/comparison/01-repeat-throughput.png)

- Sysbench chỉ chạy một phút: hai T3 có kết quả gần nhau. C5 có trung bình cao nhất.
- Ở stress-ng tải cao 10 phút, Standard đạt 624,70 bogo ops/s, thấp hơn Unlimited khoảng 63,28%; độ biến động 15,50%, lớn nhất trong 4 case. Có bằng chứng CPU Credit giảm và CPUUtilization thấp hơn các case còn lại ở cả hai lượt; kết quả phù hợp cơ chế giới hạn khi credit không đủ. Không coi đây là phép đo cô lập hoàn toàn tác động credit.
- Unlimited giữ throughput gần M5 và biến động thấp (0,24%). C5 đạt trung bình cao nhất và biến động thấp nhất trong hai lượt stress-ng (0,01%).
- M5 CPU model thay đổi từ Xeon Platinum 8175M sang 8259CL giữa hai lượt, dù các phiên bản công cụ không đổi. T3 và C5 giữ CPU model tương ứng giữa các lượt. Không quy mọi khác biệt cho instance family.

## 3. Cơ chế CPU Credit và phí surplus quan sát

| Case | CPU cao nhất L1 | CPU cao nhất L2 | Credit đầu quan sát L1 | Credit cuối quan sát L1 | Credit đầu quan sát L2 | Credit cuối quan sát L2 |
|---|---:|---:|---:|---:|---:|---:|
| T3 Standard | 54,76% | 39,93% | 1,2513 | 1,6704 | 4,1572 | 0,0459 |
| T3 Unlimited | 99,92% | 100,00% | 0,9775 | 0,0000 | 1,2830 | 0,0000 |
| M5 Large | 99,97% | 99,55% | N/A | N/A | N/A | N/A |
| C5 Large | 99,96% | 99,95% | N/A | N/A | N/A | N/A |

Credit đầu/cuối là mẫu đầu/cuối trong cửa sổ truy vấn CloudWatch, không phải giá trị chính xác lúc benchmark bắt đầu/kết thúc. Lượt 2 không có bucket credit trước benchmark trọn vẹn; lượt 1 có thể có thời gian idle sau workload do dừng chậm, nên credit cuối Standard có thể cao trở lại. Các bucket 5 phút giao bài đo có thể bao gồm nhiều phase; không suy diễn CPU tức thời hay điền metric thiếu bằng 0. Hai lượt không có credit ban đầu giống hệt nhau. M5/C5 không dùng CPU Credit.

![CPU utilization](../../evidence/week-03/rebenchmark/comparison/04-cpu-utilization.png)

![CPU credit balance](../../evidence/week-03/rebenchmark/comparison/02-credit-balance.png)

![CPU credit usage](../../evidence/week-03/rebenchmark/comparison/03-credit-usage.png)

T3 Unlimited có CPUSurplusCreditsCharged quan sát bằng 11,1937 credit (Round 1) và 15,3993 credit (Round 2), tổng 26,5931 credit trong hai cửa sổ riêng biệt. Với mức giá tham khảo đã dùng trong phân tích ban đầu 0,05 USD/vCPU-giờ, phí riêng số surplus đã quan sát ước tính là 26,5931 / 60 × 0,05 ≈ 0,02216 USD. Đây không phải hóa đơn, không gồm compute, EBS, IPv4 và các khoản khác. Không cộng credit sử dụng và credit bị tính phí như hai loại phí riêng.

[Ảnh CloudWatch CPUSurplusCreditsCharged](../../evidence/week-03/rebenchmark/screenshots/25-surplus-charged.webp) | [Ảnh Cost and usage](../../evidence/week-03/rebenchmark/screenshots/26-cost-before-end.webp).

## 4. Khuyến nghị cập nhật dựa trên số liệu

| Workload | Lựa chọn cân nhắc | Căn cứ và giới hạn |
|---|---|---|
| Ít CPU, tải ngắn/vừa, có thời gian nghỉ | T3 Standard | Burst trong phạm vi credit; không phù hợp khi cần CPU cao liên tục do throughput thấp nhất và biến động cao trong bài tải kéo dài. |
| Tải biến động, bắt buộc duy trì burst khi không đủ credit | T3 Unlimited | Throughput tải cao gần M5, nhưng đã quan sát credit bị tính phí ở cả hai lượt; cần theo dõi surplus và chi phí. |
| Workload tổng quát, cần nhiều RAM | M5 | CPU tải cao ổn định hơn Standard; có 8 GiB RAM. Chưa benchmark RAM/I/O nên lợi thế bộ nhớ là thông số cấu hình, không phải kết quả đo. |
| CPU-bound duy trì lâu | C5 | Thông lượng cao nhất và mức biến động thấp trong hai lượt đo, không cần cơ chế CPU Credit; cân nhắc đặc tính RAM, CPU model, giá và workload thực tế. |

Đây là đánh giá sơ bộ trên bài đo CPU ngắn, hai lượt mới mỗi case. Không đủ để suy rộng thống kê hay kết luận hiệu năng web, RAM, I/O, mạng; không khẳng định C5 luôn nhanh nhất. Khuyến nghị dựa trên các lượt lặp này được ưu tiên hơn nhận xét chỉ từ một lượt trong [phân tích ban đầu](../analysis.md).

## 5. Kế hoạch tiếp theo

Không cần thêm lượt chỉ để đáp ứng yêu cầu 2 lần/case mới. Tuần 4 hoàn thiện báo cáo, biểu đồ, kết luận, kiểm tra chi phí và dọn tài nguyên do đề tài tạo sau khi chắc chắn không cần lại dữ liệu/instance. Không xóa tài nguyên dùng chung của Learner Lab.
