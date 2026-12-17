# Tuần 2 – Benchmark EC2

Sinh viên: Lý Đông Thịnh (24110337) – Điện toán đám mây

## Kết quả đã thực hiện

Ngày 18/12/2026 (giờ Việt Nam), cả bốn trường hợp benchmark đã chạy thành công trên AWS Learner Lab tại us-east-1. Dữ liệu gốc, log SSM, CSV CloudWatch và ảnh chụp được lưu ở [evidence/week-02](../evidence/week-02/README.md). Xem [kết quả thực nghiệm](results.md) để đối chiếu số liệu. Mọi instance được xác nhận ở trạng thái Stopped trong ảnh cuối phiên.

Các mục dưới đây là hướng dẫn tái thực hiện bài đo. Các giá trị ID minh họa phải được thay bằng ID thực tế khi chạy lại.

## Mục tiêu

Chạy sysbench và stress-ng trên t3.medium (Standard và Unlimited), m5.large, c5.large; thu thập log, CSV và ảnh CloudWatch. Kết quả chỉ có sau khi thực hiện trên AWS Learner Lab. Không dùng số liệu trong các unit test làm minh chứng.

## 1. Chuẩn bị trước khi Start Lab

- Giải nén gói. Chép thư mục `week-02/` và `evidence/week-02/` vào repo hiện tại, giữ nguyên tất cả file tuần 1.
- Mở `week-02/ssm-command.txt` bằng VS Code/IntelliJ/TextEdit plain text để sẵn sàng sao chép.
- Đọc `scripts/`: `setup.sh` cài công cụ; `benchmark-stress.sh` tạo tải; `benchmark-sysbench.sh` đo events/s và latency; `run-benchmark.sh` kiểm tra cấu hình rồi chạy lần lượt; `export-cloudwatch.py` đọc SSM log và CloudWatch để xuất CSV.
- `ssm-command.txt` chứa chính các shell script trên, duy nhất thay dòng CASE trước mỗi lần chạy. Đây là cách đưa code vào EC2 qua SSM mà không phải clone repo hoặc mở SSH.
- Thực hiện lần lượt 4 trường hợp. Không tạo cùng lúc cả 4 instance.

| CASE | Name (EC2) | Instance type | Credit mode |
|---|---|---|---|
| t3-standard | benchmark-t3-standard | t3.medium | Standard |
| t3-unlimited | benchmark-t3-unlimited | t3.medium | Unlimited |
| m5-large | benchmark-m5 | m5.large | Không áp dụng |
| c5-large | benchmark-c5 | c5.large | Không áp dụng |

Kịch bản mỗi instance: stress-ng 2 worker, tải mục tiêu 10% trong 300 giây; sysbench CPU 2 threads, prime 20000 trong 60 giây; stress-ng 2 worker, tải mục tiêu 100% trong 600 giây. Chỉ dùng CPU, không stress disk/memory. Tổng thời gian đo khoảng 16 phút, cộng khởi tạo/cài đặt. Mức tải mục tiêu có thể không đạt nếu T3 Standard cạn credit.

## 2. Khởi động Learner Lab

1. Đăng nhập AWS Academy, vào Learner Lab, Start Lab.
2. Chờ chấm AWS xanh, bấm chữ AWS để mở Console (cho phép pop-up nếu bị chặn).
3. Kiểm tra region N. Virginia (us-east-1), ngân sách và thời gian còn lại. Chụp ảnh trạng thái.
4. EC2 -> Instances: xem có máy từ buổi trước tự khởi động lại hay không. Dừng các máy thử nghiệm của mình không sử dụng. Không xóa tài nguyên mặc định.
5. Mở CloudShell từ AWS Console bằng icon terminal. Chọn môi trường CloudShell mặc định (không tạo VPC environment). Nếu mở dạng panel, mở ra tab CloudShell đầy đủ để sử dụng Actions -> Upload/Download file.
6. Trong CloudShell:
   ```bash
   aws --version
   python3 --version
   aws sts get-caller-identity --region us-east-1
   mkdir -p "$HOME/ec2-week2/evidence/week-02"
   ```
   Chụp phần kết quả account/region nếu cần, KHÔNG mở/chụp AWS Details chứa credentials. Không cần cấu hình AWS Access Key trong CloudShell.
7. CloudShell -> Actions -> Upload file: chọn file `week-02/scripts/export-cloudwatch.py` trên máy Mac. File sẽ ở thư mục home; kiểm tra bằng:
   ```bash
   ls -l "$HOME/export-cloudwatch.py"
   python3 "$HOME/export-cloudwatch.py" --help
   ```
   Nếu CloudShell không được cấp quyền, dùng phương án CLI local ở mục 9.

## 3. Tạo EC2 đầu tiên: t3-standard

EC2 -> Instances -> Launch instances:

| Mục | Giá trị |
|---|---|
| Name | benchmark-t3-standard |
| AMI | Ubuntu Server 24.04 LTS, Quick Start, x86_64 (không chọn Ubuntu Pro/Marketplace) |
| Instance type | t3.medium |
| Key pair | vockey có sẵn ở us-east-1 (không tải/commit private key) |
| VPC, subnet | dùng VPC và public subnet đã kiểm tra tuần 1 |
| Auto-assign public IP | Enable (để SSM và apt truy cập Internet qua IGW) |
| Firewall | Select existing security group -> ec2-benchmark-sg |
| Security group | không inbound; outbound cho phép kết nối SSM HTTPS và tải package |
| Configure storage | 12 GiB gp3, mặc định IOPS/throughput, Delete on termination |
| Advanced details -> IAM instance profile | LabInstanceProfile |
| Credit specification | Standard (T3; chọn đúng trước khi chạy) |
| Detailed CloudWatch monitoring | Disable/basic monitoring |
| Metadata | bật endpoint, IMDSv2 required |
| Purchasing option | On-Demand, không Spot |
| Number of instances | 1 |

Thêm tags Project và Owner giống tuần 1, áp dụng cho Instance và Volume nếu giao diện cho phép. Không tạo IAM role/user mới, NAT Gateway, Elastic IP hoặc security group mở cổng 22.

Bấm Launch instance. Chờ Running và status checks đạt, ghi Instance ID. Trong EC2, kiểm tra Credit specification (trong Details hoặc Actions -> Instance settings -> Modify credit specification; chỉ xem/chọn nếu cần).
Có thể xác minh bằng CloudShell:

```bash
aws ec2 describe-instance-credit-specifications --region us-east-1 --instance-ids i-THAY_ID_THAT
```

Chụp cấu hình instance và credit mode (Account ID, region và thời gian). Không đặt mode mặc định toàn account. Không dùng ID mẫu làm ID thật.
Các lần chạy sau lặp lại với tên/type/mode trong bảng và cùng AMI/subnet/AZ, nếu có capacity. Ghi rõ nếu không tạo được instance đúng cấu hình, không tự thay bằng loại khác.

## 4. Gửi lệnh Systems Manager

1. Tìm Systems Manager trong ô Search trên AWS Console -> Run Command -> Run command.
2. Chọn document `AWS-RunShellScript` (Amazon-owned). Mục Command parameters -> Commands: dán TOÀN BỘ nội dung `week-02/ssm-command.txt`.
3. Chỉ chỉnh dòng CASE cho đúng máy đang chọn. Lần đầu để `CASE=t3-standard`. Khi dùng t3-unlimited, thay `CASE=t3-unlimited`, tương tự m5-large/c5-large. Giữ nguyên thời lượng và tham số test.
4. Execution Timeout (giây) đặt 1800 nếu có ô này. Timeout gửi lệnh (delivery) có thể giữ mặc định, không nhầm với execution timeout.
5. Targets -> Choose instances manually -> chọn đúng 1 Instance ID. Nếu không thấy instance, đợi nó Online trong Systems Manager/Fleet Manager; kiểm tra LabInstanceProfile, SSM Agent và mạng. Không mở SSH công cộng.
6. Output options: không cần bật S3 hoặc CloudWatch Logs output. Đây là log SSM, không phải EC2 metrics; CloudWatch EC2 basic metrics vẫn có.
7. Bấm Run. Ghi Command ID và Instance ID; xem Command history/Output. Đợi khoảng 16 phút + cài đặt; tuyệt đối không gửi lại lệnh khi lệnh cũ đang chạy.
8. Khi Status = Success và stdout có BENCHMARK_STATUS=success, ghi Command ID, thời gian BENCHMARK_START_UTC, BENCHMARK_END_UTC. Chụp ảnh trang trạng thái và từng phần output sysbench/stress-ng. Stdout ngắn; SSM API/Console có giới hạn độ dài. Không chụp token/credentials.
9. Nếu Failed/TimedOut: lưu lỗi thực tế và dừng máy. Không tính là benchmark thành công. Nếu cần kiểm tra lại, xử lý nguyên nhân trước.

**Ngay khi lệnh kết thúc, dừng EC2: EC2 -> Instances -> chọn đúng máy -> Instance state -> Stop instance.** Không đợi CloudWatch có dữ liệu mới dừng, kể cả khi script thất bại. Chụp trạng thái Stopped. Có thể xem lại output Run Command trên Console sau khi dừng.

## 5. Lấy log và CSV trên CloudShell (không cần bật lại EC2)

Ở CloudShell đã upload script, nhập đúng CASE, Instance ID và Command ID thật. Ví dụ cú pháp dưới đây, thay cả hai chuỗi placeholder:

```bash
python3 "$HOME/export-cloudwatch.py" \
  --case t3-standard \
  --instance-id i-THAY_ID_THAT \
  --command-id THAY_COMMAND_ID_THAT \
  --region us-east-1 \
  --evidence-dir "$HOME/ec2-week2/evidence/week-02"
```

- T3 Unlimited dùng `--case t3-unlimited`; M5 dùng `--case m5-large`; C5 dùng `--case c5-large`.
- Script lấy log thực qua SSM GetCommandInvocation, đọc timestamp UTC rồi truy vấn metric CloudWatch (AWS/EC2, InstanceId) bằng GetMetricData. Không cần cài boto3 hoặc tự cấu hình key.
- 5 phút/điểm: CPUUtilization Average; T3 CPUCreditBalance Average, CPUCreditUsage Sum; Unlimited thêm surplus balance/charged (nếu AWS có phát sinh dữ liệu).
- Nếu có ít hơn 2 điểm của metric bắt buộc trong cửa sổ giao với bài đo, script báo chưa đủ dữ liệu. Đợi 5–10 phút hoặc lâu hơn nếu AWS cập nhật trễ, chạy lại cùng lệnh trong lúc EC2 vẫn Stopped. Không sửa CSV, không tự điền điểm bằng 0.
- Khi CSV và benchmark-summary.csv xuất được, mở/xem (ví dụ `ls -R "$HOME/ec2-week2/evidence/week-02"`) rồi giữ nguyên dữ liệu thô. JSON raw được lưu để đối chiếu. CSV có cột overlaps_benchmark để đánh dấu bucket 5 phút giao thời gian đo. Trung bình CPU tính từ các bucket này (có thể lẫn thời gian cài đặt/stop ở hai đầu). Credit trước/sau là các mẫu đầu/cuối thực tế được truy vấn, không phải giá trị chính xác tại từng giây.
- Nếu CLI đọc SSM bị AccessDenied nhưng Console có stdout đầy đủ, copy stdout thật vào file text (không chỉnh kết quả), upload lên CloudShell rồi thêm `--manual-log "$HOME/ten-log-that.txt"`. Vẫn phải cung cấp Command ID và lấy metric thật qua CloudWatch. Nếu CloudWatch bị từ chối quyền, lưu lỗi, thử console nếu có quyền download data và hỏi GVHD; không đổi role và không tạo dữ liệu giả.

## 6. Chụp CloudWatch

CloudWatch Console -> Metrics -> Classic metrics (giao diện cũ: All metrics) -> EC2 -> Per-Instance Metrics. Tìm đúng Instance ID. Chọn khoảng thời gian Custom, dùng UTC để khớp log (UTC+7 là giờ Việt Nam).

- CPUUtilization cho cả 4 trường hợp: Average, 5 minutes.
- CPUCreditBalance cho 2 T3: Average, 5 minutes.
- CPUCreditUsage cho 2 T3: Sum, 5 minutes.
- CPUSurplusCreditBalance (Average) / CPUSurplusCreditsCharged (Sum) của T3 Unlimited nếu có dữ liệu. Kiểm tra thêm thời điểm dừng vì có thể phát sinh surplus charge khi dừng. Không có dữ liệu không đồng nghĩa với 0.

Chụp ảnh từng nhóm metric, thể hiện Instance ID, trục thời gian, statistic, region và Account ID. Nếu Account ID không hiện trong cùng ảnh, chụp một ảnh xác định account/region cùng phiên. Không cắt dấu thời gian, không chỉnh ảnh để giả minh chứng. Mac: Shift+Command+4 hoặc Shift+Command+5, lưu file vào evidence/week-02/screenshots/.

## 7. Lặp lại cho 3 instance còn lại

Chạy một case mỗi lần; xác nhận máy cũ Stopped trước khi Launch máy kế tiếp. Không cần xóa rồi tạo lại trong lúc chờ metric. Nếu Lab hết giờ hoặc phiên sau Start Lab, kiểm tra ngay vì máy stopped có thể được tự khởi động. Nếu cần giữ máy cho tuần 3, chỉ giữ khi có lý do; nếu không cần thì terminate đúng tài nguyên benchmark sau khi tải log/CSV và ảnh về máy, kiểm tra volume không còn cần dùng đã bị xóa. Không xóa VPC, SG, S3 hoặc tài nguyên mặc định tuần 1.

Khi hoàn thành 4 lần, trên CloudShell đóng gói **chỉ** thư mục evidence, không gói toàn thư mục home:
```bash
cd "$HOME/ec2-week2"
python3 -c 'import shutil; shutil.make_archive("evidence_tuan_2","zip",".","evidence")'
ls -lh evidence_tuan_2.zip
```
CloudShell -> Actions -> Download file -> nhập `ec2-week2/evidence_tuan_2.zip`. Giải nén trên máy Mac và MERGE thư mục evidence/week-02 vào repo, giữ nguyên screenshots đã chụp. Không đưa cả file zip lên GitHub; đưa từng ảnh/log/CSV/JSON đã giải nén. Giữ zip cục bộ nếu muốn.

Kiểm tra file `evidence/week-02/benchmark-summary.csv` có đủ 4 case khác nhau, ghi nhận số lượt thực tế. Không xóa dòng chạy lại nếu muốn phân tích nhiều lượt, không chỉnh dữ liệu gốc. CSV thô riêng theo case/Command ID.

## 8. Nộp báo cáo và dọn tài nguyên

- Kiểm tra không còn instance benchmark Running, chụp danh sách trạng thái. Kiểm tra EBS, chi phí Lab; chờ số liệu billing cập nhật nếu cần. End Lab sau khi tải đủ minh chứng.
- Ước tính nhanh nếu mỗi case chạy 30 phút: 2 * 0.5 * 0.0416 + 0.5 * 0.096 + 0.5 * 0.085 ≈ 0.13 USD chỉ tiền compute On-Demand Linux us-east-1 (mức tham khảo, không phải chi phí thực; kiểm tra giá tại AWS Pricing Calculator). Chưa gồm EBS, public IPv4, surplus của T3 Unlimited, lưu dữ liệu, thuế hoặc phí khác. Lab có ngân sách và số liệu cập nhật trễ; không để máy chạy khi chưa dùng.
- Commit source code và evidence trong đúng tuần, không sửa lịch sử commit. Nếu GitHub web, Upload files theo đúng thư mục (không upload ZIP nguyên), hoặc Terminal chạy từ repo:
```bash
git status
git add week-02 evidence/week-02
git diff --cached --stat
git status
git commit -m "Complete week 2 EC2 benchmark and evidence"
git push
git log -1 --format='%H %ad %s' --date=iso
```
  Chỉ push khi đã rà soát tên file/nội dung không có thông tin bí mật. Nếu repo dùng branch khác, kiểm tra branch hiện tại; không force push.
- Copy link commit thật từ GitHub và link thư mục evidence/week-02 vào báo cáo Markdown. Ghi công việc, kết quả thực tế, số giờ thực hiện, kế hoạch tuần 3. Khai AI hỗ trợ đúng phần thực sự sử dụng; không đính kèm DOCX/ZIP/PDF vào báo cáo website.

## 9. Phương án dự phòng: AWS CLI trên Mac

Chỉ dùng nếu CloudShell không mở được/không tải được file.
Cài AWS CLI v2 từ trang chính thức: https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html . Cần Python 3.

Trong Lab AWS Details, nếu có AWS CLI credentials, sao chép các giá trị tạm thời vào profile riêng `[learnerlab]` trong `~/.aws/credentials` (không chụp màn hình credentials, không gửi qua chat/GitHub). Giữ nguyên các profile khác. Ví dụ hình thức file (thay bằng giá trị thật, không copy placeholder):

```ini
[learnerlab]
aws_access_key_id = ...
aws_secret_access_key = ...
aws_session_token = ...
```

```bash
chmod 600 ~/.aws/credentials
aws sts get-caller-identity --profile learnerlab --region us-east-1
```

Ở Terminal, cd vào thư mục gốc repo rồi chạy:

```bash
python3 week-02/scripts/export-cloudwatch.py \
  --case t3-standard \
  --instance-id i-THAY_ID_THAT \
  --command-id THAY_COMMAND_ID_THAT \
  --region us-east-1 --profile learnerlab
```

Khi session hết hạn, cập nhật credentials tạm thời. Xóa riêng block profile learnerlab khi không còn cần, không xóa cả file nếu có profile khác.

## 10. Kiểm thử và giới hạn

```bash
python3 -m unittest discover -s week-02/tests -v
```

Các fixture giả lập chỉ kiểm tra parser/CSV, không đưa vào báo cáo như kết quả đo. Bộ shell script đã được sử dụng trong bài đo tuần 2 qua AWS-RunShellScript. Log và dữ liệu thu được được lưu tại evidence/week-02; xem kết quả thực nghiệm ở trên. Nếu T3 còn credit nhiều, bài đo ngắn chưa chắc làm cạn credit. Không kéo dài bài đo chỉ để làm cạn. Các model CPU có thể khác dù cùng 2 vCPU.

Tài liệu AWS:
- https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/viewing_metrics_with_cloudwatch.html
- https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-credits-baseline-concepts.html
- https://docs.aws.amazon.com/systems-manager/latest/userguide/walkthrough-cli.html
- https://docs.aws.amazon.com/cloudshell/latest/userguide/getting-started.html
- https://docs.aws.amazon.com/cli/latest/reference/cloudwatch/get-metric-data.html
- https://calculator.aws/

## 11. Vẽ biểu đồ từ dữ liệu thật (không gọi AWS)

Biểu đồ trong evidence/week-02/derived được tạo sau khi xuất CSV bằng script plot-results.py. Chạy lại từ thư mục gốc repo nếu cần:

```bash
python3 -m pip install matplotlib
python3 week-02/scripts/plot-results.py --evidence-dir evidence/week-02
```

Các ảnh PNG này là biểu đồ phân tích từ dữ liệu đã đo, không phải ảnh chụp AWS Console. Hãy giữ cả ảnh console lẫn CSV/JSON gốc để GVHD kiểm tra.
