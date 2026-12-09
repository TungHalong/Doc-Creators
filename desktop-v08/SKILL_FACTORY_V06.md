# DOC CREATORS AI V0.6 — Skill Factory

## Mục tiêu
Tự động phân tích mẫu để đề xuất quy tắc thực thi, không chỉ lưu mẫu để sao chép. Bản bổ sung này theo yêu cầu mới sau vòng 20; chưa tính hoàn thành vòng 21–30.

## Vận hành
- Cài `python -m pip install -r requirements.txt`; chạy `python app_v06.py`.
- Vào thẻ Hồ sơ & nguồn, khai báo người xác nhận và tạo hồ sơ. Dùng workspace riêng `~/.doc-creators-v06`, không tự chuyển hoặc ghi đè kho phiên bản cũ.
- Vào thẻ 07 Tự học mẫu & kỹ năng. Nhập mã mẫu (M001), chọn tệp. Hệ thống tự phân loại, nhận diện trường, vị trí, kiểu, mục, công thức và điều kiện; tạo bản ghi pending trong SQLite.
- Duyệt loại, trường, công thức, nội dung tĩnh; phải loại dữ kiện của hồ sơ cũ khỏi mẫu. Có thể điều chỉnh JSON `overrides` (type, required, nonnegative; ignore cho trường suy ra). Các loại dữ liệu: text, integer, decimal, date (ISO YYYY-MM-DD), boolean.
- Công thức Excel phải có ít nhất một ca kiểm thử kỳ vọng do người dùng xác nhận. Ví dụ với mẫu `examples/synthetic_templates/form.xlsx`:

```json
{"overrides":{},"extra_tests":[{"id":"known_total","values":{"count_a":4,"count_b":6},"expect":"pass","calculated":{"Form!B4":10}}]}
```

- Duyệt quy tắc + chạy test. Khi đạt, phiên bản chuyển thành active; không xác nhận đúng pháp luật hoặc thẩm quyền.
- Nhập tài liệu dữ kiện của hồ sơ ở thẻ 01, chụp phiên bản nguồn. Thẻ 07 cho phép gợi ý dữ liệu theo nhãn chính xác từ đúng hồ sơ, xác nhận điền ứng viên duy nhất. Thiếu/mâu thuẫn giữ lại để xử lý. Có thể sửa JSON; trường sửa tay không còn được gắn chứng cứ cũ.
- Sinh bản nháp vào `05-exports` của hồ sơ, kèm manifest.json có phiên bản mẫu, mã băm, kết quả phép tính, nguồn tham chiếu của trường đối chiếu và trường nhập tay. Không ghi đè bản trước. Word vẫn đánh dấu dự thảo; Excel có sheet DRAFT_REVIEW.
- Nhập mẫu mới cùng mã: tự so sánh trường, mục, vị trí, công thức, điều kiện; bản mới phải duyệt lại. Phiên bản cũ được lưu lịch sử. Có thể sửa kiểu/điều kiện trường và thu hồi kỹ năng.

## Quy tắc và giới hạn
- Hỗ trợ DOCX/XLSX với placeholder `{{field_name}}` (ASCII, không dùng tiền tố slot_), dòng nhãn trống/dấu chấm, ô trống cạnh nhãn trong bảng Word hai cột hoặc ô Excel. Trường cùng tên placeholder dùng chung một giá trị. ID của trường tự nhận diện dựa trên nhãn và thứ tự xuất hiện cùng nhãn; thay đổi thứ tự nhãn trùng cần rà soát.
- Học tên loại và mục; PDF có chữ/TXT chỉ đề xuất cấu trúc/trường, chưa kết xuất giữ bố cục. PDF scan, mẫu điền sẵn không có dấu hiệu nhận diện, bảng lặp động, trường nhúng phức tạp cần chuẩn hóa thủ công.
- Quy tắc kiểu, bắt buộc, không âm cho trường đếm; thứ tự ngày bắt đầu/kết thúc được đề xuất từ cặp nhãn rõ ràng. Không suy đoán quy định pháp lý, thời hạn hay thẩm quyền.
- Công thức được biên dịch thành cây phép toán có danh sách cho phép; hỗ trợ +, -, *, / và SUM một vùng cùng sheet, chuỗi phụ thuộc. Không thực thi code tùy ý, không nhận công thức ngoài tập cho phép/công thức tham chiếu số liệu mẫu tĩnh chưa được khai báo. Chặn chia 0, vòng phụ thuộc, thành phần nhúng/ngoại vi theo preflight tập con. Kết xuất Excel là ảnh chụp kết quả số tĩnh, không phải bảng tự tính lại. Excel dùng số dấu phẩy động, cần đối chiếu làm tròn theo nghiệp vụ. Không coi preflight là kiểm định an ninh hoàn chỉnh.
- Quy tắc được học thông qua cấu trúc, phiên bản và xác nhận; không tự huấn luyện trọng số. Mô hình cục bộ có thể nhận dàn ý/trường của kỹ năng đã duyệt để biên tập các loại văn bản mà bộ máy V0.5 hỗ trợ. Quyết định và giáo án giáo dục/hành chính hiện sinh bản nháp từ mẫu; chưa có LLM chuyên biệt cho từng loại.
- Không tự xây các công thức chỉ từ một ví dụ số liệu, không suy ra quan hệ giữa nhiều biểu mẫu chưa khai báo, không tự phát hành. Cần người duyệt kiểm tra mẫu không mang dữ kiện cũ. Các mẫu demo chỉ là dữ liệu giả lập, không phải biểu mẫu quy định.
- Không chạy Ollama thật, không kiểm thử macOS ARM64, chưa kiểm tra đầy đủ quy định chuyên ngành, chưa đánh giá bảo mật/mã hóa kho. Chỉ dùng tài liệu công khai/giả lập trong nguyên mẫu.

## Kết quả đã chạy
- 197/197 hồi quy V0.5, 60 ca mới, tổng 257/257 Python.
- GUI Linux/Xvfb: 1/1 luồng, 7 thẻ, dialog mô phỏng; widget và tệp DOCX/XLSX thật.
- Demo 7/7 mẫu (6 loại DOCX và 1 XLSX), 64 ca kiểm tra kỹ năng tự sinh + ca kỳ vọng độc lập trong từng mẫu (trùng loại phép thử có thể lặp lại); mẫu Excel 12+8 = 20.
- Mã nguồn `skill_factory.py`, `app_v06.py`, `tests/test_skill_factory.py`, `tests/gui_smoke_v06.py`, `examples/make_skill_samples.py`.

Chạy lại: `python -m unittest discover -s tests -v`; `xvfb-run -a python tests/gui_smoke_v06.py` (Linux); `python examples/make_skill_samples.py --output ./demo-samples` (thư mục mới). Không phải bộ nghiệm thu chính thức.
