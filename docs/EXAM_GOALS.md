# Mục tiêu thi Tin học

## Gia sư

1. Mở **Lớp giảng dạy → Học sinh → Mục tiêu thi**. Gia sư phụ trách cũng có thể chọn học sinh trong **Kiến thức của lớp**.
2. Từ **Phiên bản đã duyệt**, thêm một hoặc nhiều mục tiêu. Nếu chưa có, lọc theo tỉnh, kỳ thi và năm ở **Tra cứu đề và điểm chuẩn**. Chọn **Dùng đề** để điền thông tin tham khảo. Mỗi liên kết chỉ là một đầu mối. Kiểm tra đúng trường, bảng, năm, nguyện vọng, môn thi và phương thức.
3. Khi có đề mới, chọn **Tìm tài liệu mới trên web với Gemini**, **Mở Google** hoặc nhập nguồn trực tiếp. Gemini chỉ tìm khi có người bấm nút. Khi cập nhật theo năm, tạo phiên bản mới để giữ nguyên báo cáo cũ. Không chuyển tự động điểm chuẩn cũ sang năm mới.
4. Dán đề công khai và hướng dẫn chấm để Gemini gợi ý phần điểm, tag và độ khó. Kiểm tra lại trước khi lưu. Mỗi dòng là một phần điểm độc lập. Nếu các nhóm chấm phụ thuộc nhau, gộp phần phụ thuộc hoặc đặt đầy đủ tag tiên quyết. Không cộng cả điểm toàn bài và điểm từng nhóm. Không dùng tỉ lệ số test thay điểm. Nếu chưa rõ điểm thì chờ bổ sung tài liệu.
5. **Duyệt và lưu cho lớp** tạo phiên bản riêng. Quản trị viên có thể tạo hoặc ngừng phiên bản dùng chung tại **Lớp học → Kho đề mục tiêu**. Khi ngừng dùng, các báo cáo liên quan sẽ bị ẩn.
6. Chọn ngày thi dự kiến và điền tổng điểm các môn khác đã nhân hệ số nếu có. Bấm **Tính từ OJ** hoặc **Tạo đánh giá với Gemini**. Đọc lại số liệu, chỉnh nhận xét và xác nhận trước khi công bố cho gia đình. Gia sư có thể tự viết nếu API không hoạt động.
7. Mỗi tháng tạo và duyệt bản cập nhật. Hồ sơ hiển thị lần duyệt gần nhất của từng tháng theo cùng phiên bản. Tháng chưa đánh giá để trống. Gỡ mục tiêu sẽ ẩn lịch sử của mục tiêu đó.

## Phụ huynh

Trong **Hồ sơ học tập → Mục tiêu thi**, xem tổng quan của từng trường, sau đó chọn một mục tiêu để đọc nhận xét, điểm từng phần, gợi ý luyện tập, nguồn và lịch sử. Nếu hai trường dùng thang điểm khác nhau, xem khoảng cách tới mốc của từng trường. Các mốc lịch sử chỉ dùng tham khảo.

## Cách tính

- ERP dùng [tiêu chí của Hồ sơ học tập](LEARNING.md) trong 56 ngày, gồm bài trên lớp và tự luyện. Mỗi cặp tag và mức OJ được chấm riêng theo yêu cầu đề. Đánh giá của gia sư chỉ áp dụng với chủ đề đã dạy, đã công bố và đúng mức. Thiếu quyền đọc OJ sẽ tạm ngừng đánh giá tự động.
- Phần điểm có căn cứ khi mọi tag bắt buộc đều ở mức đã vững hoặc thành thạo. Tách điểm chưa đủ dữ liệu ra khỏi điểm cần luyện. Nếu tất cả đều chưa rõ, không thay bằng điểm 0. Độ bao phủ là số cặp tag và mức đã vững chia số cặp khác nhau, cộng mỗi phần chưa có tag vào mẫu số.
- Với chuyên 10, tổng tham khảo bằng điểm Tin có căn cứ nhân hệ số cộng điểm các môn khác đã quy đổi. Nếu thiếu điểm khác, chỉ hiển thị phần Tin. Với HSG THCS và HSG THPT, dùng trực tiếp mốc giải cùng bảng. Các quy tắc đặc thù, điểm sàn, ưu tiên, làm tròn và tiêu chí phụ phải xem trong nguồn. Không dùng mô hình này cho phương thức thi Toán để xét lớp Tin.
- Ưu tiên phần có nhiều điểm so với số kỹ năng cần cải thiện. Trong 14 ngày cuối, ưu tiên thêm các phần dễ tiếp cận. Trong 7 ngày cuối chọn một trọng tâm. Các ngưỡng là quy tắc thử nghiệm, chưa hiệu chuẩn bằng kết quả thi thực tế.
- Gemini nhận số liệu tổng hợp, tên kiến thức, trạng thái và thời gian còn lại khi tạo nhận xét. Không gửi tên, tài khoản học sinh, mã nguồn bài nộp hoặc ghi chú riêng. Hệ thống chặn nhận xét chứa chữ số, phần trăm và một số lời khẳng định kết quả. Gia sư vẫn phải xác minh nội dung. Không tự động tính xác suất đỗ.

## Vận hành

Mã sử dụng cấu hình Gemini có sẵn trong tệp .env cục bộ. Tìm trên web qua Gemini cần hạn mức Google Search. Khi hết lượt, có thể dùng kho nghiên cứu hoặc mở Google trực tiếp. Không dán dữ liệu riêng vào nội dung đề.

Chạy ERP theo [hướng dẫn hiện có](../erp/README.md) để áp dụng migration 0017 cho cơ sở dữ liệu được chọn. Tệp data/exam-research/nationwide.json dùng để tra cứu, không tự nhập bản ghi vào kho đã duyệt. Khởi động lại ERP khi thay tệp này. Bảng học sinh và lịch sử báo cáo chỉ được đọc theo quyền ERP.
