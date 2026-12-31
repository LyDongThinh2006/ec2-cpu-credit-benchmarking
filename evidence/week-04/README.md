# Minh chứng tuần 4 — kiểm thử, recovery, cleanup và End Lab

Đã kiểm tra offline trên MacBook: **37 ảnh và 9 file JSON/TXT**.

## Kết quả
- Kiểm kê trước: 01/01/2027 01:24:48 GMT+7; kiểm kê sau: 01/01/2027 01:48:28 GMT+7. Region us-east-1, đúng account lab.
- 4 EC2 gốc đã Terminated, 4 EBS gp3 (tổng 48 GiB) và SG của đề tài không còn (NotFound). Không thấy Elastic IP/snapshot có hai tag của đề tài; truy vấn S3 và CloudWatch dashboard trong phiên lab trả về danh sách rỗng. Audit after: KNOWN_EC2_SCOPE_CLEAR_MANUAL_REVIEW_PENDING; kết luận chỉ trong phạm vi EC2 đã biết, không chứng minh toàn bộ tài khoản hay mọi region sạch.
- Export config thật trước Terminate, lưu backup trên MacBook, validate offline khớp SHA-256; 5 kiểm tra quyền DryRun đạt. Plan trước dọn bị chặn đúng vì tài nguyên gốc còn tồn tại; plan sau dọn PLAN_READY, launchable_now=true (4 EC2, 8 vCPU, 48 GiB EBS dự kiến). Chưa deploy recovery hoặc benchmark mới trên AWS; DryRun và plan không đảm bảo launch thật, capacity hay SSM readiness.
- Ảnh Cost and usage ghi 2,03 USD lũy kế tháng, dự báo 2,05 USD (chi phí toàn tài khoản, không phải hóa đơn riêng đề tài). Learner Lab hiển thị Used 2 USD of 50 USD (làm tròn), AWS chấm đỏ và 00:00 sau End Lab.
- Không có ảnh riêng cho một số bước kiểm kê EC2/account và ngân sách đầu phiên; audit before/after và các ảnh liên quan cung cấp minh chứng thay thế. Ảnh nhập TERMINATE chỉ là bước xác nhận; bằng chứng hoàn thành là kết quả terminate và audit after.
- Không coi AccessDenied hoặc danh sách rỗng không mong đợi là đã xóa. Không kết luận tài nguyên untagged, dùng chung, hoặc region khác đã dọn hết.

## Nhật ký AWS và cấu hình phục hồi
- [aws-audit/after-20261231T184845853827Z.json](aws-audit/after-20261231T184845853827Z.json)
- [aws-audit/after-20261231T184845853827Z.txt](aws-audit/after-20261231T184845853827Z.txt)
- [aws-audit/before-20261231T182507175881Z.json](aws-audit/before-20261231T182507175881Z.json)
- [aws-audit/before-20261231T182507175881Z.txt](aws-audit/before-20261231T182507175881Z.txt)
- [recovery/config.json](recovery/config.json)
- [recovery/permission-check.txt](recovery/permission-check.txt)
- [recovery/permissions-20261231T183050471392Z.json](recovery/permissions-20261231T183050471392Z.json)
- [recovery/plan-after.txt](recovery/plan-after.txt)
- [recovery/plan-before.txt](recovery/plan-before.txt)

## Ảnh minh chứng
- [01a-test-week2.webp](screenshots/01a-test-week2.webp)
- [01b-test-week3.webp](screenshots/01b-test-week3.webp)
- [01c-test-rebenchmark.webp](screenshots/01c-test-rebenchmark.webp)
- [01d-test-week4.webp](screenshots/01d-test-week4.webp)
- [01e-test-recovery-part1.webp](screenshots/01e-test-recovery-part1.webp)
- [01e-test-recovery-part2.webp](screenshots/01e-test-recovery-part2.webp)
- [01f-verify-demo-sources.webp](screenshots/01f-verify-demo-sources.webp)
- [01g-test-demo-js.webp](screenshots/01g-test-demo-js.webp)
- [02-demo-throughput-stress-ng.webp](screenshots/02-demo-throughput-stress-ng.webp)
- [02a-demo-throughput-sysbench.webp](screenshots/02a-demo-throughput-sysbench.webp)
- [03-demo-cloudwatch-cpu-utilization.webp](screenshots/03-demo-cloudwatch-cpu-utilization.webp)
- [03a-demo-cpu-credit-balance.webp](screenshots/03a-demo-cpu-credit-balance.webp)
- [03b-demo-cpu-credit-usage.webp](screenshots/03b-demo-cpu-credit-usage.webp)
- [04-demo-cost-model.webp](screenshots/04-demo-cost-model.webp)
- [07-aws-audit-before.webp](screenshots/07-aws-audit-before.webp)
- [07a-recovery-export-part1.webp](screenshots/07a-recovery-export-part1.webp)
- [07a-recovery-export-part2.webp](screenshots/07a-recovery-export-part2.webp)
- [07b-recovery-config-validation.webp](screenshots/07b-recovery-config-validation.webp)
- [07c-recovery-plan-before.webp](screenshots/07c-recovery-plan-before.webp)
- [07d-recovery-permissions.webp](screenshots/07d-recovery-permissions.webp)
- [07e-recovery-config-local-backup.webp](screenshots/07e-recovery-config-local-backup.webp)
- [09-volumes-before.webp](screenshots/09-volumes-before.webp)
- [10-security-group-before.webp](screenshots/10-security-group-before.webp)
- [11a-terminate-confirmation-input.webp](screenshots/11a-terminate-confirmation-input.webp)
- [11b-terminate-execution.webp](screenshots/11b-terminate-execution.webp)
- [13-volumes-after.webp](screenshots/13-volumes-after.webp)
- [14-security-group-after.webp](screenshots/14-security-group-after.webp)
- [15a-s3-after.webp](screenshots/15a-s3-after.webp)
- [15b-cloudwatch-dashboards-after.webp](screenshots/15b-cloudwatch-dashboards-after.webp)
- [15c-elastic-ips-after.webp](screenshots/15c-elastic-ips-after.webp)
- [15d-snapshots-after.webp](screenshots/15d-snapshots-after.webp)
- [16-aws-audit-after.webp](screenshots/16-aws-audit-after.webp)
- [16a-recovery-plan-after.webp](screenshots/16a-recovery-plan-after.webp)
- [17-cost-before-end.webp](screenshots/17-cost-before-end.webp)
- [18-evidence-zip-verified.webp](screenshots/18-evidence-zip-verified.webp)
- [19-end-lab-confirmation.webp](screenshots/19-end-lab-confirmation.webp)
- [20-end-lab-completed.webp](screenshots/20-end-lab-completed.webp)

Mã commit thực tế của tuần 4 lấy từ Git sau push; ảnh xác minh Git có thể lưu riêng ngoài commit để tránh vòng lặp tự tham chiếu.
