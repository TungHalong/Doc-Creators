# Đối chiếu nguồn tham khảo

- https://github.com/quangminhdc25-code/vbhc — cấu trúc hồ sơ, phân loại, quản lý mẫu, tổng hợp dữ liệu, kiểm tra thay đổi nguồn.
- https://github.com/kanazawahere/nd30 — học mẫu DOCX, kiểm tra XML/thể thức, bộ sinh Word.
- https://github.com/TheDevio/ND30_Skills — kiểm tra độc lập, giữ bản gốc.
- https://github.com/pdoc81/mof-writing-crew — căn cứ có hiệu lực, vị trí trích dẫn, tra cứu và duyệt.
- https://github.com/Bugu1012/official-letter-skill — 14 mục đích công văn tham khảo; không nhập quy định nước ngoài.
- https://github.com/JohannesJolkkonen/llm-report-generation — cấu trúc báo cáo động, xem trước; không nhập API cloud.
- https://github.com/cibwachira/Automated-Government-Correspondence-System — ý tưởng giao diện, không dùng CDN.
- https://github.com/vanthuc2503/meeting-action-items-extraction — trích xuất yêu cầu và rà soát của con người.
- https://vanban.chinhphu.vn/?docid=199378&pageid=27160 — Nghị định 30/2020/NĐ-CP; cần đối chiếu nguồn pháp lý cập nhật trước nghiệm thu toàn bộ bộ quy tắc.
- https://ollama.com/library/qwen3.5 — ứng viên mô hình cục bộ. Năng lực tiếng Việt cần kiểm thử, chưa xếp hạng hiệu năng.

V0.2 là triển khai độc lập từ các phương pháp tham chiếu. Không tuyên bố tương thích hoàn toàn API MCP vbhc; các hàm Python tương ứng là create_case, fill_template, validate_docx, aggregate_survey, org_config, suggest_recipients, inspect_template, update_template, regenerate_check.

## V0.3 — quay lại mục tiêu AI tham mưu, suy luận và học tri thức

- Model candidates: https://ollama.com/library/qwen3.5 (4B/9B), https://ollama.com/library/qwen3.6 (27B/35B). Chua benchmark model thuc; chon theo do chinh xac nghiep vu va tai nguyen thuc te, khong theo kich thuoc don thuan.
- Semantic retrieval: https://ollama.com/library/qwen3-embedding, https://huggingface.co/Qwen/Qwen3-Embedding-0.6B. Implemented local-only adapter with model fingerprint, validation and reciprocal rank fusion. No claim of domain-specific retrieval quality.
- Reasoning: source-scoped multi-document plan, evidence locators, proposed output catalog, human confirmation, stale-plan checks, procedural memory, style diff and approved lessons. These extend the design patterns reviewed in V0.1/V0.2. No external source code copied verbatim.
- 16 synthetic benchmark cases. Rule-only baseline 13/16 exact cases; three missed indirect requests. Actual LLM inference remains untested. Training/fine-tuning and specialized legal profiles remain future work.
