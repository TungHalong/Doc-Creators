"""Original illustrative editorial guidance. Not a source of legal obligations."""
import json
from pathlib import Path
terms='''Công văn|Văn bản trao đổi công việc hành chính; phân biệt mục đích với tên loại.
Báo cáo|Trình bày tình hình, kết quả hoặc vấn đề theo phạm vi và kỳ báo cáo.
Kế hoạch|Xác định mục tiêu, nội dung và điều kiện thực hiện đã được giao hoặc đề xuất.
Tờ trình|Nêu vấn đề và đề nghị người có thẩm quyền xem xét.
Phúc đáp|Trả lời nội dung văn bản đến, đối chiếu từng vấn đề.
Giải trình|Làm rõ sự việc, căn cứ, diễn biến; chưa rõ nguyên nhân thì ghi chưa xác minh.
Tham gia ý kiến|Nêu ý kiến đã được xác nhận về nội dung cụ thể.
Đề xuất|Phương án đưa ra xem xét, chưa phải quyết định.
Kiến nghị|Nội dung đề nghị cơ quan có thẩm quyền giải quyết hoặc xem xét.
Chấp thuận|Chỉ diễn đạt là đã chấp thuận khi có thông tin xác nhận.
Thẩm quyền|Phạm vi được phép quyết định hoặc ban hành; phải có căn cứ.
Cơ quan ban hành|Chủ thể đứng tên văn bản; không suy ra từ người soạn.
Nơi nhận|Danh sách người hoặc cơ quan nhận đã xác nhận.
Cơ quan chủ quản|Cơ quan quản lý trực tiếp nếu áp dụng, không mặc định.
Số, ký hiệu|Định danh văn bản do văn thư hoặc nguồn đã xác nhận cung cấp.
Trích yếu|Tóm lược đúng nội dung chính, không thay thế toàn văn.
Căn cứ|Nguồn hỗ trợ lập luận; phải kiểm tra hiệu lực và phạm vi áp dụng.
Văn bản đến|Tài liệu cơ quan tiếp nhận để xử lý hoặc biết thông tin.
Văn bản đi|Tài liệu cơ quan dự kiến ban hành hoặc đã ban hành; phân biệt trạng thái.
Dự thảo|Văn bản chưa hoàn tất quy trình phê duyệt.
Phụ lục|Nội dung chi tiết kèm theo văn bản, có liên kết dữ liệu.
Hồ sơ|Tập tài liệu cùng vụ việc hoặc nhiệm vụ, quản lý phiên bản.
Kỳ báo cáo|Khoảng thời gian mà dữ liệu phản ánh.
Thời điểm chốt số liệu|Mốc xác định dữ liệu được tính vào báo cáo.
Số lũy kế|Giá trị tích lũy trong phạm vi thời gian xác định, tránh cộng trùng.
Chỉ tiêu|Giá trị mục tiêu hoặc tiêu chuẩn đã xác định, không phải kết quả.
Kết quả thực hiện|Sản phẩm hoặc tình trạng thực tế đã được xác nhận.
Tiến độ|Trạng thái thực hiện so với mốc thời gian hoặc kế hoạch.
Hạn chế|Vấn đề tồn tại có căn cứ; không suy diễn.
Nguyên nhân|Yếu tố giải thích đã được xác minh; phân biệt giả thuyết.
Biện pháp khắc phục|Hành động đã được xác định hoặc đề xuất; ghi rõ trạng thái.
Phối hợp|Trao đổi và thực hiện phần việc theo trách nhiệm được xác định.
Đôn đốc|Nhắc tiến độ trong phạm vi trách nhiệm, không tự đặt thời hạn.
Thường xuyên|Tính chất lặp lại; cần nêu chu kỳ nếu nguồn có quy định.
Đột xuất|Phát sinh ngoài lịch định kỳ; ghi rõ thời điểm và phạm vi.
Sơ kết|Đánh giá một giai đoạn thực hiện và đề xuất bước tiếp theo.
Tổng kết|Đánh giá toàn bộ kỳ hoặc chương trình xác định.
Chuyên đề|Phạm vi một chủ đề xác định, tránh mở rộng sang nhiệm vụ khác.
Tổng hợp|Kết nối nguồn cùng phạm vi, loại bỏ trùng và giải trình khác biệt.
Xác minh|Đối chiếu sự kiện hoặc số liệu với nguồn phù hợp.
Đối chiếu|So sánh nội dung giữa các nguồn hoặc yêu cầu với câu trả lời.
Phê duyệt|Trạng thái được người có thẩm quyền xác nhận; không đồng nhất với góp ý.
Hiệu lực|Khoảng thời gian và phạm vi áp dụng đã được xác minh.
Bảo lưu|Giữ lại ý kiến hoặc dữ liệu theo nội dung xác nhận.
Tạm thời|Trạng thái chưa hoàn tất; phải ghi rõ điều kiện nếu đã biết.
Chưa có dữ liệu|Không đủ dữ kiện để kết luận; không thay bằng số không.
Không phát sinh|Kết luận về phạm vi đã kiểm tra, không đồng nghĩa chưa có dữ liệu.
Đính chính|Sửa nội dung cụ thể theo căn cứ xác nhận, lưu phiên bản.
Văn thư|Nghiệp vụ tiếp nhận, đăng ký, chuyển giao, phát hành và quản lý văn bản.
Lưu trữ|Quản lý, bảo quản và khai thác tài liệu theo quy định áp dụng.'''
profiles=[]
def profile(id,kind,title,sections):
    profiles.append({'id':id,'kind':kind,'title':title,'sections':[{'id':s.split('|')[0],'title':s.split('|')[1],'required':s.split('|')[2]=='1'} for s in sections.split(';')], 'status':'editorial_suggestion'})
profile('report_periodic','report','Báo cáo định kỳ','scope|Phạm vi, kỳ báo cáo|1;results|Kết quả thực hiện|1;limits|Hạn chế, nguyên nhân|0;next|Nhiệm vụ, kiến nghị|0')
profile('report_urgent','report','Báo cáo nhanh','scope|Thời điểm, phạm vi thông tin|1;results|Tình hình đã xác minh|1;unknown|Nội dung chưa xác minh|0;next|Kiến nghị hoặc bước tiếp theo|0')
profile('report_ad_hoc','report','Báo cáo đột xuất','scope|Lý do, phạm vi báo cáo|1;results|Nội dung, kết quả|1;unknown|Vấn đề chưa xác minh|0;next|Đề xuất, kiến nghị|0')
profile('report_topic','report','Báo cáo chuyên đề','scope|Phạm vi chuyên đề|1;results|Kết quả theo nội dung|1;limits|Đánh giá, hạn chế, nguyên nhân|0;next|Đề xuất, kiến nghị|0')
profile('report_interim','report','Báo cáo sơ kết','scope|Phạm vi giai đoạn|1;results|Kết quả giai đoạn|1;limits|Đánh giá, hạn chế|0;next|Nội dung giai đoạn tiếp theo|0')
profile('report_final','report','Báo cáo tổng kết','scope|Phạm vi, kỳ tổng kết|1;results|Kết quả thực hiện|1;limits|Hạn chế, nguyên nhân|0;lessons|Kinh nghiệm đã xác nhận|0;next|Kiến nghị|0')
profile('report_progress','report','Báo cáo tiến độ','scope|Mốc chốt tiến độ|1;results|Nội dung đã thực hiện|1;pending|Nội dung còn lại|0;limits|Vướng mắc|0;next|Kiến nghị|0')
profile('report_summary','report','Báo cáo tổng hợp','scope|Nguồn và phạm vi tổng hợp|1;results|Kết quả tổng hợp|1;conflict|Số liệu chưa thống nhất|0;next|Đề xuất|0')
profile('reply_general','reply','Công văn phúc đáp','answers|Nội dung trả lời|1;pending|Nội dung chưa có ý kiến|0;next|Đề nghị hoặc thông tin bổ sung|0')
profile('reply_comment','comment','Công văn góp ý','answers|Ý kiến theo nội dung|1;pending|Nội dung chưa được xác nhận|0;next|Kiến nghị|0')
profile('clarify','clarify','Báo cáo giải trình','scope|Sự việc, phạm vi|1;facts|Diễn biến, dữ kiện|1;cause|Nguyên nhân đã xác minh|0;unknown|Nội dung chưa xác minh|0;next|Đề xuất|0')
profile('plan','plan','Kế hoạch hành chính','goals|Mục đích, yêu cầu|1;tasks|Nội dung dự kiến|1;conditions|Điều kiện, thời gian đã xác nhận|0;responsibility|Trách nhiệm được xác nhận|0')
profile('submission','submission','Tờ trình','issue|Vấn đề trình xem xét|1;basis|Căn cứ, thực trạng|0;proposal|Nội dung đề nghị|1;conditions|Điều kiện, giới hạn|0')
# Expressions are illustrative, not factual sentences. Never auto-fill placeholders.
phrases='''up|reply,comment,clarify,report,submission|Mở đầu|Liên quan đến [văn bản đã xác nhận], [cơ quan] báo cáo nội dung như sau.
up|report|Kết quả|Kết quả thực hiện được tổng hợp theo [phạm vi đã xác nhận].
up|report|Kỳ báo cáo|Số liệu phản ánh trong kỳ [kỳ báo cáo].
up|report|Tiến độ|Tính đến [mốc chốt], [kết quả đã xác nhận].
up|report|Hạn chế|Qua đối chiếu, còn [hạn chế đã xác nhận].
up|report,clarify|Nguyên nhân|Nguyên nhân được xác định trên cơ sở [căn cứ].
up|clarify|Chưa xác minh|Nội dung [vấn đề] hiện chưa đủ căn cứ để kết luận.
up|report,reply|Kiến nghị|Kính đề nghị [cơ quan có thẩm quyền] xem xét [nội dung].
up|submission|Đề xuất|[Cơ quan] trình [chủ thể có thẩm quyền] xem xét [phương án].
up|comment|Góp ý|Đối với [mục được góp ý], ý kiến đã xác nhận như sau: [ý kiến].
up|reply|Chưa có ý kiến|Đối với [nội dung], hiện chưa có ý kiến chính thức được xác nhận.
up|report|Số liệu|Chi tiết số liệu theo [phụ lục đã kiểm tra].
peer|reply|Mở đầu|Liên quan đến [văn bản đến], [cơ quan] trao đổi như sau.
peer|reply|Phối hợp|Đề nghị [cơ quan] phối hợp về [nội dung đã xác nhận].
peer|comment|Góp ý|Đề nghị xem xét điều chỉnh [mục] theo [ý kiến được duyệt].
peer|reply|Thông tin|Cung cấp thông tin về [nội dung, phạm vi].
peer|reply|Làm rõ|Để có cơ sở tổng hợp, đề nghị làm rõ [vấn đề].
peer|reply|Tiến độ|Đề nghị phản hồi về [nội dung] theo [mốc đã xác nhận].
peer|reply|Chưa xác minh|Nội dung này cần được đối chiếu thêm với [nguồn].
peer|reply|Kết thúc|Đề nghị phối hợp trao đổi về [vấn đề còn lại].
down|reply,plan|Triển khai|Đề nghị thực hiện [nội dung] theo [căn cứ đã xác nhận].
down|plan|Phạm vi|Nội dung triển khai áp dụng đối với [đối tượng đã xác định].
down|plan|Trách nhiệm|Trách nhiệm thực hiện theo [phân công đã được xác nhận].
down|plan,reply|Báo cáo|Đề nghị tổng hợp [nội dung] theo [thời hạn đã xác nhận].
down|reply|Đôn đốc|Đề nghị rà soát tiến độ đối với [nội dung được giao].
down|reply|Giải đáp|Đối với [vấn đề], nội dung trả lời đã được xác nhận là [nội dung].
any|report|Tách kỳ|Không gộp số liệu khác kỳ nếu chưa thống nhất phạm vi.
any|report|Chưa có dữ liệu|Chưa có dữ liệu xác minh đối với [chỉ tiêu].
any|clarify|Phân biệt|Phân biệt nội dung đã xác minh và nội dung còn cần đối chiếu.
any|plan|Đề xuất|Thời gian dự kiến: [thời gian đã xác nhận là dự kiến].
any|submission|Điều kiện|Nội dung còn cần làm rõ: [điều kiện chưa xác định].
any|comment|Quan điểm|Chỉ ghi ý kiến của cơ quan khi đã được xác nhận.'''
cat={'version':'0.5','notice':'Khuyến nghị biên tập tự xây dựng, không phải danh mục pháp lý hoặc văn bản mẫu của cơ quan. Các dấu ngoặc vuông là trường cần điền; không được dùng làm dữ kiện.','terms':[dict(zip(('term','meaning'),x.split('|',1))) for x in terms.splitlines()], 'profiles':profiles,'phrases':[{'relation':r,'kinds':k.split(','),'purpose':p,'text':t} for r,k,p,t in (x.split('|',3) for x in phrases.splitlines())], 'relations':{'up':{'title':'Gửi cấp trên','guidance':'Báo cáo, trình hoặc đề nghị xem xét; không tự quyết thay cơ quan cấp trên.'},'peer':{'title':'Gửi ngang cấp','guidance':'Trao đổi, đề nghị phối hợp; không mặc định có thẩm quyền ra lệnh.'},'down':{'title':'Gửi cấp dưới','guidance':'Chỉ dùng giọng chỉ đạo khi phạm vi giao nhiệm vụ và thẩm quyền đã được xác nhận.'}},'sources':[{'url':'https://chinhphu.vn/?docid=199378&pageid=27160','scope':'Nghị định 30/2020/NĐ-CP, 05-03-2020: khung công tác văn thư; không quy định bắt buộc các dàn ý ở đây.'},{'url':'https://xaydungchinhsach.chinhphu.vn/quy-dinh-ve-cong-tac-van-thu-quan-ly-van-ban-the-thuc-ky-thuat-trinh-bay-van-ban-ban-sao-van-ban-viet-hoa-mau-trinh-bay-van-ban-hanh-chinh-119251023153016706.htm','scope':'Tổng quan 07-10-2026: phân biệt văn bản hành chính và chuyên ngành, trách nhiệm và thẩm quyền.'}]}
Path(__file__).with_name('catalog.json').write_text(json.dumps(cat,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(len(cat['terms']),len(profiles),len(cat['phrases']))
