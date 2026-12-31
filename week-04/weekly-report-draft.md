# Báo cáo tuần 4 — Hoàn thiện đề tài

Sinh viên: Lý Đông Thịnh – MSSV 24110337
Đề tài 695: Benchmarking EC2 Instance Families: Burstable (t3) and Fixed (m5, c5) – the CPU Credit Mechanism
GVHD: Huỳnh Xuân Phụng

## 1. Công việc thực hiện
- Tổng hợp và rà soát số liệu 4 trường hợp EC2 từ 8 lượt đo bổ sung đã được đối chiếu tại commit 7c4ccb8.
- Hoàn thiện báo cáo, dàn ý bảo vệ và demo offline dựa trên dữ liệu benchmark; kiểm tra các file nguồn.
- Chạy lại các bộ unit test Python, kiểm tra JavaScript và cấu hình recovery trên MacBook.
- Kiểm kê tài nguyên trên AWS, xuất cấu hình recovery, kiểm tra quyền DryRun, sao lưu trước khi Terminate, thực hiện cleanup và xác minh lại.
- Tải log, ảnh minh chứng, kiểm tra file trên máy và kết thúc Learner Lab.

## 2. Kết quả đạt được
- Stress-ng trung bình của T3 Standard / Unlimited / M5 / C5 lần lượt 624,70 / 1.701,20 / 1.710,28 / 1.863,68 bogo ops/s; biến động 15,50% / 0,24% / 2,05% / 0,01%.
- T3 Unlimited có 26,5931 surplus credit bị tính phí trong hai cửa sổ quan sát, ước tính 0,02216 USD theo mức tham khảo 0,05 USD/vCPU-giờ; không phải hóa đơn AWS.
- 75/75 unit test Python (6 tuần 2, 7 tuần 3, 11 rebenchmark, 17 tuần 4 và 34 recovery), 13/13 assertions JavaScript/DOM giả lập; xác minh 3 CSV và 3 PNG nhúng demo đạt. Ba PNG trong repo khác byte ZIP nguồn nhưng khớp commit 7c4ccb8. Demo được mở trên máy và có ảnh minh chứng; chưa kiểm thử tự động layout trình duyệt thực.
- Export config thật trước Terminate, lưu backup trên MacBook, validate offline khớp SHA-256; 5 kiểm tra quyền DryRun đạt. Plan trước dọn bị chặn đúng vì tài nguyên gốc còn tồn tại; plan sau dọn PLAN_READY, launchable_now=true (4 EC2, 8 vCPU, 48 GiB EBS dự kiến). Chưa deploy recovery hoặc benchmark mới trên AWS; DryRun và plan không đảm bảo launch thật, capacity hay SSM readiness.
- Kiểm kê trước: 01/01/2027 01:24:48 GMT+7; kiểm kê sau: 01/01/2027 01:48:28 GMT+7. Region us-east-1, đúng account lab. 4 EC2 gốc đã Terminated, 4 EBS gp3 (tổng 48 GiB) và SG của đề tài không còn (NotFound). Không thấy Elastic IP/snapshot có hai tag của đề tài; truy vấn S3 và CloudWatch dashboard trong phiên lab trả về danh sách rỗng. Audit after: KNOWN_EC2_SCOPE_CLEAR_MANUAL_REVIEW_PENDING; kết luận chỉ trong phạm vi EC2 đã biết, không chứng minh toàn bộ tài khoản hay mọi region sạch.
- Ảnh Cost and usage ghi 2,03 USD lũy kế tháng, dự báo 2,05 USD (chi phí toàn tài khoản, không phải hóa đơn riêng đề tài). Learner Lab hiển thị Used 2 USD of 50 USD (làm tròn), AWS chấm đỏ và 00:00 sau End Lab.
- Đã kiểm tra 37 ảnh và 9 log JSON/TXT. Giới hạn: 2 lượt/case, credit đầu không đồng nhất, CPU model M5 thay đổi, Round 1 có dừng chậm; không suy rộng thành kiểm định thống kê.

## 3. Thời gian thực hiện

| Công việc | Thời lượng (giờ) |
|---|---:|
| Tổng hợp và đối chiếu kết quả benchmark | 1 |
| Rà soát source code, chạy kiểm thử và kiểm tra demo HTML | 1,5 |
| Kiểm tra cấu hình và khả năng phục hồi hệ thống | 1 |
| Audit, dọn tài nguyên AWS, sao lưu và End Lab | 1 |
| Tổng hợp ảnh và các file log minh chứng | 0,5 |
| Hoàn thiện báo cáo, commit và push GitHub | 1 |
| **Tổng cộng** | **6** |

Thời lượng từng công việc được phân bổ ước tính theo tổng thời gian thực hiện 6 giờ.

## 4. Repository và minh chứng
- Repo: https://github.com/LyDongThinh2006/ec2-cpu-credit-benchmarking
- Commit tuần 3 trong khung: https://github.com/LyDongThinh2006/ec2-cpu-credit-benchmarking/commit/5da99426dcfcbd0162f819dd8b853b8545269558
- Commit bổ sung ngày 26/12: https://github.com/LyDongThinh2006/ec2-cpu-credit-benchmarking/commit/7c4ccb8e8614769042bc809983961c9758dff0b0
- [Báo cáo cuối kỳ](final-report.md), [demo](demo.html), [dàn ý bảo vệ](slide-outline.md), [minh chứng tuần 4](../evidence/week-04/README.md).
- Mã commit tuần 4 được lấy sau push và điền vào ô báo cáo của giảng viên.

## 5. Kết luận và kế hoạch tiếp theo
- Hoàn thành các phần kiểm thử, tổng hợp dữ liệu, demo và cleanup trong phạm vi minh chứng đã thu. Không chạy thêm benchmark trong tuần 4.
- Tiếp tục chuẩn bị bảo vệ cuối kỳ, tập trung giải thích CPU Credit, sự khác biệt giữa 4 trường hợp, mô hình chi phí và giới hạn của bài đo. Chỉ triển khai recovery nếu giảng viên yêu cầu và điều kiện AWS còn phù hợp.

## Khai báo sử dụng AI
- Công cụ AI: ChatGPT.
- Phiên bản/model: GPT-6.2.
- Prompt: Lập kế hoạch tuần 4, tổng hợp số liệu, hỗ trợ soạn báo cáo và demo, rà soát code, bổ sung recovery, hướng dẫn kiểm thử và cleanup AWS.
- Nội dung AI hỗ trợ: Bản đầu của báo cáo/demo, script kiểm kê, module recovery, adapter benchmark, test mock, checklist và cập nhật tài liệu theo log thực tế.
- Phần em thực hiện: Chạy kiểm thử và xác minh kết quả tại repo trên MacBook, thao tác AWS/CloudShell, xuất config và kiểm tra quyền, sao lưu, dọn tài nguyên, tải log, chụp ảnh và kết thúc Lab. Em kiểm tra nội dung AI hỗ trợ trước khi commit và nộp.
