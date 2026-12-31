# Rà soát mã nguồn và kết quả xác minh tuần 4

Ngày kiểm tra trên repo thực: 01/01/2027 (GMT+7), Python 3.13.4, Node.js v24.16.0.

## Kiểm thử trên MacBook
| Bộ kiểm thử | Kết quả |
|---|---:|
| week-02/tests | 6/6 |
| week-03/tests | 7/7 |
| week-03/rebenchmark/tests | 11/11 |
| week-04/tests | 17/17 |
| week-04/recovery/tests | 34/34 |
| Tổng Python | 75/75 |
| JavaScript (core + mock DOM) | 13/13 |

- 75/75 unit test Python (6 tuần 2, 7 tuần 3, 11 rebenchmark, 17 tuần 4 và 34 recovery), 13/13 assertions JavaScript/DOM giả lập; xác minh 3 CSV và 3 PNG nhúng demo đạt. Ba PNG trong repo khác byte ZIP nguồn nhưng khớp commit 7c4ccb8. Demo được mở trên máy và có ảnh minh chứng; chưa kiểm thử tự động layout trình duyệt thực.
- Thông báo synthetic denied, STOP UNCONFIRMED và DEPLOY VERIFIED bên trong unit test là tình huống giả lập, không phải lời xác nhận triển khai AWS thật.
- Kiểm tra offline toàn bộ hồ sơ evidence trên máy: PASS 37 ảnh, audit trước/sau, config SHA-256, 2 plan và 5 DryRun.

## AWS và recovery
- Kiểm kê trước: 01/01/2027 01:24:48 GMT+7; kiểm kê sau: 01/01/2027 01:48:28 GMT+7. Region us-east-1, đúng account lab.
- 4 EC2 gốc đã Terminated, 4 EBS gp3 (tổng 48 GiB) và SG của đề tài không còn (NotFound). Không thấy Elastic IP/snapshot có hai tag của đề tài; truy vấn S3 và CloudWatch dashboard trong phiên lab trả về danh sách rỗng. Audit after: KNOWN_EC2_SCOPE_CLEAR_MANUAL_REVIEW_PENDING; kết luận chỉ trong phạm vi EC2 đã biết, không chứng minh toàn bộ tài khoản hay mọi region sạch.
- Export config thật trước Terminate, lưu backup trên MacBook, validate offline khớp SHA-256; 5 kiểm tra quyền DryRun đạt. Plan trước dọn bị chặn đúng vì tài nguyên gốc còn tồn tại; plan sau dọn PLAN_READY, launchable_now=true (4 EC2, 8 vCPU, 48 GiB EBS dự kiến). Chưa deploy recovery hoặc benchmark mới trên AWS; DryRun và plan không đảm bảo launch thật, capacity hay SSM readiness.
- Ảnh Cost and usage ghi 2,03 USD lũy kế tháng, dự báo 2,05 USD (chi phí toàn tài khoản, không phải hóa đơn riêng đề tài). Learner Lab hiển thị Used 2 USD of 50 USD (làm tròn), AWS chấm đỏ và 00:00 sau End Lab.
- [Minh chứng cụ thể](../evidence/week-04/README.md).

## Kiểm soát và giới hạn
- Exporter kiểm tra case/instance ID, metric bắt buộc, trùng lặp; thiếu metric không đồng nghĩa 0.
- Phân tích tuần 3 đối chiếu dữ liệu gốc; 2 lượt/case chưa đủ kiểm định thống kê, CPU model và credit ban đầu khác nhau.
- Recovery kiểm tra account/region, config/hash, nguồn runner, quota guard, quyền DryRun và phạm vi tag/ID. Test mock có cả trường hợp lỗi một phần, mất phản hồi, stop/cleanup và chặn ID cũ.
- Không lưu snapshot hay custom AMI riêng; tái triển khai phụ thuộc account/quyền/AMI/subnet/capacity, có thể khác CPU model, credit, package và kết quả đo.
- Hash chỉ kiểm tra tính nhất quán tệp, không phải chứng nhận độc lập của AWS. Không coi kế hoạch hoặc test mock là bằng chứng deploy thật.
- Không mở lại Lab hoặc tạo thêm tài nguyên để bổ sung minh chứng. Giá trong demo là mô hình tham khảo, không phải bảng giá hiện hành hay hóa đơn.
