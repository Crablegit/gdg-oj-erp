# Thay đổi trên fork GDGoc OJ và GDG ERP

Fork này làm mới giao diện hai cổng và thêm trang tổng quan cho phụ huynh, dựa trên [repo gốc của nhóm](https://github.com/IUsedToHaveALife/gdg-oj-erp). Nhánh `feature/gemini-lesson-feedback` thêm phần nhận xét bằng Gemini và chuyển ERP sang Supabase (xem mục cuối).

## Nhận diện chung

- OJ và ERP dùng chung logo GDG, favicon, phông Archivo, dải bốn màu, bảng màu sáng và tối, cùng quy chuẩn bo góc và Liquid Glass.
- OJ lấy terminal, khối mã, ngoặc nhọn và con trỏ làm dấu hiệu nhận diện; ERP dùng biểu tượng lịch và tài liệu. Hai cổng dùng chung các họa tiết lưới chấm, bậc pixel, quỹ đạo, vòng màu và tia sáng.
- Icon điều hướng của phụ huynh lần lượt có màu xanh lam, đỏ, vàng và xanh lá. Ba mục chính của OJ dùng ba màu đầu. Icon giữ màu của mục khi được chọn.

## GDGoc OJ

- Tên hiển thị đổi thành GDGoc OJ; thanh điều hướng, trang tổng quan và màn hình đăng nhập được làm lại.
- Trang tổng quan đặt nút **Mở kho bài tập** lên đầu, kèm lối vào kỳ thi và bài nộp. Thanh điều hướng bỏ dấu đầu dòng và gạch chân mặc định.

## Trang dành cho phụ huynh

- Đăng nhập xong, phụ huynh vào **Theo dõi con** để xem lớp đang học, nhận xét gần nhất, điểm danh 14 ngày qua và buổi học tiếp theo.
- Mỗi nhận xét ghi kỳ và tác giả, cùng những gì gia sư đã viết về kết quả, khó khăn và việc cần làm tiếp. Phụ huynh có nhiều con thì đổi qua lại giữa các hồ sơ đã liên kết.
- Link **Xem bài luyện lập trình** mở thẳng phần luyện tập trong báo cáo. Phần tổng quan đọc dữ liệu ERP; báo cáo chi tiết lấy hoạt động luyện bài từ OJ.

## Tài liệu và trình chiếu

- [Slide bộ nhận diện (.pptx)](docs/Bo-nhan-dien-GDGoc-OJ-va-GDG-ERP.pptx) có 10 trang, mô tả từng họa tiết và cách dùng cho OJ, trang phụ huynh và slide 16:9. Chữ và hình mẫu đều sửa được trong PowerPoint.
- [Quy chuẩn nhận diện](docs/BRAND_GUIDELINES.md) ghi mã màu, kiểu chữ, sắc độ icon và cách dùng họa tiết.
- [Hướng dẫn chạy dự án](README.md#chạy-trên-máy-mới) và [ngữ cảnh kỹ thuật](docs/PROJECT_CONTEXT.md) ghi cách cài đặt, kiểm tra và các mốc bàn giao.

Biểu đồ luyện bài trong bản chạy thử trên máy dùng dữ liệu giả. Khi dựng DMOJ trên Debian, dùng quy trình cài của repo để áp giao diện và kiểm tra bộ chấm.

## Nhánh feature/gemini-lesson-feedback

- Gia sư nhận bản nháp nhận xét do Gemini viết, ở trang nhận xét sau buổi học và trang nhận xét theo ngày, tuần, tháng. Bản nháp dựa trên số liệu học sinh trong ERP và OJ, bộ tiêu chí và tài liệu của trung tâm. Gia sư sửa rồi mới gửi.
- Nhận xét theo tháng mở rộng thành theo ngày, tuần hoặc tháng; nhận xét tháng cũ giữ nguyên.
- Khi `.env` có `DATABASE_URL`, ERP lưu dữ liệu trên Supabase trong schema riêng `erp`. Có sẵn 30 học sinh giả để thử.
- Chi tiết ở [hướng dẫn ERP](erp/README.md) và [ngữ cảnh dự án](docs/PROJECT_CONTEXT.md).
