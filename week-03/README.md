# Tuần 3 – Tích hợp, giám sát và phân tích benchmark

Đề tài 695 – EC2 CPU Credit Benchmarking. Lý Đông Thịnh (24110337).

## Cấu trúc

- [analysis.md](analysis.md): kết quả phân tích và khuyến nghị theo workload, dựa trên số liệu tuần 2.
- [scripts/analyze_week3.py](scripts/analyze_week3.py): tái tạo bảng/biểu đồ từ CSV, JSON, log.
- [scripts/audit_aws.py](scripts/audit_aws.py): kiểm tra AWS read-only; cần người thực hiện chạy trong Learner Lab.
- [aws-checklist.md](aws-checklist.md): thao tác console, audit, minh chứng, cleanup và Git.
- [evidence/week-03](../evidence/week-03/README.md): bảng/biểu đồ sinh từ dữ liệu gốc; thư mục riêng cho ảnh mới và kết quả kiểm tra AWS.

Không ghi đè week-01/week-02. Giải nén ở thư mục gốc repo đã có evidence/week-02.

## Tái tạo biểu đồ trên Mac (không cần Start Lab)

Từ thư mục gốc repo:

```bash
python3 -m venv .venv-week3
source .venv-week3/bin/activate
python -m pip install -r week-03/requirements.txt
python week-03/scripts/analyze_week3.py
python -m unittest discover -s week-03/tests -v
deactivate
```

Script sử dụng đúng 4 case từ evidence/week-02. Nếu sai ID, thiếu metric bắt buộc hoặc giá trị CSV không khớp raw JSON/log, chương trình dừng báo lỗi. Không chỉnh số liệu để vượt qua kiểm tra. File SHA-256 là dấu vết đối chiếu, không phải chứng nhận độc lập của AWS. Để thay giá tham khảo, thêm `--rates T3 M5 C5 SURPLUS` với 4 giá số thực tế (USD/giờ, USD/vCPU-giờ với surplus); cập nhật nhận xét theo kịch bản mới. Chỉ add week-03 và evidence/week-03, không commit venv.

## Đối chiếu thực tế

Phân tích offline đã chạy với dữ liệu thật tuần 2 (4 case, 21 timestamp CloudWatch, 21 file nguồn). 7 kiểm thử đã pass trên máy tạo package, trong đó test audit dùng mock và không gọi AWS. Sinh viên cần tự chạy lại, đọc kết quả, hiểu cách phân tích và kiểm tra trên AWS trước khi nộp.
