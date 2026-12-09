# DOC CREATORS AI V0.8 - tích hợp vòng 31–100

Bản thử nghiệm tích lũy trên nền V0.7. Chỉ dùng dữ liệu giả lập hoặc công khai, chưa được phép dùng tài liệu mật. Mọi sản phẩm là bản nháp. Không tự phát hành, không thay thế thẩm định chuyên môn và thẩm quyền.

## Khởi động

Python 3.11–3.13 có Tkinter, Python native ARM64 nếu dùng Mac M1. Cần chuẩn bị thư viện trước khi cách ly mạng. Tại thư mục dự án:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app_v08.py
```

Nếu cài trong môi trường offline, dùng wheelhouse đã chuẩn bị đúng OS, CPU và phiên bản Python:

```sh
python -m pip install --no-index --find-links /path/to/wheelhouse -r requirements.txt
python app_v08.py --workspace /path/to/new-private-workspace
```

Hoặc `bash launch_mac.command`. V0.8 sử dụng workspace riêng `~/.doc-creators-v08`. Không ghi đè kho của bản cũ. Có thể sao chép kho được phép sang thư mục riêng mới và dùng `--workspace`, kiểm tra đầy đủ trước khi sử dụng. POSIX yêu cầu thư mục kho không cấp quyền cho group/other (0700); launcher đặt umask 077. Không lưu workspace chưa mã hóa trên ổ chia sẻ; backup mã hóa không đồng nghĩa với mã hóa workspace đang dùng.

## 11 phân hệ

1. Hồ sơ và nguồn: TXT, DOCX, PDF có chữ, XLSX; giữ phiên bản, hash bản gốc.
2. Ma trận trả lời: từng yêu cầu, căn cứ, người xác nhận.
3. Báo cáo và phúc đáp: sinh dự thảo theo loại sản phẩm.
4. Tri thức và mẫu.
5. AI tham mưu và học tập.
6. Văn phong và dàn ý.
7. Skill Factory: nhận diện trường, kiểu, công thức và quy tắc.
8. Đối chiếu đa nguồn: quan hệ sửa đổi/thay thế, phạm vi, mâu thuẫn.
9. RAG căn cứ: BM25 và tùy chọn embedding cục bộ xếp hạng lại shortlist từ khóa; căn cứ phải thuộc snapshot, đúng phiên bản, còn hiệu lực theo metadata đã nhập và khớp bản gốc. Không kiểm chứng được ý nghĩa pháp lý chỉ từ khớp văn bản.
10. Bộ hồ sơ liên kết: đề xuất đồ thị, chia sẻ trường, truyền trường giữa văn bản, tính toán, đối chiếu và xuất trọn bộ. Cấu hình nâng cao vẫn là JSON.
11. Kiểm tra và sao lưu: hash, toàn vẹn SQLite, sao lưu AES-GCM/scrypt, khôi phục sang thư mục mới, kiểm tra tình trạng Ollama.

## Luồng sử dụng bộ hồ sơ liên kết

- Tab 07: nhập mẫu đã làm sạch dữ kiện cũ, xác nhận trường, công thức và kiểm thử độc lập, kích hoạt kỹ năng. Mẫu PDF/TXT chỉ tham chiếu; không kết xuất giữ bố cục.
- Tab 01: tạo hồ sơ, nhập văn bản đến và dữ liệu; chọn/ghim cả nguồn tham chiếu cần dùng vào hồ sơ. Tab 08 đối chiếu đầy đủ yêu cầu nếu dùng liên kết ma trận.
- Tab 10: chọn mã kỹ năng, tạo đề xuất đồ thị. Cùng nhãn và kiểu dữ liệu chỉ là ứng viên dùng chung, không chứng minh cùng nghĩa. Kiểm tra lại phạm vi/kỳ số liệu.
- `shared` khai báo trường dùng chung; `bindings` gắn `D1.field` với `{"shared":"key"}`, `{"node":"D2","field":"field"}`, `{"node":"D7","field":"calc:Form!B4"}`, hoặc `{"matrix":"report"}`. Các liên kết khác kiểu bị chặn; integer -> decimal được phép. Không chạy `eval`, Python hoặc JavaScript sinh bởi AI.
- `rules`: phép `add/sub/mul/div` với `target` và hai `args`; so sánh `le/lt/eq/ge/gt` chỉ có hai `args`. Đồ thị không được tạo chu trình; không nhập đè giá trị dẫn xuất; số 0 ở mẫu số bị chặn. Tự đề xuất quy tắc dựa vào nhãn rõ ràng (ngày đầu/cuối, tiếp nhận/giải quyết/còn lại), phải duyệt, không suy ra quy định pháp lý.
- `tests`: nhập ca dữ liệu giả lập `values`, `expected` cho trường dùng chung/được tính, `expected_outputs` cho liên kết giữa tài liệu; số trong kết quả chuẩn hóa dạng chuỗi thập phân (ví dụ `"12"`). Liên kết ma trận trong ca thử dùng `matrix_text` giả lập; thực tế phải lấy ma trận đã đối chiếu. Mỗi phép tính và liên kết không trực tiếp cần ít nhất một kết quả kỳ vọng đúng. `propose_negative_tests` tạo ca thiếu trường, sai kiểu, nhập đè kết quả; không tự kích hoạt.
- Duyệt và lưu phiên bản đồ thị. Khi mẫu đổi, pin cũ không còn dùng được; chức năng Học lại mẫu đề xuất đồ thị mới và danh sách liên kết cũ có thể xem xét tái sử dụng. Không tự tái sử dụng nội dung, số liệu của hồ sơ trước.
- Gợi ý dữ liệu từ đúng hồ sơ. `entries` gồm `value`, `reason` và `evidence` nếu có. Chỉ tự điền ứng viên duy nhất sau xác nhận; nguồn mâu thuẫn phải chọn chính xác và ghi lý do; nhập tay khi không có ứng viên được gắn nhãn chưa xác minh nguồn. Kết quả dẫn xuất mâu thuẫn với dữ liệu nguồn sẽ chặn xuất.
- Kiểm tra bộ hồ sơ và xuất. Tất cả tệp được tạo trong thư mục tạm, chỉ chuyển sang thư mục kết quả khi toàn bộ thành công, kiểm tra lại phiên bản, hash và dữ liệu. Mỗi văn bản có `manifest.json` và `layout-check.json`; toàn bộ có `bundle.json` với nguồn, trường, quy tắc, liên kết và hash tệp. Hash không phải chữ ký số hay bằng chứng chống kẻ có quyền sửa toàn bộ thư mục.

## Ví dụ hoàn chỉnh

`examples/linked_templates_v08/` gồm 6 mẫu DOCX và 1 mẫu XLSX giả lập; `examples/linked_dossier_v08/` là kết quả thực tế đã chạy. Không phải mẫu pháp lý được duyệt. Tạo một bộ demo mới:

```sh
python suite_cli.py demo --workspace ./demo-private --templates ./demo-templates
python suite_cli.py audit --workspace ./demo-private
python suite_cli.py verify --bundle ./examples/linked_dossier_v08
```

CLI `backup` yêu cầu mật khẩu tương tác; không truyền mật khẩu qua đối số. `restore` chỉ tạo thư mục mới, không ghi đè. Backup tối đa 150 MB dữ liệu (trong bộ nhớ), một người dùng, không sửa kho khi sao lưu; không dành cho kho rất lớn. Giữ bản backup ở thiết bị được phép, bảo quản mật khẩu riêng. Dùng mã hóa toàn ổ được phê duyệt cho dữ liệu thực; phần mềm chưa đạt chuẩn bảo mật chuyên ngành.

## Model nội bộ

Adapter hiện có hỗ trợ `qwen3.5:2b`, `qwen3.5:4b`, `qwen3.5:9b`, `qwen3-embedding:0.6b` đã cài trong Ollama. Không tự tải. Có thể cấu hình Ollama lưu trọng số vào `/Volumes/Tung PCHT/AI`; thoát phiên Ollama cũ trước khi đổi cấu hình. Xác minh `OLLAMA_MODELS`, `OLLAMA_NO_CLOUD=1`, bind loopback `127.0.0.1:11434` và firewall. Không có trọng số AI trong ZIP. Hệ thống thử nghiệm Linux từ chối kết nối loopback vì thiếu Ollama; chưa chấm LLM thật. Chạy benchmark sẵn có `model_eval.py`, `retrieval_eval.py`, `writing_eval.py` trên máy đích để nghiệm thu mô hình thực tế.

## Kiểm thử và đóng gói

```sh
python -m unittest discover -s tests -q
python acceptance_v08.py --out acceptance-local.json
# Linux có Xvfb:
xvfb-run -a python tests/gui_smoke_v08.py
# Mac Apple Silicon, sau khi đã cài PyInstaller native ARM64:
bash build_macos.sh
```

`build_macos.sh` từ chối chạy sai kiến trúc, không tự cài dependency, không ghi đè thư mục build. Chưa thực hiện build .app trên máy Mac; chưa ký/notarize. Chạy thử trên máy đích, kiểm tra Tk, font, mở Word/Excel, các test và model thật. Không dùng bản thử nghiệm cho hồ sơ thực trước khi hoàn thành đánh giá nghiệp vụ, pháp lý và bảo mật.

## Giới hạn

- RAG BM25 in-memory và hybrid chỉ xếp hạng lại shortlist từ khóa, chưa triển khai vector index dài hạn hoặc RAG toàn bộ kho. Mô hình embedding chưa chạy thật. Kiểm tra trích dẫn không chứng minh entailment hoặc khả năng áp dụng pháp lý.
- Skill Factory nhận diện mẫu có placeholder, nhãn trống, bảng đơn giản; không tự hiểu mọi biểu mẫu đã điền kín, bảng động, công thức phức tạp, OCR scan hoặc Word/XLS cũ. Excel xuất kết quả tĩnh. Mẫu mới vẫn phải xác nhận ngữ nghĩa, thẩm quyền và dữ liệu.
- Sáu nhóm văn bản có dàn ý/mẫu và kiểm thử kết xuất; chưa đánh giá chuyên gia về chiều sâu văn phong. Quyết định, biểu mẫu, giáo án hiện sinh theo mẫu; không coi AI soạn quyết định hoặc nội dung giáo án chuyên ngành đã nghiệm thu.
- Kiểm tra định dạng là tập con thuộc tính đo được và NĐ30 sơ bộ từ phiên bản cũ. Chưa xác minh thể thức chuyên ngành, chưa render/kiểm tra phân trang thị giác; các mẫu demo cố ý không giả làm văn bản chính thức.
- Kho làm việc và output chưa mã hóa, chưa phân quyền nhiều người, chưa kiểm thử xâm nhập, chưa chứng minh chặn mọi đường truyền mạng của Ollama/OS. Không xử lý tài liệu mật. Backup có xác thực nhưng không chứng nhận hệ thống an toàn.
- Tương thích các bản cũ được giữ; các luồng cũ không nhất thiết áp dụng tất cả các gate của bộ hồ sơ mới. Không gọi script cũ cho hồ sơ cần cơ chế kiểm tra V0.8.
