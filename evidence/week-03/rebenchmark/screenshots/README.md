# Danh mục ảnh minh chứng bổ sung tuần 3

Ảnh do sinh viên gửi từ phiên AWS/Mac ngày 26/12/2026; đổi tên để dễ tra cứu, không chỉnh sửa nội dung. Giữ ảnh sự cố Round 1 để minh bạch. Không có ảnh riêng của hộp thoại xác nhận End Lab; ảnh 30 thể hiện AWS đỏ và 00:00 sau phiên.

| Ảnh | Nội dung | Tệp gốc |
|---|---|---|
| [01-lab-start-budget](01-lab-start-budget.webp) | Learner Lab đang hoạt động, ngân sách hiển thị $1.1/$50 | image(20261226-132222).webp |
| [02-ec2-before](02-ec2-before.webp) | Bốn EC2 Stopped trước khi chạy | image(20261226-132226).webp |
| [03-preflight-1](03-preflight-1.webp) | CloudShell: kiểm tra môi trường, tài khoản, region, case đầu | image(20261226-132230).webp |
| [03-preflight-2](03-preflight-2.webp) | Preflight: T3 Unlimited, M5 | image(20261226-132234).webp |
| [03-preflight-3](03-preflight-3.webp) | Preflight: M5 và C5 | image(20261226-132238).webp |
| [03-preflight-4-pass](03-preflight-4-pass.webp) | PREFLIGHT PASS, SG không inbound, EBS 48 GiB | image(20261226-132241).webp |
| [04-r1-running](04-r1-running.webp) | Round 1: bốn EC2 Running, 3/3 checks passed | image(20261226-132246).webp |
| [05-r1-ssm-history](05-r1-ssm-history.webp) | Round 1: bốn lệnh SSM Success | image(20261226-132250).webp |
| [06-r1-execution-manual-registration](06-r1-execution-manual-registration.webp) | Đăng ký lại bốn SSM Command ID thật; status 4/4 success + stopped | image(20261226-132254).webp |
| [07-r1-stopped](07-r1-stopped.webp) | Round 1: bốn EC2 Stopped | image(20261226-132315).webp |
| [08-r1-t3-standard](08-r1-t3-standard.webp) | Round 1: SSM T3 Standard Success, response 0 | image(20261226-132259).webp |
| [09-r1-t3-unlimited](09-r1-t3-unlimited.webp) | Round 1: SSM T3 Unlimited Success, response 0 | image(20261226-132303).webp |
| [10-r1-m5](10-r1-m5.webp) | Round 1: SSM M5 Success, response 0 | image(20261226-132306).webp |
| [11-r1-c5](11-r1-c5.webp) | Round 1: SSM C5 Success, response 0 | image(20261226-132310).webp |
| [12-r1-collected](12-r1-collected.webp) | Round 1: COLLECTED 4/4 | image(20261226-132321).webp |
| [13-r2-running](13-r2-running.webp) | Round 2: bốn EC2 Running, đang initializing | image(20261226-132325).webp |
| [14-r2-ssm-history](14-r2-ssm-history.webp) | SSM history: cả 8 command Success | image(20261226-132332).webp |
| [15-r2-execution](15-r2-execution.webp) | Round 2: runner tự động stop 4/4, status cả hai round | image(20261226-132335).webp |
| [16-r2-stopped](16-r2-stopped.webp) | Round 2: 4 EC2 Stopped | image(20261226-132339).webp |
| [17-r2-t3-standard](17-r2-t3-standard.webp) | Round 2: SSM T3 Standard Success, response 0 | image(20261226-132417).webp |
| [18-r2-t3-unlimited](18-r2-t3-unlimited.webp) | Round 2: SSM T3 Unlimited Success, response 0 | image(20261226-132421).webp |
| [19-r2-m5](19-r2-m5.webp) | Round 2: SSM M5 Success, response 0 | image(20261226-132426).webp |
| [20-r2-c5](20-r2-c5.webp) | Round 2: SSM C5 Success, response 0 | image(20261226-132432).webp |
| [21-r2-collected-status-1](21-r2-collected-status-1.webp) | Thu thập lại CloudWatch Round 1 và Round 2 | image(20261226-132436).webp |
| [21-r2-collected-status-2](21-r2-collected-status-2.webp) | Round 2 COLLECTED 4/4, cả hai round 4/4, 4 EC2 Stopped | image(20261226-132440).webp |
| [22-cpu-credit-balance](22-cpu-credit-balance.webp) | CloudWatch CPUCreditBalance, Average, 5 phút, 2 T3 | image(20261226-132443).webp |
| [23-cpu-credit-usage](23-cpu-credit-usage.webp) | CloudWatch CPUCreditUsage, Sum, 5 phút, 2 T3 | image(20261226-132448).webp |
| [24-cpu-utilization](24-cpu-utilization.webp) | CloudWatch CPUUtilization, Average, 5 phút, 4 case | image(20261226-132453).webp |
| [25-surplus-charged](25-surplus-charged.webp) | CloudWatch CPUSurplusCreditsCharged, Sum, 5 phút, T3 Unlimited | image(20261226-132456).webp |
| [26-cost-before-end](26-cost-before-end.webp) | Console Home: chi phí tài khoản tháng hiện tại $1.14, forecast $1.40 | image(20261226-132502).webp |
| [27-download-ready](27-download-ready.webp) | ZIP evidence được tạo ở CloudShell, 103K | image(20261226-132505).webp |
| [28-ec2-final](28-ec2-final.webp) | Bốn EC2 Stopped trước khi kết thúc phiên | image(20261226-132509).webp |
| [30-end-lab-ended](30-end-lab-ended.webp) | Learner Lab AWS đỏ, 00:00 | image(20261226-132516).webp |
| [31-local-analysis-tests](31-local-analysis-tests.webp) | Mac: 11 tests OK; PASS 8 real runs, 41 metric rows, 82 source files | image(20261226-132520).webp |
| [extra-r1-runner-interrupted](extra-r1-runner-interrupted.webp) | Round 1: kiểm tra tiến trình không còn runner, 3 máy còn Running, C5 Stopped lúc 11:51:56 UTC | image(20261226-115214).webp |
