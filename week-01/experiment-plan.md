# Kế hoạch benchmark EC2 – Phase 1

## Mục tiêu

So sánh t3.medium Standard, t3.medium Unlimited, m5.large và c5.large; tìm hiểu CPU Credit và lựa chọn instance theo workload.

## Kiến trúc

![Sơ đồ kiến trúc](architecture.png)

EC2 chạy sysbench và stress-ng; Systems Manager dùng để thực thi lệnh từ xa; CloudWatch thu thập CPU và CPU Credit; S3 lưu kết quả nếu cần.

## Cấu hình dự kiến

- Region: us-east-1; Ubuntu Server 24.04 LTS x86-64; EBS gp3 12 GiB.
- Dùng cùng AMI và phiên bản công cụ khi có thể; ghi nhận CPU model.
- Sử dụng LabInstanceProfile, không tạo IAM role/user mới. Security Group không có inbound; gắn tags Project và Owner.
- Sysbench CPU: 2 threads, 60 giây/lượt, cùng tham số.
- Stress-ng: 2 worker, tải thấp/ngắt quãng/cao; dự kiến 10–15 phút cho bài đo credit, giới hạn thời gian theo ngân sách.
- Ghi nhận thời gian UTC, CPUUtilization, events/s, latency; CPUCreditUsage, CPUCreditBalance và surplus credit khi phù hợp với T3.
- Ưu tiên T3 có credit ban đầu thấp; không kéo dài bài đo chỉ để cạn credit. Dừng từng EC2 ngay sau benchmark.

## Trạng thái

Tuần 1: thiết kế và chuẩn bị môi trường. Chưa có số liệu benchmark.
