# Recovery — triển khai lại nếu giảng viên yêu cầu
**Chưa triển khai live. Không chạy deploy/benchmark lúc hoàn thành tuần 4.**
Module dựng lại hạ tầng từ AMI gốc và cấu hình đã đọc trực tiếp trên AWS, không tạo snapshot, custom AMI, Launch Template hay CloudFormation stack. Các tệp lưu cục bộ không phát sinh tài nguyên AWS. Dữ liệu gốc không sửa. Tái tạo cấu hình/phương pháp, không đảm bảo kết quả CPU/credit hoặc phiên bản package giống từng điểm đo. Khi account, AMI, subnet hoặc quyền thay đổi, dừng và xin xác nhận; không tự chọn AMI/account khác.

## Design and scope
- `recovery.py export`: chỉ đọc đúng 4 ID gốc, xác minh Stopped, type, 2 vCPU, credits, IAM, IMDSv2, basic monitoring, vùng, SG zero ingress/all IPv4 outbound, volume gp3 12 GiB và tags, AMI/subnet/VPC; xuất config có SHA-256 khi validate. Không đọc User Data/credential hoặc lưu private IP/ARN. Script không sao lưu nội dung ổ đĩa: workload/setup/log/CSV đã nằm trong repo.
- `validate` offline; `plan` chỉ đọc môi trường và guard 48 GiB mới / tổng 100 GiB theo giới hạn bảo thủ của đề tài, 4 EC2/8 vCPU, không có instance ngoài đề tài đang hoạt động. Không phải kiểm tra quota mọi dịch vụ.
- `permissions`: dùng AWS DryRun cho CreateSecurityGroup và RunInstances (4 case với SG gốc) để kiểm tra quyền trước khi Terminate. Kết quả DryRunOperation không tạo resource, không đảm bảo cấp đủ quota/capacity hoặc SSM thực tế.
- `deploy`: yêu cầu explicit --execute --confirm DEPLOY; chỉ khi plan không còn tài nguyên gốc và không có resource tagged khác. Tạo một SG riêng không inbound; khai báo 4 requests đúng từng loại, 2 credit modes, IAM profile có sẵn, basic monitoring, gp3 12GiB, IMDSv2, ENI/root DeleteOnTermination. Tags Project, Owner, RecoveryRun, RecoveryCase. ClientToken duy nhất theo run/case. Ghi state trước lệnh tạo để đối chiếu nếu phản hồi mất. Chờ checks/SSM Online, xác minh, Stop các máy mới. Không chạy benchmark. Không tự terminate khi lỗi.
- `benchmark.py`: adapter import runner và exporter cũ sau khi kiểm tra hash nguyên file; dùng mapping ID mới trong memory, riêng evidence/week-04/recovery/runs/RUN_ID/benchmark, SSM comment Recovery; không sửa file tuần 2/3, không ghi đè các mẫu cũ. Dùng payload workload nguyên gốc. Runner chạy setup khi thiếu công cụ và ghi versions thật; package repositories/CPU model/credit đầu có thể khác.
- `stop`, `cleanup`: chỉ đúng RecoveryRun + Project + Owner + case + tên/ID đã kiểm tra; không động tài nguyên gốc. Cleanup mặc định preview; execute cần xác nhận run-id và đã backup. Nếu AccessDenied / id mismatch / pending create / extra volume / attached ngoài phạm vi, chặn. Không được coi missing do lỗi API như deleted.
- Các lệnh mất kết nối/CloudShell bị ngắt, session hết hạn hoặc quyền thay đổi có thể khiến script không xác minh được Stop. Luôn theo dõi console; không khởi chạy rồi bỏ máy. Khi cần, Stop đúng ID đã đối chiếu. Không cố retry tạo với run-id mới khi chưa đối chiếu lần trước. SSM cần outbound tới AWS endpoints và kho apt; không mở inbound SSH. Public IP lựa chọn rõ ràng có thể tính phí khi Running.
- `config.example.json` là minh họa, bị chặn nếu deploy. Chỉ dùng config.json từ export trực tiếp.

## A. THỰC HIỆN NGAY — không tạo tài nguyên
Điều kiện: repo đã có week-03/rebenchmark và các vendor; 4 EC2 gốc vẫn Stopped.
Tại Mac, test:
    python -m unittest discover -s week-04/recovery/tests -v
Đóng gói mã vào CloudShell (không kèm evidence cũ/credentials):
    zip -r "$HOME/Downloads/week4-aws-tools-v2.zip" week-04/scripts/audit_cleanup.py week-04/recovery week-03/rebenchmark/rebenchmark.py week-03/rebenchmark/vendor -x '*/__pycache__/*' '*/.DS_Store'
CloudShell Actions > Upload file → chọn ZIP. Sau đó:
    aws sts get-caller-identity --query Account --output text
    date -u
    mkdir -p "$HOME/week4-final"
    unzip -o "$HOME/week4-aws-tools-v2.zip" -d "$HOME/week4-final"
    cd "$HOME/week4-final"
    python3 week-04/scripts/audit_cleanup.py --phase before
    python3 week-04/recovery/recovery.py export --public-ip yes
    python3 week-04/recovery/recovery.py validate
    set -o pipefail
    python3 week-04/recovery/recovery.py plan 2>&1 | tee evidence/week-04/recovery/plan-before.txt
    python3 week-04/recovery/recovery.py permissions 2>&1 | tee evidence/week-04/recovery/permission-check.txt

--public-ip yes dựa trên ảnh tuần 3 khi instance Running có public DNS; xác minh nếu khác. Public IPv4 của stopped instance có thể đã được giải phóng nên config lưu lựa chọn triển khai rõ ràng không giả định từ chỉ số Stopped. Source subnet không đổi; không tạo VPC/NAT/Internet Gateway mới.
- Export phải EXPORT PASS. Config là dữ liệu AWS mới thật, không phải file ví dụ; kiểm tra bốn case, subnet/AMI, volume/credit.
- Plan trước dọn thường là PLAN_BLOCKED_EXISTING_RESOURCES_OR_QUOTA vì 4 máy gốc, 48 GiB volume và SG vẫn tồn tại. Đây là guard đúng, KHÔNG phải yêu cầu tạo thêm.
- Permissions cần 5 mục PERMISSION_DRYRUN_OK; không phải launch thật. Nếu UnauthorizedOperation, AMI/subnet lỗi, account mismatch hoặc failed export: chưa Terminate trước khi trao đổi. Nếu chỉ thiếu một query API do Lab, ghi UNKNOWN và gửi output để xem xét, không sửa config giả.
- Chụp ảnh 07a-recovery-export.webp, 07b-recovery-config-validation.webp, 07c-recovery-plan-before.webp, 07d-recovery-permissions.webp.
- Nếu đã export lần trước, không ghi đè: validate file đã xuất hoặc export sang đường dẫn mới, chỉ dùng file thật đúng account. Giữ cả phiên bản cũ.

### Tải backup trước khi xóa
    cd "$HOME/week4-final"
    python3 -c 'import shutil; print(shutil.make_archive("week4_recovery_before","zip",".","evidence/week-04"))'
    ls -lh week4_recovery_before.zip
Actions > Download file > week4-final/week4_recovery_before.zip. Chụp 07e-recovery-backup.webp.
Trên Mac, giải nén không ghi đè evidence:
    unzip -n "$HOME/Downloads/week4_recovery_before.zip" -d .
    python week-04/recovery/recovery.py validate
    ls -lh evidence/week-04/recovery/config.json
Chỉ Terminate khi đã xác minh backup cục bộ **và** không cần EC2 live cho demo. Giữ config.json trong repo (không có credential); kiểm tra thông tin trước publish. Nếu import trước đó có file khác tên hoặc conflict, dừng và đối chiếu thay vì overwrite. Thực hiện dọn 4 EC2 gốc theo README tuần 4 — KHÔNG gọi cleanup recovery cho chúng.

Sau dọn, trước End Lab:
    cd "$HOME/week4-final"
    python3 week-04/scripts/audit_cleanup.py --phase after
    python3 week-04/recovery/recovery.py plan 2>&1 | tee evidence/week-04/recovery/plan-after.txt
Mong đợi PLAN_READY, launchable_now true nếu AMI/subnet còn khả dụng, các guard đều đạt. Đây là plan read-only, không chứng minh live deploy thành công. Chụp 16a-recovery-plan-after.webp.
Đóng gói toàn bộ evidence/week-04 (gồm aws-audit và recovery) rồi download:
    python3 -c 'import shutil; print(shutil.make_archive("evidence_week4_aws_v2","zip",".","evidence/week-04"))'
    ls -lh evidence_week4_aws_v2.zip
Trên Mac:
    unzip -n "$HOME/Downloads/evidence_week4_aws_v2.zip" -d .
    python week-04/recovery/recovery.py validate
Nếu config đã tồn tại vì backup trước, dùng -n để giữ nguyên. Lưu ảnh thật; sau đó End Lab. Không tạo bất kỳ recovery EC2 nào chỉ để minh chứng tuần 4.

## B. CHỈ KHI THẦY YÊU CẦU BENCHMARK THÊM
Mở lại đúng account us-east-1; nếu phiên mới khác account hoặc AMI/subnet bị thu hồi, liên hệ hỗ trợ/giảng viên và cập nhật thiết kế theo config thật mới, không chỉnh account hardcode tùy ý. Đọc chi phí, quota, nguồn ngân sách và backup trước khi chạy. Zip mã source như ở A và config thật từ Mac, upload vào CloudShell. Không chứa state phiên khác:
    zip -r "$HOME/Downloads/week4-redeploy.zip" week-04/recovery week-03/rebenchmark/rebenchmark.py week-03/rebenchmark/vendor evidence/week-04/recovery/config.json -x '*/__pycache__/*' '*/.DS_Store'
CloudShell:
    mkdir -p "$HOME/week4-final"
    unzip -o "$HOME/week4-redeploy.zip" -d "$HOME/week4-final"
    cd "$HOME/week4-final"
    python3 week-04/recovery/recovery.py validate
    python3 week-04/recovery/recovery.py plan
Chỉ nếu PLAN_READY và launchable_now true; người thực hiện đồng ý chi phí. Dùng run ID ngẫu nhiên, ghi lại để dùng mọi thao tác sau:
    RUN_ID="r-$(date -u +%Y%m%dT%H%M%SZ)-$(python3 -c 'import uuid;print(uuid.uuid4().hex[:8])')"
    echo "$RUN_ID"
    python3 week-04/recovery/recovery.py deploy --run-id "$RUN_ID" --execute --confirm DEPLOY
Theo dõi console liên tục, 4 mới có tên recovery-RUN_ID-case. Chờ SSM Online, xác minh và Stopped; nếu timeout, xem đúng scope rồi Stop. Không mở thêm instance. Lưu state.json và running/stopped-verification.json. Không chạy deploy với run-id khác nếu lần trước chưa dọn; trạng thái không chắc chắn phải kiểm tra ngay.
    python3 week-04/recovery/recovery.py verify --run-id "$RUN_ID"
    python3 week-04/recovery/recovery.py status --run-id "$RUN_ID"

Nếu thầy cần chạy thêm:
    python3 week-04/recovery/benchmark.py check --run-id "$RUN_ID" --round 1
    nohup python3 week-04/recovery/benchmark.py run --run-id "$RUN_ID" --round 1 --execute --confirm "$RUN_ID" > "recovery-$RUN_ID-round1.log" 2>&1 < /dev/null &
    tail -f "recovery-$RUN_ID-round1.log"
Giữ CloudShell active, theo dõi EC2 và SSM. Sau 4/4 stopped, chờ metric:
    python3 week-04/recovery/benchmark.py collect --run-id "$RUN_ID" --round 1
Nếu thiếu bucket, giữ stopped và chờ 5–10 phút rồi collect lại; không chạy lại chỉ để lấy metric. Nếu thực sự được yêu cầu lượt hai: chạy check --round 2, chỉ khi qua round_gap mới run --round 2 và collect --round 2. Không trộn với tuần 3. Trường hợp sự cố SSM trước khi register: dừng thủ công hoặc recovery stop; đăng ký đúng Command ID theo wrapper register-manual sau khi xác minh payload. Không ghi độ trễ stop giả.
Nếu script báo STOP_UNCONFIRMED, kiểm tra và Stop đúng các instance mới trong console ngay lập tức; có thể dùng:
    python3 week-04/recovery/recovery.py stop --run-id "$RUN_ID" --execute --confirm "$RUN_ID"
Nếu mất phiên shell, dùng lại RUN_ID đã ghi (xem thư mục evidence/week-04/recovery/runs). Không chọn ID khác nếu chưa rõ scope. Nếu create response không xác định, kiểm tra tag/console, chạy status; script từ chối cleanup khi create chưa xác minh. Gửi output để xử lý; không làm sai state.

Sau khi backup dữ liệu thực, có thể dọn đúng đợt recovery:
    python3 week-04/recovery/recovery.py cleanup --run-id "$RUN_ID"
Đây chỉ là preview. Sau xác nhận mọi EC2 Stopped và backup log/CSV/hashes:
    python3 week-04/recovery/recovery.py cleanup --run-id "$RUN_ID" --execute --confirm "$RUN_ID" --backup-confirmed
    python3 week-04/recovery/recovery.py status --run-id "$RUN_ID"
RECOVERY_SCOPE_CLEAR chỉ áp dụng cho run-id này. Quyền bị từ chối, dữ liệu chưa đủ hoặc tài nguyên thuộc người khác không coi là đã dọn; không xóa IAM/VPC/subnet. Tải evidence mới và cập nhật báo cáo riêng nếu có benchmark bổ sung.

## Tài liệu kỹ thuật
- AWS CLI [run-instances](https://docs.aws.amazon.com/cli/latest/reference/ec2/run-instances.html) và [create-security-group](https://docs.aws.amazon.com/cli/latest/reference/ec2/create-security-group.html) (DryRun, TagSpecifications).
- [RunInstances idempotency](https://docs.aws.amazon.com/ec2/latest/devguide/ec2-api-idempotency.html).
- [SSM Agent và HTTPS outbound](https://docs.aws.amazon.com/systems-manager/latest/userguide/troubleshooting-ssm-agent.html).
- [Terminate instance](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/terminating-instances.html).
