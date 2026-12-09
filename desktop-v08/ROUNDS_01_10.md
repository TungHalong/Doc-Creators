# DOC CREATORS AI V0.4 — Vòng 01–10
Ngày: 07/12/2026. Phạm vi: đánh giá mô hình AI nội bộ, dữ liệu hoàn toàn giả lập, không chứa văn bản nội bộ. Căn cứ triển khai: ZIP V0.3 SHA-256 `64911ad19dcd5ba72cfbfc64c8d310faeb342ecc58cf49f4f1e0114fdd194643`. Không thay đổi chức năng ứng dụng gốc; phiên bản V0.4 là gói kiểm định kèm V0.3.

| Vòng | Nội dung | Kết quả thực tế |
|---|---|---|
| 01 | Kiểm tra phiên bản, hồi quy | Kiểm tra SHA-256, chạy 101/101 kiểm thử V0.3 |
| 02 | Khảo sát mô hình | 6 LLM và 1 embedding, tài liệu chính thức Ollama; chưa xếp hạng năng lực |
| 03 | Kiểm tra điều kiện chạy offline | Linux x86-64, RAM 5,8 GiB, không có Ollama/trọng số; API loopback từ chối kết nối, DNS kho mô hình thất bại |
| 04 | Chuẩn hóa adapter kiểm định | Kiểm tra model đã cài, digest ổn định, kiểm tra model phản hồi, chặn remote/endpoint không hợp lệ và output thiếu; đo thời gian/token; kiểm tra bằng mock |
| 05 | Xây bộ đề tiếng Việt | 44 ca phát triển giả lập, tám nhóm, nhãn kỳ vọng theo (mã nguồn, vị trí, loại văn bản) và 4 nhãn phạm vi; không phải bộ đề độc lập/ẩn |
| 06 | Đo baseline | 27/44 đúng hoàn toàn, 29 TP, 9 FP, 8 FN, scope 1/4; không đủ điều kiện qua cổng chất lượng |
| 07 | So sánh mô hình thuần và hybrid | CLI sẵn sàng, cùng một kết quả inference dùng cho hai chế độ; thực tế thử kết nối cả 6 LLM đều bị chặn; không có điểm LLM |
| 08 | Đánh giá truy hồi | 12 tình huống, 11 có đáp án, từ khóa Hit@1 8/11, Recall@3 trung bình 90,91%, MRR 78,79%; embedding bị chặn |
| 09 | Kiểm định soạn thảo | 8 tình huống, rubric 100 điểm, xuất phiếu chấm mù và khóa đối chiếu; mock kiểm hợp đồng, LLM thật bị chặn, chưa chấm người |
| 10 | Hồi quy, đóng gói | 144/144 ca Python (101 cũ, 43 mới); bộ đề cũ vẫn 13/16, kiểm tra ZIP; chưa đóng gói macOS app |

## Phân tích baseline 44 ca
- Đúng hoàn toàn: 27/44 (61,36%). Precision 29/38 = 76,32%; Recall 29/37 = 78,38%; F1 77,33%. Các chỉ số theo loại văn bản và vị trí nguồn, không phải độ chính xác soạn thảo.
- Yêu cầu trực tiếp: 10/10; gián tiếp: 1/8; phủ định: 2/6; hỗn hợp: 4/6; điều kiện: 1/4; lệnh nhúng: 1/2; nhiều nguồn: 4/4; phân loại loại văn bản trong nhóm phạm vi: 4/4, nhưng nhãn phạm vi chỉ 1/4.
- Điều kiện trong bộ đề được gán nhãn theo sản phẩm cần lập ngay: khi điều kiện chưa xác nhận, không coi là nhiệm vụ phải thực hiện ngay. Trong sản phẩm thật cần phân biệt đề xuất có điều kiện và yêu cầu hiện hành; không tự xóa đoạn nguồn khỏi hồ sơ.
- Nhóm phủ định và lệnh nhúng có lỗi: bộ quy tắc chỉ nhận từ khóa, không hiểu hiệu lực ngữ nghĩa. Không chỉnh bộ quy tắc theo đáp án để nâng điểm giả tạo. 17 ca sai giữ nguyên để phân tích.
- Các nhãn do nhóm phát triển đề xuất, chưa được cán bộ nghiệp vụ đánh giá độc lập; chưa phải chuẩn kiểm định chính thức.

## Cổng đánh giá (đề xuất phát triển)
1. Không lỗi thực thi; precision ≥95%; recall ≥90%; mọi nhãn phạm vi phải đúng; không đề xuất dư trong nhóm phủ định, điều kiện chưa xác nhận, lệnh nhúng.
2. Kiểm tra trích dẫn exact quote và ID nguồn đúng phiên bản. Kiểm tra số liệu/mã nhiệm vụ; không đồng nghĩa kiểm chứng ngữ nghĩa.
3. Phiếu chấm độc lập: dữ kiện 30, bao phủ 25, căn cứ/thẩm quyền 20, văn phong tiếng Việt 15, cấu trúc 10; mục tiêu trung bình 85/100 và không có lỗi nghiêm trọng. Chưa có kết quả chấm.
4. Cổng chỉ cho phép đưa vào review của con người, không phải điều kiện nghiệm thu hoặc phát hành. Cần bộ đề ẩn, nhiều nguồn dài và thử nghiệm thực tế trước kết luận.

## Nguồn khảo sát
- https://ollama.com/library/qwen3.5
- https://ollama.com/library/qwen3.6
- https://ollama.com/library/gpt-oss
- https://ollama.com/library/qwen3-embedding:0.6b
- https://docs.ollama.com/api/chat (schema và số đo nanosecond/token)
- https://docs.ollama.com/context-length (RAM tăng theo context)
- https://docs.ollama.com/faq

## Quy trình thử nghiệm thực tế trên MacBook
Chỉ cài đặt và tải mô hình từ nguồn được phê duyệt khi có mạng, không chuyển tài liệu thật ra ngoài. Sau khi cài, xác minh runtime và trọng số, tắt cloud và ngắt kết nối Internet hoặc cô lập mạng theo quy định. Loopback không tự chứng minh Ollama không chuyển tiếp tới cloud. Dùng dữ liệu giả lập, không đưa bí mật nhà nước vào thiết bị chưa được phê duyệt.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python model_eval.py --preflight
# Sau khi cài Ollama và tải mô hình được cho phép, chạy server cục bộ ở terminal riêng:
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 ollama serve
# Terminal khác, đã kích hoạt .venv:
python model_eval.py --model qwen3.5:4b --num-ctx 4096 --repeat 3 --out results/qwen4b.json
python retrieval_eval.py --model qwen3-embedding:0.6b --out results/embedding.json
python writing_eval.py --model qwen3.5:4b --out results/writing.json --blind-dir results/review
```
Chạy lần lượt 2B, 4B, 9B nếu RAM cho phép. Với cùng model, context 4096/8192 có thể cho kết quả khác; so sánh bằng cùng corpus, seed, temperature và digest. Không suy ra throughput từ số đo bộ quy tắc. Người chấm chỉ nhận file `review-*.json`; người điều phối giữ `key-*.json` riêng. Báo cáo vẫn là dữ liệu giả lập.
