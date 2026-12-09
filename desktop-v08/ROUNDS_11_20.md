# DOC CREATORS AI V0.5 – Vòng 11–20

Ngày 07/12/2026. Chuyên đề tiếng Việt và văn phong hành chính. Mọi dữ liệu kiểm thử là giả lập. Không nghiệm thu nghiệp vụ thực tế, không dùng cho văn bản mật hoặc tài liệu hạn chế, không tự phát hành.

## Kết quả từng vòng

| Vòng | Nội dung đã thực hiện | Minh chứng |
|---|---|---|
| 11 | Xây dựng từ điển thuật ngữ hành chính | 50 mục tự biên soạn, tra có/không dấu |
| 12 | Xây dựng dàn ý theo loại báo cáo | 8 dàn ý báo cáo + 5 dàn ý phúc đáp, góp ý, giải trình, kế hoạch, tờ trình. Phân mục thủ công từng yêu cầu, giữ nguyên dữ kiện và liên kết nguồn. |
| 13 | Khuyến nghị văn phong văn bản gửi cấp dưới | Bộ hướng dẫn quan hệ down; chỉ dùng giọng chỉ đạo khi có thẩm quyền đã xác nhận. |
| 14 | Khuyến nghị văn phong báo cáo, phúc đáp cấp trên | Bộ hướng dẫn quan hệ up; đề nghị, báo cáo, trình xem xét, không tự quyết. |
| 15 | Khuyến nghị trao đổi ngang cấp | Bộ hướng dẫn quan hệ peer; kiểm tra giọng mệnh lệnh. |
| 16 | Thư viện câu diễn đạt | 32 minh họa theo loại và quan hệ, có trường dữ liệu chưa điền; không tự áp dụng. |
| 17 | Bộ cảnh báo văn phong | 12 nhóm cảnh báo; 32 tình huống phát triển, 27/32 khớp hoàn toàn. |
| 18 | Học có phạm vi | So sánh cảnh báo biến mất trước/sau, duyệt quy tắc tổng quát, lưu hash và scope, thu hồi theo phiên bản; không đưa nguyên văn mẫu cũ vào prompt theo luồng mới. |
| 19 | Kiểm định chất lượng soạn thảo | 12 đề mới theo loại/quan hệ, bộ sinh phiếu chấm mù; Qwen 4B thực tế bị chặn, chưa có kết quả LLM hay điểm người chấm. |
| 20 | Hồi quy, GUI và đóng gói | 197/197 Python (144 cũ + 53 mới), 1 luồng GUI Linux Xvfb thành công. |

## Kiến trúc

`style_data/catalog.json`: danh mục thuật ngữ, dàn ý và câu minh họa tự biên soạn. `style_engine.py`: tra cứu theo loại/quan hệ, kiểm tra diễn đạt, phân mục ma trận, xác nhận đề xuất và quản lý tri thức theo phạm vi. `style_eval.py`: benchmark cảnh báo và bài soạn thảo với mô hình cục bộ. `app_v05.py`: tab thứ sáu Văn phong & dàn ý.

Dàn ý là khuyến nghị biên tập, không phải mẫu bắt buộc theo Nghị định 30. Người dùng tự xác nhận việc phân mục. Một nhiệm vụ chỉ được đưa vào một mục, nếu thiếu mục cốt lõi đã chọn thì đánh dấu [CẦN BỔ SUNG]. Bản nháp cũ được giữ trong hồ sơ khi áp dụng dàn ý; nội dung từng câu trả lời được giữ nguyên, có mã yêu cầu và căn cứ. Hệ thống kiểm tra lại hash đề xuất, phiên bản nguồn và ma trận khi áp dụng. Không tự bổ sung số liệu, kết luận hoặc thẩm quyền. Các quy tắc không thay thế thẩm định nghiệp vụ.

Cơ chế học mới chỉ lưu quy tắc tổng quát từ bộ cảnh báo đã được cán bộ chấp thuận; không lưu nguyên văn cặp ví dụ, chỉ lưu hash trước/sau, mã quy tắc, loại văn bản, quan hệ hành chính, dàn ý, người xác nhận và phiên bản. Luồng học V0.3 cũ vẫn tồn tại và có lưu văn bản trước/sau. Truy hồi cũ được điều chỉnh để loại bỏ quy tắc có scope, tránh dùng sai phạm vi. Khi AI biên tập theo văn phong, prompt chỉ nhận quy tắc đúng scope và dữ kiện của ma trận; quy tắc đã thu hồi không dùng lại. Chưa fine-tune trọng số, chưa có học sâu từ mọi loại chỉnh sửa.

## Kết quả thực tế

- Hồi quy V0.4 trước khi sửa: 144/144.
- V0.5: 197/197 Python, xem TEST_RESULTS_V05.txt. Có kiểm tra xuất Word thật, phiên bản nguồn, toàn vẹn ma trận, phạm vi học, không đưa ví dụ vào prompt, thu hồi và adapter mock.
- GUI: GUI_RESULTS_V05.txt; Linux Xvfb, widget Tkinter và DOCX/XLSX thật; hộp thoại dùng giá trị giả lập. Một luồng gồm tạo hồ sơ, nhập nguồn, lập ma trận, rà văn phong, phân mục, phê duyệt nháp, xuất, ghi nhớ, thu hồi. Không phải kiểm thử giao diện toàn diện hay trên macOS/Windows.
- Benchmark cảnh báo: 27/32 khớp hoàn toàn; TP=17, FP=2, FN=3; precision=89,47%, recall=85,00%. Tập phát triển do người viết mã tự tạo, biết trước bộ quy tắc, chưa thẩm định độc lập. Không đại diện độ chính xác AI tổng thể. S23: bỏ sót cách diễn đạt kết quả mơ hồ; S24: bỏ sót cách diễn đạt thiếu dữ liệu thành không phát sinh; S25: bỏ sót giọng mệnh lệnh gián tiếp; S26: cảnh báo nhầm trích dẫn nguyên văn; S27: cảnh báo nhầm câu chưa xác nhận phê duyệt. Giữ nguyên benchmark này làm baseline, không sửa nhãn để nâng điểm.
- Kiểm định 12 bài soạn thảo: `python style_eval.py --model qwen3.5:4b --out benchmarks/writing_blocked_v05.json` trả `Connection refused`; chưa có sản phẩm LLM thật hoặc điểm chấm văn phong. Quy tắc/linter không được dùng làm điểm thay thế.

## Nguồn tham chiếu

- https://chinhphu.vn/?docid=199378&pageid=27160 — Nghị định 30/2020/NĐ-CP ngày 05/3/2020, thông tin văn bản.
- https://xaydungchinhsach.chinhphu.vn/quy-dinh-ve-cong-tac-van-thu-quan-ly-van-ban-the-thuc-ky-thuat-trinh-bay-van-ban-ban-sao-van-ban-viet-hoa-mau-trinh-bay-van-ban-hanh-chinh-119251023153016706.htm — tổng quan 07/10/2026: phân biệt phạm vi hành chính và chuyên ngành.
- Các repo vbhc, nd30, mof-writing-crew, official-letter-skill đã khảo sát trong RESEARCH.md: kế thừa phương pháp phân loại, tổ chức tri thức, kiểm tra và học mẫu, không sao chép quy định nước ngoài. Vòng này không tải thêm corpus văn bản thật. Danh mục văn phong tự biên soạn, không có xác nhận của cơ quan chuyên môn.

## Vòng tiếp theo 21–30

Đọc hiểu và suy luận đa văn bản: phân biệt nguồn chủ đạo và tham chiếu, hiệu lực và quan hệ thay thế, điều kiện/phủ định, nhiệm vụ diễn đạt gián tiếp, phân loại vai trò và thẩm quyền dựa trên cấu hình đã duyệt, phát hiện mâu thuẫn giữa nguồn, theo dõi việc bỏ sót từng yêu cầu, đánh giá mô hình thực tế khi môi trường có Ollama. Không coi số vòng hoặc kiểm thử phần mềm là nghiệm thu năng lực AI. Chưa có môi trường chạy model thật, chưa có profile chuyên ngành đã xác minh, chưa đóng gói .app hay kiểm định bảo mật.
