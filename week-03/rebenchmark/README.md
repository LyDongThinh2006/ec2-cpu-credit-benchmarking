# Bổ sung tuần 3 – chạy lại 2 lượt cho mỗi case

Sinh viên Lý Đông Thịnh, MSSV 24110337. Yêu cầu GVHD: 2 lần chạy lại **mới** của từng case (8 Command ID mới), lưu CSV/JSON/log/ảnh SSM, tính độ biến động và chỉ kết luận sau khi có số liệu. Không xóa hoặc thay thế minh chứng tuần 1–3 đã được GVHD đối chiếu.

**Cập nhật ngày 26/12/2026:** Sinh viên đã hoàn thành 8/8 lượt mới. Xem [kết quả và khuyến nghị cập nhật](RESULTS.md) và [minh chứng](../../evidence/week-03/rebenchmark/README.md). Các bước bên dưới được giữ để tái lập, không phải yêu cầu chạy thêm. Round 1 được xác minh lại sau gián đoạn runner; Round 2 tự động dừng thành công.

## Thiết kế
- Tái sử dụng nguyên văn nội dung week-02/ssm-command.txt và scripts/export-cloudwatch.py (vendor/). Script chỉ thay dòng CASE và thêm marker REBENCHMARK_ROUND. SHA-256 source được lưu.
- Mỗi lần: stress-ng low 2 worker, sqrt, CPU 10%, 300 giây; sysbench 2 threads, prime 20000, 60 giây; stress-ng high 2 worker, sqrt, CPU 100%, 600 giây. Không cài lại công cụ nếu đã có.
- 4 máy cũ, 2 vCPU/máy, us-east-1. Mỗi đợt tạo 4 lệnh SSM độc lập; dừng từng máy ngay khi lệnh kết thúc hoặc gặp lỗi. Giữ 4 volume gp3 12 GiB cho tới tuần cuối. Không tạo máy, IAM, S3, Security Group, dashboard trả phí, EIP hoặc public SSH.
- Trình kiểm tra bắt buộc đủ account, Instance ID, type, tag, mode T3, LabInstanceProfile, IMDSv2, basic monitoring, SG không inbound, 4 gp3 volume; các máy phải Stopped và không có instance ngoài đề tài đang hoạt động trong region. Tổng EBS trong us-east-1 phải <=100 GiB. Kiểm tra riêng us-west-2 nếu từng sử dụng.
- Ngân sách/time Lab do sinh viên kiểm tra. Chỉ dùng nếu còn ít nhất khoảng 90 phút trong phiên và ngân sách đủ. Ước lượng tham khảo theo giá trong phân tích cũ: hai đợt mỗi đợt 30 phút/máy ~0,2642 USD compute; chưa gồm surplus, EBS, IPv4, API và các phí khác, không phải hóa đơn. Không chạy thêm để cố làm cạn CPU Credit.
- T3 có thể có credit khác nhau sau stop/start. Ghi nhận mẫu đầu, mẫu trước benchmark (nếu có) và timestamp, không giả định starting credits bằng nhau. Không coi hai lượt là kiểm định thống kê.

## 1. Trước khi Start Lab
Trên Mac, mở thư mục gốc repo (chứa week-02, week-03, evidence). Giải nén EC2_Tuan_3_Chay_Lai.zip vào repo. Gói chỉ thêm week-03/rebenchmark và evidence/week-03/rebenchmark. Để các ảnh mới vào evidence/week-03/rebenchmark/screenshots:
 
    mkdir -p evidence/week-03/rebenchmark/screenshots

## 2. Start Lab
AWS Academy > Learner Lab > Start Lab. Chờ dấu AWS xanh, kiểm tra ngân sách/thời gian. Chụp 01-lab-start-budget (không mở AWS Details credentials). Click AWS > console > region N. Virginia (us-east-1).
EC2 > Instances. Kiểm tra đúng 4 máy benchmark (ID ở dưới), nếu Lab đã tự start thì chọn đúng 4 máy thuộc đề tài và Stop instance; chờ Stopped. Không stop máy không thuộc mình. Chụp 02-ec2-before. Không sửa mode, role, mạng. Nếu ID khác, liên hệ trước khi làm.

| Case | Instance ID | Type/mode |
|---|---|---|
| t3-standard | i-0c8e45e0a399bd9d7 | t3.medium Standard |
| t3-unlimited | i-00a914733efd4537f | t3.medium Unlimited |
| m5-large | i-00ec27e9ec66ca32b | m5.large |
| c5-large | i-0d2152d74892424b9 | c5.large |

## 3. CloudShell
Mở icon CloudShell trên thanh Console > môi trường mặc định (không tạo VPC environment), region us-east-1. Actions > Upload file > chọn ZIP gốc EC2_Tuan_3_Chay_Lai.zip. Chạy:

    mkdir -p "$HOME/week3-repeat"
    python3 -m zipfile -e "$HOME/EC2_Tuan_3_Chay_Lai.zip" "$HOME/week3-repeat"
    cd "$HOME/week3-repeat"
    aws --version
    python3 --version
    date -u
    python3 week-03/rebenchmark/rebenchmark.py check

Chụp 03-preflight, có Account ID, Region, UTC và PREFLIGHT PASS. Nếu FAIL, không dùng --execute; gửi lỗi và kiểm tra 4 máy Stopped. Không sửa quyền, không vô hiệu kiểm tra.

## 4. Đợt 1
Trong CloudShell ở week3-repeat:

    python3 week-03/rebenchmark/rebenchmark.py run --round 1 --execute

Lệnh chỉ start 4 máy cũ và gọi SSM nếu EC2 status checks OK và node Online. 4 workers chạy song song. Không đóng CloudShell trong lúc chạy. EC2 Console (tab khác): kiểm tra 4 Running; SSM > Run Command > Command history: comment Week3 round-01. Có 4 ID mới. Chụp 04-r1-running và 05-r1-ssm-history (có thể chụp khi Success).
Khi lệnh kết thúc, script yêu cầu Stop máy đó và xác nhận Stopped. Không đợi metrics mới stop. Nếu báo lỗi hoặc phiên mất, lập tức xem EC2 và Stop đúng 4 máy (không Force stop). Ctrl+C yêu cầu script hủy và cố stop; không coi là chắc chắn nếu console chưa xác nhận.

Kết quả phải hiển thị round-01 SUCCESS + STOPPED 4 /4. Chụp 06-r1-execution; EC2 > Instances chụp 07-r1-stopped. Chạy:

    python3 week-03/rebenchmark/rebenchmark.py status

Chỉ tiếp tục khi tất cả Stopped. SSM > Command history, mở từng command có đúng round-01, Target instance > Output. Chụp 08-r1-t3-standard, 09-r1-t3-unlimited, 10-r1-m5, 11-r1-c5. Ảnh phải hiện Command ID, Instance ID, Success và stdout cuối BENCHMARK_STATUS=success (nếu không vừa một ảnh, chụp thêm file -output). Giữ toàn bộ ảnh thật; không chỉnh nội dung.

## 5. Xuất dữ liệu đợt 1
Sau khi máy dừng, chờ CloudWatch ghi metric (thường 5–15 phút; có thể lâu hơn). Không start lại máy để chờ.

    python3 week-03/rebenchmark/rebenchmark.py collect --round 1

Chỉ khi COLLECTED 4/4 mới được coi đủ dữ liệu. Nếu WAIT, INCOMPLETE hoặc báo thiếu metric bắt buộc, chờ đúng thời điểm UTC mà script báo, chạy lại cùng lệnh sau 5–10 phút khi EC2 vẫn Stopped. Không sửa CSV/JSON, không điền 0. Chụp 12-r1-collected. Script dùng 300 giây/bucket, CPUUtilization Average, CreditBalance Average, CreditUsage Sum; surplus của Unlimited nếu có. Query window thêm 1 bucket trước/sau, thời gian UTC lưu metadata. Lệnh collect có thể chạy lại để cập nhật dữ liệu charge đến muộn.

## 6. Đợt 2
Không dùng lại Command ID đợt 1. Script bắt buộc đủ 4 đợt 1 thành công, và khoảng thời gian truy vấn không chồng. Nếu gặp thông báo next allowed UTC, **giữ máy Stopped** rồi chờ, không sửa thời gian. Sau đó:

    python3 week-03/rebenchmark/rebenchmark.py run --round 2 --execute

Lặp các bước giám sát như trên. Chụp 13-r2-running, 14-r2-ssm-history, 15-r2-execution, 16-r2-stopped, 17-r2-t3-standard, 18-r2-t3-unlimited, 19-r2-m5, 20-r2-c5. Đợi đủ metric, chạy:

    python3 week-03/rebenchmark/rebenchmark.py collect --round 2
    python3 week-03/rebenchmark/rebenchmark.py collect --round 1
    python3 week-03/rebenchmark/rebenchmark.py status

Cả hai round phải COLLECTED 4/4, status 4/4 từng round và 4 máy Stopped. Chụp 21-r2-collected-status. Truy vấn lại đợt 1 giúp nhận diện charged metric cập nhật chậm; 0 trong cửa sổ quan sát không phải hóa đơn.

## 7. CloudWatch Console và ảnh
CloudWatch > Metrics > Classic metrics > EC2 > Per-Instance Metrics. Chọn khoảng Custom theo UTC từ BENCHMARK_START_UTC đầu đợt 1 đến QUERY_END cuối đợt 2 trong metadata. Chọn theo Instance ID, từng ID riêng (không gõ hai ID vào cùng ô Search).
22-cpu-credit-balance: chọn đúng CPUCreditBalance của 2 T3, Average, 5 minutes.
23-cpu-credit-usage: cùng 2 T3, CPUCreditUsage, Sum, 5 minutes.
24-cpu-utilization: 4 case, CPUUtilization, Average, 5 minutes.
25-surplus-charged: T3 Unlimited, CPUSurplusCreditsCharged, Sum, 5 minutes (nếu không có điểm, ảnh thể hiện đúng No data; ghi chú, không tạo giá trị 0).
26-cost-before-end: Console Home Cost and usage. Đây là chi phí tháng của account, không phải hóa đơn project.
Ảnh cần region, account ID và thời gian; nếu thiếu account/time trên một màn hình, kèm ảnh preflight và phần timestamp cùng phiên.

## 8. Tải dữ liệu về trước khi End Lab
Ở CloudShell:

    cd "$HOME/week3-repeat"
    ls evidence/week-03/rebenchmark/round-01
    ls evidence/week-03/rebenchmark/round-02
    python3 -c 'import shutil; print(shutil.make_archive("evidence_week3_repeat","zip",".","evidence/week-03/rebenchmark"))'
    ls -lh evidence_week3_repeat.zip

Actions > Download file > nhập week3-repeat/evidence_week3_repeat.zip. Lưu Mac. Kiểm tra file tải về có 2 round, mỗi round có benchmark-summary.csv, logs/, cloudwatch/, attempts/. Chụp 27-download-ready. Không upload ZIP nguyên lên GitHub.
EC2 > Instances: kiểm tra 4 Stopped. Chụp 28-ec2-final. Quay lại trang AWS Academy Learner Lab > End Lab > xác nhận Yes/End (tùy giao diện). Chờ Lab thực sự kết thúc: chấm trạng thái đỏ/không active hoặc thông báo kết thúc. Chụp 29-end-lab-confirmation và 30-end-lab-ended. Không chỉ chụp nút End Lab trước khi bấm. Nếu không hiện thông báo cuối, ảnh trang sau khi xác nhận kèm thông tin thời gian. EBS còn tồn tại sẽ có chi phí lưu trữ; tuần 4 dọn tài nguyên sau khi thu thập đủ dữ liệu.

## 9. Phân tích trên Mac
Từ repo gốc, giải nén ZIP dữ liệu thực đã tải (nếu nằm Downloads):

    unzip -o "$HOME/Downloads/evidence_week3_repeat.zip" -d .

Không ghi đè evidence/week-02 hoặc evidence/week-03/analysis cũ. Ảnh Mac đã lưu trong screenshots/ phải còn nguyên. Nếu venv tuần 3 có matplotlib thì kích hoạt; nếu không:

    python3 -m venv .venv-week3-repeat
    source .venv-week3-repeat/bin/activate
    python -m pip install matplotlib
    python -m unittest discover -s week-03/rebenchmark/tests -v
    python week-03/rebenchmark/analyze_repeats.py

Kết quả mong đợi: PASS: 8 real runs ... Chụp 31-local-analysis-tests (không lấy số dự kiến làm kết quả). Script yêu cầu đúng 8 ID, 4 case mỗi round, log Success và code 0, timestamps, cả 3 metric bắt buộc, kiểm tra CSV/JSON, thời gian và source hash. Nếu không đủ, BLOCKED, không lấy output cũ/mẫu để nộp. Dữ liệu test chỉ trong temp, không phải bằng chứng AWS.
Thư mục comparison sinh ra: per-run.csv, variability.csv, aligned-cloudwatch.csv, source-sha256.txt, 4 PNG, findings.md. Biến động = (max-min)/mean*100%. Xem CPU model/version và credit trước mỗi lần. Không tuyên bố fixed đã chứng minh hiệu năng mọi workload; chỉ có CPU ngắn. Chốt nhận xét theo kết quả thật.

## 10. Commit và nộp lại
Kiểm tra tên và nội dung không có credentials, private key, token, URL ký tạm; Account ID/region/timestamp theo yêu cầu GVHD. Lưu ảnh và log thực. Gửi findings.md, per-run.csv, variability.csv và evidence nếu cần kiểm tra trước khi sửa báo cáo. Đừng nộp bản mẫu. Tính số giờ bổ sung thực tế (không tự bịa giờ).

    git status
    git add week-03/rebenchmark evidence/week-03/rebenchmark
    git diff --cached --stat
    git commit -m "Repeat all four EC2 cases twice and compare variability"
    git -c http.postBuffer=10485760 -c http.version=HTTP/1.1 push origin main
    git rev-parse HEAD
    git ls-remote origin refs/heads/main
    git show -s --format='%H %ci %s' HEAD

So sánh 2 commit ID local/remote. Nộp commit đúng thời gian thực tế, không backdate. Cập nhật report Markdown trên website, liên kết repo/commit/evidence, số giờ, AI 5 ô và kế hoạch tuần 4. Không đính kèm ZIP/DOCX.

## Nếu xảy ra vấn đề
- Preflight báo account/ID/mode khác: dừng, gửi thông báo. Không tự tạo máy mới, không chỉnh mode hoặc mở SSH.
- Máy SSM Offline: kiểm tra EC2 status, LabInstanceProfile và mạng như tuần 2. Script sẽ cố stop nếu không Online trong 7 phút. Không mở inbound.
- Nếu run có một hoặc nhiều case failed: status + kiểm tra máy Stopped, xử lý lỗi, rồi chạy lại cùng run --round N --execute. Script chỉ gửi case chưa có lượt thành công, không lặp lại case đã Success. Giữ failed log thật.
- Nếu CLI send-command bị từ chối nhưng Console có quyền: sau khi tất cả máy Stopped và kiểm tra preflight PASS, tạo payload bằng:
 
      python3 week-03/rebenchmark/rebenchmark.py payload --round 1 --case t3-standard

  Sao chép nguyên văn stdout, EC2 > Start đúng một máy, đợi status OK/SSM Online; SSM > Run Command > AWS-RunShellScript > Commands dán payload đầy đủ, Execution Timeout 1800; Targets > chọn đúng 1 máy, bỏ S3/CloudWatch Logs output. Bấm Run. Chờ Success, chụp ảnh và Stop ngay. Ghi Command ID thật. Khi tất cả 4 Stopped:
 
      python3 week-03/rebenchmark/rebenchmark.py register-manual --round 1 --case t3-standard --command-id COMMAND_ID_THAT

  Lệnh này xác minh payload từ SSM API và log thật, không giả timestamp stop. Thay CASE/round/Command ID tương ứng. Trước round 2 thực hiện check --round 2; nếu bị chặn, đợi. Nếu register-manual bị từ chối quyền hoặc payload không khớp, giữ log/ảnh và hỏi trợ giúp, không chỉnh manifest. Không chạy lại một command đang chạy.
- Emergency: EC2 Console chọn đúng 4 instance Name benchmark-... > Instance state > Stop instance; đợi Stopped. Không terminate. CloudShell mất session thì ưu tiên stop, sau đó liên hệ hỗ trợ để giữ log, không chạy lại mù.
- Nếu không tải được CloudShell hoặc thiếu thời gian/tiền Lab, giữ tài nguyên stopped, báo GVHD phần chưa làm thay vì tạo dữ liệu.

## Tài liệu
- https://docs.aws.amazon.com/cli/latest/reference/ssm/send-command.html
- https://docs.aws.amazon.com/systems-manager/latest/APIReference/API_GetCommandInvocation.html
- https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/viewing_metrics_with_cloudwatch.html
- https://docs.aws.amazon.com/cloudshell/latest/userguide/working-with-aws-cloudshell.html
