# Kết quả kiểm tra AWS tuần 3

Ngày kiểm tra: 25/12/2026, us-east-1. Lần đầu lúc 00:58:46 giờ Việt Nam (24/12/2026 17:58:46 UTC), lưu [audit trước bổ sung tag](audit-before-tags.json) và [summary trước bổ sung tag](audit-summary-before-tags.txt). Sau khi bổ sung tag, chạy lại audit lúc 01:38:06 giờ Việt Nam (24/12/2026 18:38:06 UTC); xem [audit.json](audit.json), [audit-summary.txt](audit-summary.txt), [ảnh audit](../screenshots/04b-audit-after-tags.webp) và [ảnh xác nhận tag](../screenshots/08b-ebs-tags.webp).

- Bốn instance benchmark của tuần 2 đều ở trạng thái Stopped khi audit. Hai t3.medium có mode Standard và Unlimited đúng; m5.large và c5.large không có CPU Credit mode.
- Cả bốn instance sử dụng LabInstanceProfile, IMDSv2 required, không có public IPv4 tại thời điểm audit, có Project=EC2-Benchmarking và Owner=24110337.
- Security Group ec2-benchmark-sg có 0 inbound, 1 outbound (all traffic IPv4 tới 0.0.0.0/0) và có đủ hai tag. Không mở SSH inbound; outbound tương đối rộng, chưa kiểm chứng least privilege toàn bộ hệ thống.
- 4 volume gắn với 4 EC2: gp3, 12 GiB/volume, tổng 48 GiB, in-use, chưa mã hóa. Lần audit đầu thiếu tag Project/Owner; sinh viên bổ sung bằng AWS CLI và chạy lại audit. JSON mới và ảnh xác nhận cả bốn volume đều có Project=EC2-Benchmarking và Owner=24110337. Hai bản audit chỉ khác thời gian kiểm tra và đối tượng volumes; kết quả về EC2, SG và metric surplus không thay đổi. Không tạo lại volume chỉ để mã hóa trong tuần này.
- S3 General purpose buckets hiển thị 0 trên All AWS Regions, nên không có bucket để xem Block public access. Không tạo lại S3.
- SSM Command history có đủ bốn Command ID cũ với trạng thái Success. Console CloudWatch cho thấy CPUCreditBalance (Average, 5 phút), CPUCreditUsage (Sum, 5 phút) của 2 T3 và CPUUtilization (Average, 5 phút) của 4 instance.
- Audit thu thêm CPUSurplusCreditsCharged: 14,443473516666666 credit tại bucket 19:55 UTC ngày 17/12 (19:55–20:00); 3 điểm còn lại bằng 0. Xem [đối chiếu dữ liệu](../analysis/surplus-charged-followup.csv).
- AWS Console Home, widget Cost and usage: Current month 0,89 USD và Forecasted month end 1,20 USD ở cả hai ảnh. Đây là số tổng tháng hiển thị của account, không phải chi phí riêng tuần 3, và không xác nhận phát sinh thêm bằng 0. Giá dự báo không phải hóa đơn. Chưa có ảnh ngân sách của trang AWS Academy Learner Lab.
- Ảnh EC2 cuối phiên vẫn hiển thị bốn instance Stopped. Chưa có ảnh hoặc xác nhận End Lab trong dữ liệu gửi để kiểm tra. Volume vẫn có thể phát sinh phí dù instance Stopped.

Phạm vi: chỉ bốn instance và các tài nguyên liên kết thuộc đề tài; không phải audit toàn account. Các phát hiện này phản ánh thời điểm lấy minh chứng, không xác nhận cấu hình sau đó.
