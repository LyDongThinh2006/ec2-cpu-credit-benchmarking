# Hướng dẫn thực hiện tuần 3 – AWS Learner Lab

Mục tiêu: kiểm tra lại monitoring, IAM, Security Group, EBS, S3, chi phí và trạng thái EC2; dùng dữ liệu benchmark có sẵn, **không tạo máy mới, không Start EC2 để chạy benchmark lại**. Nếu Lab tự khởi động các EC2 cũ, dừng ngay các máy của đề tài. Không thay đổi tài nguyên của Lab hay bài thực hành khác.

## A. Chuẩn bị trước khi Start Lab

1. Mở Terminal trên Mac, cd vào repo ec2-cpu-credit-benchmarking (gõ `cd ` rồi kéo thư mục repo từ Finder vào Terminal).
2. Kiểm tra `git status`; nếu đang có thay đổi chưa lưu, xử lý trước khi pull. Khi sạch, chạy `git pull --ff-only origin main`.
3. Giải nén gói ở thư mục gốc repo; nếu ZIP trong Downloads, tại repo chạy:
   ```bash
   unzip -n ~/Downloads/EC2_Benchmark_Tuan_3.zip
   ls week-03 evidence/week-03
   ```
   Hoặc giải nén bằng Finder, chép hai thư mục week-03 và evidence/week-03 vào repo đúng vị trí. Không thay evidence/week-02.
4. Đọc week-03/analysis.md, mở ảnh PNG trong evidence/week-03/analysis. Chạy lại các lệnh ở week-03/README.md trên Mac. Nếu chưa có Python 3, có thể cài từ python.org; nếu không kịp thì giữ biểu đồ đã tạo và ghi đúng việc chưa chạy lại.
5. Chụp ảnh Terminal sau khi chạy script và 7 kiểm thử nếu đã làm: `00-local-analysis-and-tests.jpg`. Đây là ảnh local, không phải AWS.
6. Chuẩn bị thư mục evidence/week-03/screenshots. Mac: Shift+Command+4 chụp vùng, Shift+Command+5 chụp cửa sổ/màn hình. Hiện đồng hồ trên menu bar; ảnh AWS giữ region và account nếu có thể, và lưu ảnh nhận diện account/region/time cùng phiên. Không chụp Credentials / AWS Details, private key, token; nếu ảnh chứa bí mật thì chụp lại, không đưa lên public repo.

## B. Start Lab và kiểm tra EC2 ngay

7. Vào AWS Academy → môn Learner Lab → Start Lab. Chờ chấm cạnh AWS xanh → bấm chữ AWS để mở Console; chọn Allow Pop-ups nếu trình duyệt chặn.
8. Chụp trang Learner Lab có ngân sách, trạng thái, thời gian nếu hiển thị: `01-lab-budget-before.jpg`. Nếu ngân sách chưa xuất hiện, ghi chú và chụp khi nó hiển thị. Không tự tính ngân sách đã tiêu nếu nhãn không rõ.
9. Trong AWS Console, góc trên bên phải chọn United States (N. Virginia) / us-east-1. Đây là region của benchmark tuần 2.
10. Tìm EC2 → Instances. Lọc Search theo tag Project = EC2-Benchmarking và Owner = 24110337. Có thể gõ từng Instance ID để đối chiếu:

    | Case | Name tuần 2 | Instance ID |
    |---|---|---|
    | T3 Standard | benchmark-t3-standard | i-0c8e45e0a399bd9d7 |
    | T3 Unlimited | benchmark-t3-unlimited | i-00a914733efd4537f |
    | M5 | benchmark-m5 | i-00ec27e9ec66ca32b |
    | C5 | benchmark-c5 | i-0d2152d74892424b9 |

11. Nếu instance thuộc đề tài là Running, tick đúng instance → Instance state → Stop instance → Stop. Đợi Stopped. Nếu Pending đợi có thể Stop; không Launch instance khác. Nếu đã Terminated hoặc không tìm được, không tạo lại; kiểm tra account/region và ghi nhận sự thật. Nếu gặp AccessDenied, chụp lỗi và không coi là đã dừng.
12. Chụp danh sách có Instance ID/Name, Instance type, Instance state: `02-ec2-states.jpg`. Nếu không tìm được tất cả, chụp kết quả bộ lọc và ghi các ID chưa tìm được. Nếu có máy của đề tài đang chạy ở us-west-2, xử lý tương tự; không dừng máy thuộc bài Lab khác.

## C. Chạy audit tự động trên CloudShell (chỉ đọc)

13. Trong Console bấm biểu tượng CloudShell (terminal), mở tab riêng nếu đang ở panel. Chọn region us-east-1, môi trường mặc định, không tạo VPC environment. Chờ prompt.
14. Gõ lệnh sau để xác nhận account/time:
   ```bash
   date -u
   date
   echo "Region: us-east-1"
   aws sts get-caller-identity --region us-east-1 --query Account --output text
   ```
   Chụp `03-account-region-time.jpg`. So sánh Account với ảnh tuần 2. Nếu khác, không kết luận các máy cũ đã xóa; ghi vào notes.md.
15. CloudShell → Actions → Upload file → Browse/Choose file → chọn file `week-03/scripts/audit_aws.py` trong repo trên Mac → Upload. File sẽ ở home. Không tải ZIP toàn repo.
16. Chạy:
   ```bash
   ls -l "$HOME/audit_aws.py"
   python3 "$HOME/audit_aws.py" --region us-east-1 --out-dir "$HOME/week3-audit"
   ```
17. Xem output: trạng thái 4 máy, mode T3 nếu truy vấn được, IAM profile, IMDSv2, Project/Owner, security group inbound, EBS gắn vào máy và truy vấn lịch sử CPUSurplusCreditsCharged. `not_returned` nghĩa là không được trả về, không đồng nghĩa Terminated. `AccessDenied` / FAILED là chưa kiểm tra được. Audit không quét toàn account. Chụp terminal `04-audit-results.jpg`; nếu phải cuộn, chụp thêm `04b-audit-results.jpg`.
18. Đóng gói kết quả thật:
   ```bash
   cd "$HOME"
   python3 -c 'import shutil; shutil.make_archive("week3-audit", "zip", ".", "week3-audit")'
   ls -lh "$HOME/week3-audit.zip"
   ```
19. CloudShell → Actions → Download file → nhập `week3-audit.zip` → Download. Giải nén trên Mac; copy đúng hai file audit.json và audit-summary.txt vào `evidence/week-03/aws-audit/`. Đọc trước khi commit, không commit file zip hoặc bí mật. Nếu CloudShell bị cấm, dùng Console để kiểm tra từng mục dưới đây; lưu ảnh lỗi thực, ghi không chạy được script. Không cần tạo IAM role, key, CloudShell VPC environment hoặc bật EC2 để sửa.

## D. Kiểm tra bảo mật và tài nguyên trên Console

20. EC2 → Instances → chọn T3 Standard nếu còn tồn tại → tab Details. Tìm IAM Role / IAM instance profile (tuần 2 dùng LabInstanceProfile/LabRole), Metadata options nếu thấy. Tab Tags: kiểm tra Project=EC2-Benchmarking và Owner=24110337. Chụp `05-iam-and-tags.jpg` (tách `05a-iam.jpg`, `05b-tags.jpg` nếu hai tab).
21. Nếu các tag thật sự thiếu và chắc chắn là tài nguyên của đề tài: tab Tags → Manage tags → Add tag → Project = EC2-Benchmarking, Owner = 24110337 → Save, chạy lại audit nếu muốn phản ánh trạng thái mới. Không đổi IAM hoặc IMDS của tài nguyên khác, không tạo user/role. Nếu không thấy instance, ghi không kiểm tra được.
22. EC2 → Network & Security → Security Groups. Tìm `ec2-benchmark-sg` (hoặc Group ID thật từ audit). Chọn đúng SG của đề tài → Inbound rules. Cấu hình dự kiến tuần 2 là không có inbound vì dùng SSM. Chụp `06-sg-inbound.jpg`. Nếu có inbound ngoài dự kiến, đối chiếu, không tự xóa khi chưa biết SG có dùng chung không.
23. Tab Outbound rules. Kiểm tra đường ra phục vụ SSM và tải package; outbound qua Internet không phải mở inbound. Chụp `07-sg-outbound.jpg`. Không chỉnh SG mặc định hay thêm SSH từ 0.0.0.0/0.
24. EC2 → Elastic Block Store → Volumes. Lọc theo Volume ID trong audit, hoặc kiểm tra volume gắn Instance ID của đúng đề tài. Xem Size, Volume type, State; tuần 2 cấu hình 12 GiB gp3 mỗi máy. Nếu cả 4 còn đủ thì dự kiến 48 GiB; ghi số thật, không suy từ giả định. Chụp `08-ebs-volumes.jpg`. Xem cả volume không gắn vào máy của đề tài nếu có. Không xóa volume không rõ owner. Volume vẫn tính phí khi instance Stopped.
25. S3 → Buckets → tìm bucket đã tạo tuần 1/được dùng lưu log SSM tuần 2. Mở bucket → Properties xem Region, Permissions → Block public access. Chụp `09-s3-block-public-access.jpg` nếu còn bucket của đề tài. Nếu bucket đã xóa hoặc bị từ chối quyền, ghi lý do hoặc chụp lỗi. Không bật public access và không mở log có credential. Có thể xem Objects để kiểm tra dung lượng/hạ tầng lưu trữ, không xóa log trước khi xác nhận còn bản sao.

## E. Kiểm tra CloudWatch và Systems Manager bằng dữ liệu lịch sử

26. Console → CloudWatch → Metrics → Classic metrics (giao diện của bạn chưa có "All metrics") → EC2 → Per-Instance Metrics. Chọn đúng region. Tìm Instance ID T3 Standard; tick CPUCreditBalance, bỏ các metric không liên quan. Tìm ID T3 Unlimited và tick CPUCreditBalance của máy đó. Tab Graphed metrics: Period = 5 minutes, Statistic = Average.
27. Time range → Custom → Absolute, chọn UTC nếu có. Start: 17/12/2026 18:40 UTC; End: 17/12/2026 20:05 UTC. Nếu giao diện dùng giờ Việt Nam thì tương ứng 18/12 01:40–03:05. Đây là hai bài đo diễn ra khác thời điểm. Chụp đồ thị có hai ID, legend, statistic/period, time range và region: `10-cloudwatch-credit-balance.jpg`. Có thể chụp 2 ảnh riêng nếu không chọn chung được. Không tạo metric mới nếu không tìm thấy; xem CSV và biểu đồ đã có, ghi tình trạng truy vấn thật.
28. Đổi sang CPUCreditUsage cho 2 T3, Statistic = Sum, Period = 5 minutes, cùng khoảng giờ. Chụp `11-cloudwatch-credit-usage.jpg`. Lưu ý tuần 2 ảnh Unlimited từng chọn Average, tuần này chọn Sum để khớp CSV.
29. Tùy chọn nếu có thời gian: bỏ metric credits, tick CPUUtilization của cả 4 Instance ID, Average / 5 minutes, UTC 17/12 18:40–21:15. Chụp `12-cloudwatch-cpu.jpg`. Đồ thị console là thời gian UTC thật; đồ thị Week 3 PNG căn chỉnh tương đối để so sánh các lượt chạy.
30. Systems Manager → Run Command → Command history. Tìm Command ID `c6c99dc6-fc34-4820-aace-48897b13f269` (T3 Standard) hoặc `0508a041-076f-450f-86d5-fbd997e7f36b` (Unlimited); xem Success nếu còn lịch sử. Chụp `13-ssm-history.jpg`. Nếu không còn dữ liệu, không gửi Run command mới; ảnh tuần 2 và SSM JSON vẫn là minh chứng lần chạy gốc.

## F. Chi phí, dừng tài nguyên và End Lab

31. Quay về trang Learner Lab, xem ngân sách và phần đã tiêu (nếu có). Chụp `14-lab-budget-after.jpg` trước khi End Lab hoặc sau End Lab nếu trang vẫn hiển thị. Giá hiển thị có thể cập nhật trễ và bao gồm bài Lab khác trong cùng account. Nếu được quyền Billing/Cost Explorer thì chỉ xem, không bật tính năng báo cáo trả phí. Không xem được ghi rõ, không ghi $0 nếu không có bằng chứng.
32. EC2 → Instances, kiểm tra lần cuối tất cả máy của đề tài đều Stopped/Terminated hoặc ghi ngoại lệ. Chụp `15-final-ec2-state.jpg`. Nếu cần giữ lại cho demo tuần 4, giữ Stopped với lý do và lưu ý EBS vẫn tính phí. Nếu chắc chắn không cần dùng lại và đã sao lưu đầy đủ, có thể Terminate từng máy đúng của đề tài sau khi xác nhận; kiểm tra EBS còn sót. Không terminate/xóa tài nguyên dùng chung hoặc mặc định.
33. Trước End Lab đảm bảo đã download audit và ảnh. Learner Lab → End Lab → xác nhận. Không chờ tới tuần sau mới dừng. Nếu ngân sách cập nhật sau khi kết thúc, ghi lại khi xem được.
34. Tạo file `evidence/week-03/aws-audit/notes.md`, ghi thực tế (không chép nguyên các ví dụ):
    - Ngày/giờ, account dùng có khớp tuần 2, region.
    - Các ID và trạng thái quan sát được; có dừng máy nào không.
    - Tình trạng tags, IAM, IMDS, inbound/outbound, EBS (tổng GiB các volume của đề tài xác định được), S3.
    - Metric lịch sử có đọc được không, kết quả charged credits nếu có; không quy đổi thành hóa đơn.
    - Số ngân sách/chi phí **thực sự hiển thị** và nhãn của trang; các lỗi/lý do không xem được.
    - Việc dọn tài nguyên, thời điểm End Lab.
    - Thư mục ảnh chụp; số giờ thực tế trong tuần.
35. Kiểm tra không có secrets, chỉ giữ ảnh cần thiết (PNG/JPG, đặt tên rõ). Nếu một bước không thể thực hiện, ghi nhận thật, không dựng ảnh. Không phải chụp mọi bước click.

## G. Đưa lên GitHub và nộp báo cáo

36. Terminal tại thư mục gốc repo:
   ```bash
   git status --short
   git add week-03 evidence/week-03
   git diff --cached --stat
   git status --short
   git commit -m "Complete week 3 CPU credit analysis and AWS audit"
   git push origin main
   git rev-parse HEAD
   git ls-remote origin refs/heads/main
   ```
   Kiểm tra hash của HEAD và refs/heads/main trùng nhau. Nếu khác hoặc push lỗi, chưa được coi đã nộp. Không force push, không sửa ngày commit. Chỉ dùng commit thật được tạo trong tuần 3 (nếu đã quá hạn, ghi rõ ngày thật và báo GVHD).
37. Mở GitHub: https://github.com/LyDongThinh2006/ec2-cpu-credit-benchmarking/tree/main/evidence/week-03 . Kiểm tra ảnh, CSV, audit.json và week-03/analysis.md hiển thị đúng. Mở commit do git rev-parse HEAD trả về.
38. Nộp báo cáo Markdown trực tiếp vào website (không đính kèm DOCX/PDF/ZIP), điền công việc, kết quả, số giờ thực tế, kế hoạch tuần 4, repo/evidence/link commit đúng tuần. Khai báo AI gồm cả hỗ trợ soạn script, phân tích, biểu đồ và báo cáo; ghi rõ các thao tác AWS và kiểm tra tự thực hiện. Tuần cuối mới cần hoàn thiện video demo tối đa 10 phút theo yêu cầu đồ án, không cần quay video tuần 3 nếu GVHD không yêu cầu.
