# DOC CREATORS AI V0.8 - tích hợp vòng 31–100

**Phiên bản mới:** [RELEASE_V08.md](RELEASE_V08.md). Khởi động `python app_v08.py`. Bộ hồ sơ liên kết, RAG theo snapshot, học phiên bản kỹ năng, sao lưu mã hóa. Kết quả thực tế: [TEST_RESULTS_V08.txt](TEST_RESULTS_V08.txt), [ACCEPTANCE_V08.json](ACCEPTANCE_V08.json), [GUI_RESULTS_V08.txt](GUI_RESULTS_V08.txt).

Phần bên dưới là lịch sử hướng dẫn các phiên bản trước.

---

# DOC CREATORS AI V0.5 - local desktop prototype

Ứng dụng thử nghiệm Python/Tkinter soạn thảo báo cáo và phúc đáp hành chính. Chỉ sử dụng dữ liệu giả lập, công khai hoặc dữ liệu được phép trong môi trường đã phê duyệt. Không sử dụng cho tài liệu mật, không tự phát hành văn bản.

## Cài đặt (MacBook ARM64 / Windows / Linux)

Cần Python 3.11–3.13 có Tkinter. Giải nén vào thư mục riêng, mở Terminal tại thư mục dự án:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app_v05.py
```

Windows PowerShell: `py -m venv .venv`, `.\.venv\Scripts\Activate.ps1`, `python -m pip install -r requirements.txt`, `python app_v05.py`.
Cài đặt thư viện lần đầu có thể cần Internet. Nếu máy cách ly, chuẩn bị wheelhouse phù hợp hệ điều hành/kiến trúc/Python từ môi trường được phép và cài với `pip install --no-index --find-links /path/to/wheelhouse -r requirements.txt`. Không tự tải dependency trong ứng dụng.

## Mô hình AI nội bộ

Cài Ollama bản được phê duyệt từ https://ollama.com/; tải mô hình trên môi trường được phép. Tham khảo https://ollama.com/library/qwen3.5 . Với Mac M1 RAM 8 GB, thử qwen3.5:4b; 16 GB thử qwen3.5:9b; lựa chọn bằng benchmark thực tế. Dung lượng model không phải tổng RAM cần dùng.

```sh
ollama pull qwen3.5:4b
```

Sau khi đã tải và thoát phiên Ollama trước đó, cấu hình không dùng cloud, chỉ bind loopback và chạy lại:

```sh
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 ollama serve
```

Cần xác nhận phiên bản Ollama thực tế hỗ trợ cấu hình này, kiểm tra không có kết nối mạng bên ngoài và dùng firewall nếu cần. Adapter chỉ gửi HTTP tới 127.0.0.1:11434, không tự tải model, không dùng proxy hoặc redirect; kiểm tra danh sách model và metadata cục bộ. Đây không phải bằng chứng kiểm toán bảo mật toàn hệ thống. Có thể dùng toàn bộ luồng quy tắc khi chưa có model. Không nhúng trọng số mô hình trong ZIP. Model thực chưa được chạy kiểm thử trong môi trường tạo bản này.

## V0.3: AI tham mưu và học tập

Mở tab **05 AI tham mưu & học tập** sau khi tạo hồ sơ và nhập các nguồn. Chọn phân tích toàn hồ sơ (quy tắc, không cần LLM) hoặc AI suy luận đa nguồn. Từng đề xuất có trích nguyên văn, mã nguồn, phiên bản, vị trí, phạm vi dự kiến, nhóm văn bản đầu ra và đoạn tham chiếu. AI chưa xác nhận thẩm quyền; người dùng đọc toàn văn, kiểm tra các đoạn chưa phân loại, bổ sung yêu cầu bị bỏ sót và chọn yêu cầu đưa vào ma trận. Các dòng mới luôn chờ xác minh, không tự điền kết quả. Đề xuất danh mục hồ sơ, chưa tự xuất đồng thời toàn bộ các loại văn bản. Các loại thông báo, biên bản, giấy mời và phụ lục hiện là gợi ý danh mục, chưa có bộ soạn chuyên biệt.

- Nguồn theo phạm vi hồ sơ; không lấy kết quả của hồ sơ khác. Căn cứ dùng chung chỉ tra cứu khi còn hiệu lực theo metadata do cán bộ xác nhận. Kiểm tra hash bản gốc, phiên bản hồ sơ, nguồn và tri thức trước khi áp dụng đề xuất.
- Suy luận theo từng lô nguồn, giữ vị trí trích dẫn; có thể trùng hoặc bỏ sót yêu cầu. Dữ liệu nguồn là dữ liệu không phải lệnh. Không cấp quyền chạy lệnh cho mô hình.
- Tra cứu từ khóa theo tần suất/nghịch tần suất. Tùy chọn kết hợp vector bằng Qwen3 Embedding qua Ollama loopback, tối đa 300 đoạn, cache vector trong RAM theo phiên bản model. Không tự tải model; cần cài trước `ollama pull qwen3-embedding:0.6b` trong môi trường được phép. Chạy embedding là tùy chọn, có thể tăng RAM và thời gian xử lý. Không coi điểm tương đồng là bằng chứng đúng hoặc hợp pháp.
- Học từ bản trước/sau chỉnh sửa: hiển thị khác biệt, tùy chọn AI đề xuất quy tắc hành văn không có chữ số, chỉ ghi vào SQLite khi người dùng chỉnh sửa/xác nhận và đồng ý. Không tự tái sử dụng dữ kiện cũ. Có thể lưu quy trình đã duyệt theo tình huống, loại văn bản và các bước, không chuyển thành chỉ đạo có thẩm quyền. Chưa tinh chỉnh trọng số, chưa có knowledge graph.
- Mặc định workspace riêng `~/.doc-creators-v03` để không ghi đè V0.2; không tự di chuyển dữ liệu cũ. Không tải tài liệu thật lên GitHub.

## Benchmark năng lực đọc hiểu tiếng Việt

```sh
python benchmark.py --out baseline.json
python benchmark.py --model qwen3.5:4b --out qwen4b.json
python benchmark.py --model qwen3.5:9b --out qwen9b.json
```

Tập 16 tình huống giả lập, so sánh nhóm văn bản theo dòng nguồn. Đường cơ sở quy tắc: 13/16 tình huống khớp hoàn toàn, precision 100%, recall 82.35%, F1 90.32% trên 17 cặp kỳ vọng. Ba tình huống diễn đạt gián tiếp (B14–B16) bị bỏ sót. Đây không phải bài kiểm tra văn phong, tính pháp lý hoặc suy luận tổng thể. Chưa có kết quả chạy LLM thật. Mô hình nào chưa có cục bộ thì benchmark báo lỗi thay vì gọi cloud. Kết quả thực tế tại `benchmarks/BASELINE_RULES.json`. Cần mở rộng tập kiểm thử độc lập ngoài các ví dụ phát triển, chấm phạm vi, căn cứ, dữ kiện, văn phong, tốc độ và bộ nhớ trên phần cứng đích.

## Quy trình

1. Nhập người xác nhận và ngày đối chiếu ở tab Hồ sơ & nguồn; tạo hồ sơ. Chọn vai trò incoming (công văn đến), facts (kết quả/số liệu của hồ sơ), reference (căn cứ dùng chung). Nhập nhiều TXT/DOCX/PDF có chữ/XLSX. Xác nhận số hiệu và ngày hiệu lực nếu áp dụng. Mọi phiên bản nguồn được lưu SQLite và bản sao theo SHA256.
2. Chọn nguồn incoming thuộc hồ sơ. Phân tích yêu cầu bằng quy tắc; nếu có Ollama, dùng AI suy luận để tham khảo. Kiểm tra không bỏ sót yêu cầu. AI trả đề xuất có đoạn trích nguồn, không tự sửa ma trận.
3. Trong ma trận, chọn từng dòng, điền câu trả lời/kết quả thật, tìm căn cứ, gắn đoạn nguồn và xác nhận. Việc khớp đoạn chữ không chứng minh lập luận hợp pháp. Kiểm tra lại khi nguồn thay đổi. Không dùng số liệu hồ sơ khác làm căn cứ mặc định.
4. Tổng hợp Excel theo tiêu đề cột nhóm và cột số; công thức không được tính tự động, cần dữ liệu xác minh. Dữ liệu tổng hợp phải được cán bộ kiểm tra.
5. Điền loại văn bản, quan hệ, cơ quan, trích yếu, số hiệu, người ký và ngày. Sinh dự thảo từ ma trận. AI biên tập là tùy chọn; chỉ áp dụng sau khi kiểm tra từng đoạn, có ghi lại phiên bản và nội dung cũ. Xuất bộ hồ sơ: DOCX nháp, XLSX ma trận, JSON hồ sơ và kết quả kiểm tra Word. Không tự phát hành. Có thể mở lại JSON trong cùng workspace.
6. Tab Tri thức & mẫu: nhập/cập nhật mẫu DOCX đã duyệt; dùng trường {{field_name}} có sẵn để điền, kiểm tra lại Word. Lưu bản trước/sau đã duyệt và quy tắc hành văn có đồng ý. Chỉ truyền quy tắc đã xác nhận vào AI, không truyền số liệu cũ làm kết quả mới. Cấu hình cơ quan theo org-example.json.

## Trạng thái kiểm thử

V0.3: 101/101 ca Python (gồm 59 ca hồi quy V0.2 và 42 ca mới), 1 smoke test GUI trên Linux Xvfb: tạo hồ sơ, phân tích, bổ sung yêu cầu, chọn dòng, lưu kế hoạch phiên bản. Các API LLM và embedding dùng transport giả lập. Không có Ollama/trọng số model thật trong môi trường kiểm thử. Chưa thử macOS ARM64, chưa đóng gói app, chưa bảo mật đạt chuẩn. Các giới hạn V0.2 dưới đây tiếp tục áp dụng trừ phần tra cứu vector tùy chọn mới.

### Kết quả lịch sử V0.2

- 59 kiểm thử Python thực tế (dữ liệu giả lập) + 1 smoke test giao diện/luồng xuất hồ sơ trên Linux Xvfb. Xem TEST_RESULTS.txt.
- Đọc DOCX/PDF/XLSX thật, xuất DOCX/XLSX, kiểm tra ma trận/phiên bản, mẫu tách runs, adapter Ollama bằng transport giả lập.
- Chưa benchmark Qwen tiếng Việt, chưa chạy trên macOS/Windows thật; chưa đóng gói .app/.exe; chưa có OCR, DOC/XLS cũ, PDF export. PDF scan bị chặn và yêu cầu OCR xác minh.
- Kiểm tra Nghị định 30 là tập con về A4, lề, font và dấu hiệu thành phần; không chứng nhận đúng toàn bộ thể thức. Bộ quy tắc Đảng/quân đội/chuyên ngành chưa xác minh; không tự dùng profile hành chính cho các profile đó.
- Tìm kiếm từ khóa có vị trí và phiên bản (lexical retrieval), chưa có embedding/vector RAG hoặc fine-tuning. Việc xác nhận dựa trên thao tác người dùng, chưa có phân quyền, chữ ký số, mã hóa cơ sở dữ liệu hay chống sửa nhật ký bằng đặc quyền hệ điều hành. Không đủ điều kiện xử lý thông tin mật. Sao lưu workspace an toàn theo quy định của cơ quan.
- Tổ chức thư mục hồ sơ và lưu bản gốc theo hash trong kho objects; không sao chép lại bản gốc vào từng hồ sơ để tránh trùng. V0.2 lưu tại ~/.doc-creators-v02, V0.3 mặc định ~/.doc-creators-v03; không commit các thư mục này.

## Kiểm thử lại

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Các dự án tham chiếu và phạm vi kế thừa: RESEARCH.md. Mã ứng dụng viết riêng, không sao chép nguyên trạng mã nguồn của bên thứ ba.

## V0.4 — Model evaluation, rounds 01–10
See `ROUNDS_01_10.md` for completed work and blockers. V0.4 extends V0.3 with evaluation tooling, not a new production AI engine. New CLI: `model_eval.py`, `retrieval_eval.py`, `writing_eval.py`; datasets and actual baseline results in `benchmarks/`; test transcript in `TEST_RESULTS_V04.txt`. `app_v03.py` remains the desktop UI. Real model evaluation is blocked in the build environment, not scored. Do not use synthetic test pass rates as evidence of actual model capability.


## V0.5 — Vòng 11–20: Văn phong hành chính

Mở `python app_v05.py` (workspace riêng `~/.doc-creators-v05`, không tự chuyển dữ liệu cũ). Tab **06 Văn phong & dàn ý** tra cứu 50 thuật ngữ, 13 dàn ý, 32 cách diễn đạt; kiểm tra 12 nhóm cảnh báo; gắn câu trả lời đã xác nhận vào từng mục rồi xác nhận dàn ý trước khi xuất. Kiểm tra không tự sửa. Học quy tắc theo loại/quan hệ/dàn ý, lưu hash và quy tắc tổng quát chứ không lưu nguyên văn cặp bản trong luồng mới; thu hồi bằng phiên bản. Luồng học cũ tab 05 vẫn có lưu nguyên văn. Cần xác nhận từng đề xuất, không tự phát hành. Dàn ý là khuyến nghị, không phải quy định pháp lý.

```sh
python -m unittest discover -s tests -v
python style_eval.py --out style_baseline.json
python style_eval.py --model qwen3.5:4b --out writing_run.json --blind-dir review
# Linux with virtual display:
xvfb-run -a python tests/gui_smoke_v05.py
```

197/197 ca Python (144 hồi quy + 53 mới); 1 luồng GUI Linux Xvfb, giá trị hộp thoại giả lập. Bộ cảnh báo 27/32 tình huống phát triển khớp hoàn toàn; không phải chất lượng LLM. 12 đề soạn thảo mới chưa có kết quả LLM do thiếu Ollama. Xem ROUNDS_11_20.md, TEST_RESULTS_V05.txt, GUI_RESULTS_V05.txt, benchmarks/style_baseline_v05.json. Vẫn chưa đủ điều kiện xử lý tài liệu mật/chuyên ngành, chưa kiểm thử Mac ARM64, chưa tích hợp OCR hoặc đóng gói .app.

## V0.6 — Skill Factory (bổ sung sau vòng 20)

Chạy `python app_v06.py`. Xem [SKILL_FACTORY_V06.md](SKILL_FACTORY_V06.md) để biết quy trình tự học mẫu, duyệt quy tắc, đối chiếu dữ liệu, kiểm thử và giới hạn. Bộ mẫu giả lập tại `examples/synthetic_templates/`. 257/257 ca kiểm thử Python; GUI Linux 1/1. Chưa đánh giá LLM thật hoặc bản app macOS. Workspace riêng, không dùng tài liệu mật.
