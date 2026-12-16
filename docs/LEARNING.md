# Hồ sơ học tập

Xem thêm [mục tiêu thi chuyên và HSG](EXAM_GOALS.md).

## Cách sử dụng

1. Gia sư phụ trách hoặc quản trị viên mở **Lớp học → chọn lớp → Kiến thức của lớp**. Chọn chủ đề từ 44 tag A01–D07 trong bản mẫu CSATOJ ngày 28/10/2026. Thêm bản nháp, đặt thứ tự và điểm mục tiêu, đánh dấu đã dạy, chọn công bố rồi lưu. Bỏ công bố để ẩn và giữ lịch sử.
2. Chọn học sinh đang ghi danh ở đầu trang, bấm **Xem**. Với từng chủ đề đã dạy, đánh dấu mức độ làm được. Nếu thay kết luận tự động, nhập lý do để phụ huynh xem. Chọn lại **Tự động** để hủy ghi đè. Lịch sử lưu người sửa, thời điểm, mức đánh giá, kết luận tự động lúc lưu và lý do.
3. Học sinh đăng nhập OJ, mở đề và chọn một trong bốn mức hỗ trợ. Có thể cập nhật khi nộp hoặc mở lại bài. Mức hỗ trợ do học sinh tự khai và dùng chung cho bài đó.
4. Phụ huynh mở hồ sơ của con. Phần trên luôn tính đến hôm nay, bao gồm trên lớp, về nhà và tự luyện. Bấm vào từng chủ đề để xem số bài đúng, bài nâng cao và ý kiến gia sư. Bộ lọc bên dưới chỉ áp dụng cho phần chi tiết và nhận xét theo kỳ.

## Căn cứ tính điểm

Dùng lượt nộp của tài khoản OJ liên kết và quyền đọc contest hiện có. Khi thiếu quyền một phần, tạm ngừng kết luận tự động. Mỗi bài được tính một lần trong cửa sổ 28 ngày, lấy các lần sai trước AC chính thức đầu tiên. Loại lượt đang chấm, chấm thử, lỗi hệ thống và hủy khi dùng API mới có khóa. Với từng tag, gộp hai cửa sổ liên tiếp, lấy kết quả cửa sổ mới hơn cho bài trùng. Không suy diễn độ khó từ mã tag.

| Thành phần | Trọng số cơ sở | Cách tính |
|---|---:|---|
| Tỉ lệ đúng | 30% | Bài trong 28 ngày gần nhất có trọng số gấp đôi. Bài dưới mục tiêu nhân 0,6. |
| Nâng cao | 15% | Tỉ lệ đúng trên mức mục tiêu của lớp. Nếu mục tiêu đã là 2000 thì dùng bài 2000. |
| Tự giải và thử lại | 10% | 5% theo tự giải, gợi ý, gia sư, lời giải tương ứng 100, 70, 40, 10. 5% theo trung bình 1/(1 + 0,15 × số lần sai) trên bài đúng. |
| Thời gian | 10% | Ít nhất 3 bài tự giải đúng có thời gian từ 60 giây. Lấy trung bình tỉ số thời gian tham chiếu chia thời gian quan sát, tối đa 1. Mốc thử nghiệm lần lượt 15, 25, 35, 45, 55, 65 phút cho 800, 1000, 1200, 1500, 1800, 2000 điểm. |
| Duy trì | 15% | Có ít nhất hai tuần luyện. Tính số tuần có bài đúng chia số tuần có thử bài, theo nhóm 7 ngày lùi từ hôm nay. |
| Gia sư | 20% | Cần hướng dẫn 0, làm được một phần 50, tự làm được 80, vận dụng nâng cao 100. |

Bỏ thành phần thiếu dữ liệu rồi chuẩn hóa phần còn lại. Cần 5 bài khác nhau thuộc chủ đề trong 56 ngày. Từ 85 điểm, đúng ít nhất 70% bài nâng cao và tự giải đúng ít nhất hai bài nâng cao mới đạt **Thành thạo**. Từ 70 điểm, thử ít nhất hai bài từ mức mục tiêu, đúng ít nhất 60% và có bài đúng không ghi nhận xem lời giải hoặc gia sư hướng dẫn mới đạt **Đã vững**. Còn lại từ 45 điểm là **Đang củng cố**, thấp hơn là **Cần hỗ trợ**. Các mốc là đề xuất ban đầu, cần đối chiếu với gia sư trước khi áp dụng rộng.

## Nhận xét nhanh

[learning.py](../erp/center/learning.py) có 21 mã cố định. So sánh hai giai đoạn 28 ngày ở cùng mức điểm, mỗi mức lấy trọng số bằng số bài nhỏ hơn giữa hai kỳ. Cần ít nhất 5 bài đối chiếu. Thay đổi từ 10 điểm phần trăm mới kết luận tăng hoặc giảm. Dùng mục tiêu cao nhất trong các chủ đề đã dạy và công bố khớp bài, mặc định 1200 khi chưa có.

Chỉ báo chuyển sang bài dễ hơn khi có ít nhất 5 bài trên mục tiêu được mở lần đầu trong 28 ngày và đã quan sát đủ 7 ngày. Ít nhất 60% phải có thời gian dưới 5 phút, chuyển sang bài ở hoặc dưới mục tiêu, không AC, không quay lại và không nộp thêm trong ít nhất 7 ngày. Không kết luận về tính cách. Chỉ phát hiện được chuyển bài trực tiếp hoặc mở tiếp trong 45 giây sau khi rời trang.

Khi có trên 3 mã đủ điều kiện và đã cấu hình Gemini, chỉ gửi các câu mẫu kèm số liệu tổng hợp, không gửi tên, tài khoản, mã nguồn hay lý do của gia sư. Chỉ chấp nhận đúng 3 mã khác nhau trong danh sách, giữ mã chuyển bài nếu có. ERP lưu lựa chọn theo hàm băm của bộ ứng viên. Khi thiếu khóa, quá thời gian hoặc mã sai, dùng thứ tự theo quy tắc. Phần nhận xét gia sư vẫn độc lập.

## Vận hành

- Trên Debian thử nghiệm đã có GDG OJ, cập nhật mã dự án trong /opt/gdg-oj/project và dùng quy trình nâng cấp của dự án. Bộ cài giao diện chép ứng dụng gdg_catalog, cần chạy migration 0002_clock, thu thập tài nguyên tĩnh và khởi động lại web. Script deploy/update-catalog.sh còn nhập kho bài mẫu, chỉ dùng trên máy demo phù hợp.
- Bộ cài tạo /etc/gdg-oj/learning.key riêng. Chuyển khóa qua kênh bảo mật vào learning.key trong thư mục trạng thái ERP đang dùng (.local/erp, .local/erp-supabase hoặc GDG_ERP_STATE). Chỉ cấp quyền đọc cho dịch vụ. Không dùng khóa này thay token contest. Kết nối qua loopback hoặc đường hầm SSH. Thiếu khóa thì không có dữ liệu đồng hồ, hỗ trợ và phân loại bài để tính theo tag.
- Khởi động lại ERP theo [hướng dẫn](../erp/README.md) để áp dụng migration 0016_learning. Giữ tệp data/csatoj-sample/coverage.json khi đóng gói.
- Máy chủ đồng bộ khoảng 15 giây/lần, chỉ một tab được tính giờ. Dừng khi mất nhịp quá 45 giây, sau 15 phút không tương tác, tạm nghỉ, chuyển bài hoặc đạt AC. Không thu phím gõ hay theo dõi ứng dụng khác. Thời gian chỉ là ước lượng, đặc biệt khi viết mã ở IDE ngoài, mất mạng hoặc trình duyệt hạn chế tab nền.
- Kiểm thử ERP bằng lệnh python erp/manage.py test center. Trên máy ảo mẫu cô lập, chạy deploy/check-learning.py qua manage.py shell của OJ. Kịch bản tạo dữ liệu giả trong giao dịch rồi hoàn tác.
