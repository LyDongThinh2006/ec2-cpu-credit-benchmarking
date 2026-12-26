# Kết quả chạy lại tuần 3 – dữ liệu AWS thực

Đã đối chiếu 8 Command ID khác nhau, 2 lượt mới mỗi case; dữ liệu tuần 2 giữ nguyên và không tính vào trung bình dưới đây.

## So sánh hai lượt

| Case | Sysbench L1 | L2 | TB | Biến động % | Stress-ng cao L1 | L2 | TB | Biến động % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| t3-standard | 644.46 | 635.83 | 640.14 | 1.35 | 576.29 | 673.11 | 624.70 | 15.50 |
| t3-unlimited | 644.11 | 644.60 | 644.36 | 0.08 | 1699.18 | 1703.22 | 1701.20 | 0.24 |
| m5-large | 642.59 | 642.95 | 642.77 | 0.06 | 1692.74 | 1727.82 | 1710.28 | 2.05 |
| c5-large | 705.03 | 704.77 | 704.90 | 0.04 | 1863.78 | 1863.59 | 1863.68 | 0.01 |

Sysbench: events/s; stress-ng: bogo ops/s (real time). Biến động = (max − min) / trung bình × 100%; không phải độ lệch chuẩn hay kiểm định thống kê.

## CPU Credit và điều kiện đo

| Lượt | Case | Mẫu credit đầu (không phải giá trị chính xác lúc bắt đầu) | Credit cuối | CPU cao nhất (%) | Charged credit quan sát |
|---|---|---:|---:|---:|---:|
| round-01 | t3-standard | 1.2513 | 1.6704 | 54.76 | N/A |
| round-01 | t3-unlimited | 0.9775 | 0.0000 | 99.92 | 11.1937 |
| round-01 | m5-large | N/A | N/A | 99.97 | N/A |
| round-01 | c5-large | N/A | N/A | 99.96 | N/A |
| round-02 | t3-standard | 4.1572 | 0.0459 | 39.93 | N/A |
| round-02 | t3-unlimited | 1.2830 | 0.0000 | 100.00 | 15.3993 |
| round-02 | m5-large | N/A | N/A | 99.55 | N/A |
| round-02 | c5-large | N/A | N/A | 99.95 | N/A |

Mẫu credit trước benchmark và timestamp (nếu có) nằm trong per-run.csv; thời gian dừng/độ trễ dừng cũng được lưu. M5/C5 không áp dụng CPU Credit. Nếu charged metric thiếu, để N/A, không thay bằng 0; nếu ghi nhận 0 cũng chỉ là cửa sổ truy vấn. Ước tính USD theo mức tham khảo 0,05 USD/vCPU-giờ, không phải hóa đơn.

## Nhận xét dựa trên số liệu

- sysbench: trung bình cao nhất thuộc c5-large (704.90); độ biến động lớn nhất thuộc t3-standard (1.35%).
- stress-ng tải cao: trung bình cao nhất thuộc c5-large (1863.68); độ biến động lớn nhất thuộc t3-standard (15.50%).
- Stress-ng tải cao: T3 Standard trung bình 624.70, T3 Unlimited 1701.20 bogo ops/s. Đối chiếu hai biểu đồ credit và từng lượt trước khi giải thích nguyên nhân; điều kiện credit ban đầu có thể khác nhau.
- Lưu ý m5-large: CPU model hoặc phiên bản công cụ thay đổi giữa hai lượt; không kết luận do instance family đơn thuần.

## Khuyến nghị cần xác nhận khi viết báo cáo

- T3 Standard: tải nhẹ, burst ngắn và chấp nhận giới hạn khi hết credit. Đối chiếu mức credit và kết quả tải cao ở cả hai lượt.
- T3 Unlimited: tải biến động cần tiếp tục burst, cân nhắc surplus credit. Kiểm tra charged metric sau khi dừng và báo giá thực; không mặc định phí bằng 0.
- M5: workload tổng quát cần RAM 8 GiB và CPU ổn định, chưa thực nghiệm RAM/I/O.
- C5: ứng viên cho CPU-bound, cần đối chiếu thông lượng trung bình và biến động thực tế ở bảng trên, không mặc định luôn nhanh nhất.

Mỗi case chỉ có hai lượt mới, không đủ suy rộng thống kê; bài đo CPU ngắn, không đo hiệu năng web, RAM, đĩa hoặc mạng. Không suy diễn hóa đơn từ chi phí giả định.

Ảnh SSM và End Lab phải do sinh viên chụp trong phiên thật; script không xác nhận ảnh hay thao tác End Lab.
