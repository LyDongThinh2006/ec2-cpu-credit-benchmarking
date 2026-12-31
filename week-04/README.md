# Tuần 4 – Hoàn thiện đề tài 695
Lý Đông Thịnh – 24110337 | EC2 CPU Credit Benchmarking.

**Trạng thái: đã hoàn thành kiểm thử kỹ thuật và dọn tài nguyên EC2 của đề tài; Learner Lab đã End Lab.** Không cần benchmark hay Start Lab lại.

## 1. Cấu trúc và cách dùng
- final-report.md: báo cáo cuối kỳ tổng hợp số liệu, kiểm thử, recovery và kết quả cleanup đã có minh chứng.
- slide-outline.md: dàn ý trình bày và demo.
- demo.html: demo độc lập, dữ liệu lấy từ CSV/biểu đồ kết quả 8 lượt mới; không gọi AWS.
- scripts/audit_cleanup.py: chỉ đọc, kiểm tra đúng account và region, đối chiếu ID đã biết + tag.
- [recovery/README.md](recovery/README.md): export cấu hình thật + kiểm tra quyền DryRun trước Terminate; triển khai lại nếu cần, không tạo resource trong tuần 4.
- tests/test_audit_cleanup.py: kiểm thử mock, không gọi AWS.
- data/source-sha256.json và scripts/verify_demo_sources.py: hash và đối chiếu tệp nguồn demo.
- tests/test_demo.js: 13 kiểm tra logic JavaScript/DOM giả lập; cần mở demo trên trình duyệt thực để kiểm tra giao diện.
- review.md: kết quả kiểm tra trên máy sinh viên và giới hạn kiểm chứng.
- weekly-report-draft.md: nội dung báo cáo tuần 4; mã commit thực tế lấy sau khi push.
- [Danh mục minh chứng](../evidence/week-04/README.md): 37 ảnh và 9 log JSON/TXT.

Giải nén ở gốc repo đã có week-02, week-03 và evidence. Nếu đã giải nén ZIP tuần 4 phiên bản trước, giải nén ZIP mới vào thư mục tạm, đối chiếu và cập nhật các file week-04 và evidence/week-04/README.md từ bản mới, giữ mọi chỉnh sửa riêng và ảnh/log đã thu. `unzip -n` không ghi đè file đã có. Tuyệt đối không thay thế week-02, week-03 hay evidence cũ. Từ repo:
```bash
git status --short
git log -1 --format='%H %ci %s'
unzip -l "$HOME/Downloads/EC2_Tuan_4_Chuan_Bi.zip"
unzip -n "$HOME/Downloads/EC2_Tuan_4_Chuan_Bi.zip" -d .
source .venv-week3/bin/activate  # nếu vẫn còn venv tuần 3
python -m unittest discover -s week-02/tests -v
python -m unittest discover -s week-03/tests -v
python -m unittest discover -s week-03/rebenchmark/tests -v
python -m unittest discover -s week-04/tests -v
python -m unittest discover -s week-04/recovery/tests -v
python week-04/scripts/verify_demo_sources.py
# Nếu có Node.js: node week-04/tests/test_demo.js
open week-04/demo.html
```
Nếu thiếu matplotlib, dùng venv đã có hoặc cài theo week-03/requirements.txt. Không đưa venv vào Git. Khi muốn tái tạo kết quả, chạy hai lệnh sau **trong bản sao của repo** để không ghi đè artifacts đã được thầy duyệt:
```bash
python week-03/scripts/analyze_week3.py
python week-03/rebenchmark/analyze_repeats.py
```
Không coi test mock hoặc ảnh demo là bằng chứng AWS mới. Không sửa dữ liệu gốc để làm pass.

## 2. AWS — quy trình đã thực hiện (tham khảo, không chạy lại)

**LƯU Ý:** Các lệnh Start Lab, export, plan, permissions và Terminate phía dưới là quy trình lịch sử. Tài nguyên gốc đã được dọn, không chạy lại để lấy ảnh.
**Chỉ làm nếu đã lưu đầy đủ CSV/JSON/log/ảnh và không cần demo trực tiếp trên EC2 nữa. Terminate là vĩnh viễn.**
1. Mở Learner Lab, bấm Start Lab nếu lab chưa active. Không bấm Start instance. Chụp tình trạng ngân sách. Mở AWS Console, region N. Virginia (us-east-1).
2. CloudShell: kiểm tra account. Nếu khác 590184001495, dừng; không xóa trên account khác; lưu minh chứng và hỏi thầy nếu không truy cập được account cũ.
```bash
aws sts get-caller-identity --query Account --output text
date -u
```
3. Từ Mac ở repo, đóng gói script:
```bash
zip -r "$HOME/Downloads/week4-aws-tools-v2.zip" week-04/scripts/audit_cleanup.py week-04/recovery week-03/rebenchmark/rebenchmark.py week-03/rebenchmark/vendor -x '*/__pycache__/*' '*/.DS_Store'
```
CloudShell → Actions → Upload file → chọn week4-aws-tools-v2.zip. Trong CloudShell:
```bash
mkdir -p "$HOME/week4-final"
unzip -o "$HOME/week4-aws-tools-v2.zip" -d "$HOME/week4-final"
cd "$HOME/week4-final"
python3 week-04/scripts/audit_cleanup.py --phase before
```
4. Kiểm tra output JSON/TXT và Console. Đúng 4 ID, tag Project=EC2-Benchmarking và Owner=24110337; nếu máy Running thì kiểm tra đúng ID rồi Stop, không Start. Chụp trước dọn. Nếu BLOCKED_IDENTITY/BLOCKED_REVIEW, không xóa theo script; xác minh lỗi/ownership thủ công và báo lại. Nếu đã không tìm thấy ID, ghi minh chứng đúng trạng thái, không tái tạo tài nguyên để xóa.
**4A. BẮT BUỘC trước Terminate:** xuất config thật và kiểm tra quyền recovery theo [recovery/README.md – A](recovery/README.md).
```bash
python3 week-04/recovery/recovery.py export --public-ip yes
python3 week-04/recovery/recovery.py validate
set -o pipefail
python3 week-04/recovery/recovery.py plan 2>&1 | tee evidence/week-04/recovery/plan-before.txt
python3 week-04/recovery/recovery.py permissions 2>&1 | tee evidence/week-04/recovery/permission-check.txt
python3 -c 'import shutil; print(shutil.make_archive("week4_recovery_before","zip",".","evidence/week-04"))'
ls -lh week4_recovery_before.zip
```
Tải ZIP backup về Mac, giải nén -n và validate lại trước khi Terminate. PLAN_BLOCKED_EXISTING_RESOURCES_OR_QUOTA trước dọn là mong đợi nếu 4 máy gốc còn. 5 DryRunOperation chỉ là kiểm tra quyền, không tạo tài nguyên; nếu lỗi, dừng và gửi kết quả. Không chạy recovery deploy trong tuần 4.
5. EC2 → Instances, tìm chính xác từng ID (hoặc lọc tag, rồi kiểm tra ID):
   - i-0c8e45e0a399bd9d7 (T3 Standard)
   - i-00a914733efd4537f (T3 Unlimited)
   - i-00ec27e9ec66ca32b (M5)
   - i-0d2152d74892424b9 (C5)
   Kiểm tra tab Tags và Storage/Block devices. Trước khi xóa, xác nhận dữ liệu đã backup, các instance thuộc dự án, demo offline đủ. Chọn đúng các instance còn tồn tại được xác minh → Instance state → Terminate (delete) instance → kiểm tra ID trong hộp thoại → chụp → xác nhận. Đợi Terminated. Không xóa máy ngoài phạm vi.
6. EC2 → Elastic Block Store → Volumes. Kiểm tra lần lượt:
   - vol-051d48260f81f0b6d
   - vol-02d43e2dbc9e976ae
   - vol-0d94fc98d1dfa0fba
   - vol-0d89b4a1fc130fab9
   Các volume đã được DeleteOnTermination xóa thì không cần xóa lại. Nếu còn available, đúng ID, tag và không cần giữ dữ liệu, Actions → Delete volume → xác nhận. Không delete volume in-use hoặc volume không rõ nguồn gốc. Kiểm tra cả snapshot/Elastic IP có tag tương ứng, chỉ xóa nếu chắc chắn của dự án và không cần nữa.
7. EC2 → Network & Security → Security Groups → sg-0e8e38b03fc418749. Kiểm tra tên, tags, VPC. Xóa sau khi instance/ENI của đề tài không dùng SG nữa; nếu DependencyViolation, không can thiệp tài nguyên khác. Không xóa default SG, VPC, subnet, route table, IGW, IAM LabInstanceProfile hay tài nguyên lab dùng chung.
8. Kiểm tra S3 Buckets, CloudWatch Dashboards, EC2 Elastic IPs, Snapshots; nếu không có tài nguyên dự án, chụp tình trạng và ghi không phát hiện. Chỉ xóa tài nguyên bổ sung khi có chứng cứ rõ ràng chính dự án tạo và đã backup (tránh xóa dashboard/giám sát dùng chung). Không xóa SSM history hay CloudWatch metrics lịch sử. Không suy ra không tồn tại từ AccessDenied.
9. Chạy kiểm tra cuối:
```bash
python3 week-04/scripts/audit_cleanup.py --phase after
python3 week-04/recovery/recovery.py plan 2>&1 | tee evidence/week-04/recovery/plan-after.txt
```
KNOWN_EC2_SCOPE_CLEAR_MANUAL_REVIEW_PENDING chỉ có nghĩa 4 ID, 4 volume, SG đã xác minh không còn tính chất đang hoạt động và không tìm thấy tài nguyên EC2 bổ sung có cả hai tag; dashboard/S3/untagged/khác region chưa được kết luận. Nếu PENDING_RESOURCES thì đọc ID, xác minh và xử lý phù hợp. BLOCKED không phải PASS.
10. Chụp console sau dọn, trạng thái budget/cost. Cost and usage là số chi phí tài khoản, có thể cập nhật chậm; không coi là chi phí riêng dự án hay lập tức về 0. Lưu logs trước End Lab:
```bash
cd "$HOME/week4-final"
python3 -c 'import shutil;print(shutil.make_archive("evidence_week4_aws_v2","zip",".","evidence/week-04"))'
ls -lh evidence_week4_aws_v2.zip
```
CloudShell Actions → Download file → nhập week4-final/evidence_week4_aws_v2.zip. Kiểm tra file tải về và các JSON/TXT. Sau đó End Lab → xác nhận → chờ lab kết thúc thật, chụp ảnh trước/sau.
11. Từ Mac:
```bash
unzip -n "$HOME/Downloads/evidence_week4_aws_v2.zip" -d .
mkdir -p evidence/week-04/screenshots
```
Copy ảnh chụp thật vào screenshots theo danh mục. Kiểm tra và che thông tin không cần công khai (email, tên session, token, credentials, signed URLs), không sửa số liệu/trạng thái. Nếu log có thông tin nhạy cảm, giữ bản gốc riêng và công khai bản đã che, ghi rõ.
12. Cập nhật báo cáo theo minh chứng đã có. Khi hoàn tất, kiểm tra Git và push:
```bash
git status --short
git add week-04 evidence/week-04
git diff --cached --stat
git diff --cached --check
git commit -m "Finalize EC2 benchmark report, demo and AWS cleanup evidence"
git push origin main
git rev-parse HEAD
git ls-remote origin refs/heads/main
git show -s --format='%H %ci %s' HEAD
```
Chỉ nộp commit mới sau khi local và remote khớp. Không amend/force-push/backdate commit trước. Nếu vượt hạn báo cáo mới và mốc thời gian đúng sự thật.

## Bổ sung khôi phục
Sau cleanup, PLAN_READY xác minh cấu hình vẫn có điều kiện lập kế hoạch, không chứng minh triển khai thật. Khi thầy cần, xem phần B trong recovery/README.md để deploy theo run-id mới, chạy benchmark riêng, rồi dọn run recovery. Không dùng runner cũ với ID đã terminate. Các trường hợp thay đổi account/AMI/subnet/permissions cần review thủ công.

## 3. Tài liệu AWS
- [Terminate EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/terminating-instances.html)
- [EC2 stop/start và EBS storage](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/how-ec2-instance-stop-start-works.html)
- [Unlimited và surplus credits](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-performance-instances-unlimited-mode-concepts.html)
- [Theo dõi CPU credits](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-performance-instances-monitoring-cpu-credits.html)
