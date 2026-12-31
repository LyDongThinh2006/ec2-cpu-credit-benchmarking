# Dàn ý bảo vệ cuối kỳ (đề xuất 9 slide, 7–10 phút)
Điều chỉnh số slide/thời lượng nếu thầy có quy định cụ thể. Kết quả benchmark và cleanup được trình bày theo minh chứng đã lưu; demo offline, không cần Start Lab.

| Slide | Nội dung chính | Visual và cách nói |
|---|---|---|
| 1. Câu hỏi nghiên cứu | Vì sao 4 instance cùng 2 vCPU vẫn cho throughput khác? | Nêu đề tài, MSSV, mục tiêu; so sánh t3.medium Standard/Unlimited, M5, C5. |
| 2. CPU Credit | Baseline t3.medium 20%, 24 credit/giờ; cách Standard và Unlimited xử lý khi thiếu credit | Vẽ luồng credit tích lũy → burst → Standard về baseline hoặc Unlimited dùng surplus; không gắn thời gian/pattern giả với dữ liệu thật. |
| 3. Môi trường và quy trình | 4 case cùng 2 vCPU, Ubuntu 24.04.5, AWS SSM/CloudWatch | Luồng CLI → EC2/SSM → CSV/log → Python → demo; timeline 5 + 1 + 10 phút, 2 lượt mới. |
| 4. Sysbench ngắn | 640,14 / 644,36 / 642,77 / 704,90 events/s | Bar chart, nêu hai T3 gần nhau. |
| 5. Stress-ng dài | 624,70 / 1.701,20 / 1.710,28 / 1.863,68 bogo ops/s | Bar chart, Standard thấp hơn Unlimited ~63,28%, biến động 15,50% vs 0,24%. C5 0,01%; 2 lượt không phải kiểm định thống kê. |
| 6. CloudWatch | CPUUtilization, CreditBalance, CreditUsage | Dùng 04-cpu-utilization.png, 02-credit-balance.png (chuyển giữa 2 hình); bucket 5 phút, missing ≠ 0. T3 đầu/cuối khác nhau ở hai lượt; M5 model CPU đổi. |
| 7. Chi phí và demo | Charged 11,1937 + 15,3993 → 26,5931 credit (tính trước làm tròn) ≈ 0,02216 USD | Trình diễn demo offline; slider kịch bản, phân biệt mô phỏng và số đo. Không phải hóa đơn. |
| 8. Rà soát, dọn AWS | Test, dữ liệu gốc, giới hạn, cleanup | 75/75 unit test Python trên MacBook, 13 assertions JS; 4 EC2 terminated, 4 EBS và SG NotFound; 37 ảnh minh chứng; recovery PLAN_READY và 5 DryRun đạt. Không coi mock/plan là triển khai thật. |
| 9. Khuyến nghị | Standard: burst ngắn; Unlimited: tải biến động; M5: tổng quát cần RAM; C5: CPU-bound | 4 lựa chọn theo workload; kết luận có điều kiện, không nói C5 luôn tốt nhất. |

## Kịch bản demo 3 phút
1. Mở demo.html, chọn Stress-ng tải cao, Trung bình 2 lượt. Chỉ vào Standard 624,70 so với Unlimited 1.701,20, biến động 15,50% so với 0,24%. Đổi lượt 1/lượt 2 để chứng minh bảng phản ánh số liệu từng lần.
2. Chuyển Sysbench, nêu ngắn 1 phút nên sự khác nhau giữa hai T3 nhỏ hơn. Chọn CPUCreditBalance rồi CPUUtilization để đối chiếu cách credit bị tiêu hao và tải cao bị giới hạn; giải thích bucket Average 5 phút.
3. Hiển thị surplus đã bị tính phí, công thức 26,5931 / 60 × 0,05. Kéo slider tải CPU 20% và 100%, giải thích giá giả định, kết quả T3 0,0416 và 0,1216 USD/giờ, không phải hóa đơn. Chốt các lựa chọn.
4. Nếu thầy yêu cầu kiểm tra nguồn, mở per-run.csv, variability.csv và commit 7c4ccb8; không cần Start EC2. Nếu hỏi dọn AWS, mở ảnh/log tuần 4 thật.

## Các câu hỏi có thể gặp
- Vì sao Standard Success nhưng thấp? Success nghĩa script chạy hết thời lượng, không đồng nghĩa throughput đầy đủ. Khi credit cạn, điều tiết CPU làm giảm số operations trong thời gian cố định.
- Vì sao Unlimited vẫn chạy khi balance = 0? Dùng surplus credit; có thể bị tính phí. Dữ liệu charged cho thấy phí phát sinh trong phạm vi đo.
- Vì sao không so sánh chỉ CPUUtilization? Phần trăm sử dụng không trực tiếp đo thông lượng; CPU model khác nhau, cần throughput và đặc điểm workload.
- Vì sao có credit đầu/cuối bất thường? Ước lượng từ các bucket, thời gian idle giữa/dưới các phase, stop chậm lượt 1; không phải sample tức thời.
- Có thể kết luận C5 luôn nhanh nhất không? Không. Chỉ 2 lượt CPU, cùng workload và thời gian, còn CPU model/RAM khác; chưa đo mạng/I/O/RAM.
- Có thể demo khi đã terminate không? Có, bằng CSV/log/plot thật được lưu trên GitHub; không sống động như chạy AWS live, nhưng kiểm tra lại số liệu được.

- Nếu thầy hỏi về phục hồi: config xuất trước dọn + permission dry-run + plan sau dọn; khi cần mới deploy bốn ID mới và dùng runner adapter. Không khẳng định đã triển khai live từ test giả lập.
