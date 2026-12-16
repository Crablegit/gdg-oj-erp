# Giáo trình Thuật toán thi học sinh giỏi

Tài liệu mẫu của trung tâm cho lớp Thuật toán thi HSG (khối 10–12). Mỗi bài ghi mục tiêu, lỗi thường gặp và việc nên luyện.

## Các bài học

### Độ phức tạp thuật toán
Mục tiêu: ước lượng số phép tính từ ràng buộc để chọn thuật toán (khoảng 10^8 phép tính mỗi giây).
Lỗi thường gặp: dùng hai vòng lặp lồng nhau khi n tới 10^5.
Nên luyện: với mỗi bài, ghi ra độ phức tạp trước khi code.

### Mảng cộng dồn
Mục tiêu: tính tổng đoạn trong O(1) bằng mảng cộng dồn một chiều và hai chiều.
Lỗi thường gặp: lệch chỉ số khi tính tổng đoạn [l, r]; quên dùng long long.
Nên luyện: trả lời nhiều truy vấn tổng đoạn, đếm đoạn con có tổng bằng k.

### Hai con trỏ
Mục tiêu: duyệt hai đầu hoặc cửa sổ trượt trên mảng đã sắp xếp hoặc dãy không âm.
Lỗi thường gặp: điều kiện di chuyển con trỏ sai làm bỏ sót đáp án.
Nên luyện: tìm đoạn con dài nhất có tổng không vượt S.

### Tham lam
Mục tiêu: chọn tiêu chí tham lam và tự kiểm chứng bằng phản ví dụ.
Lỗi thường gặp: tin vào cách tham lam chưa chứng minh; sắp xếp sai tiêu chí.
Nên luyện: xếp lịch nhiều hoạt động nhất; thử phản ví dụ nhỏ trước khi nộp.

### Quy hoạch động cơ bản
Mục tiêu: xác định trạng thái, công thức truy hồi, giá trị cơ sở và thứ tự tính.
Lỗi thường gặp: trạng thái thiếu thông tin; quên khởi tạo giá trị cơ sở.
Nên luyện: đếm cách đi cầu thang, dãy con tăng dài nhất, cái túi cơ bản.

### Duyệt đồ thị BFS và DFS
Mục tiêu: biểu diễn đồ thị bằng danh sách kề, duyệt BFS để tìm đường đi ngắn nhất không trọng số, DFS để đếm thành phần liên thông.
Lỗi thường gặp: quên đánh dấu đỉnh đã thăm; đệ quy DFS quá sâu.
Nên luyện: đếm số vùng trên bảng, tìm số bước ít nhất trong mê cung.

### Đường đi ngắn nhất
Mục tiêu: dùng Dijkstra với hàng đợi ưu tiên cho cạnh không âm.
Lỗi thường gặp: dùng BFS cho đồ thị có trọng số; không bỏ qua phần tử cũ trong hàng đợi.
Nên luyện: đường đi ngắn nhất giữa hai thành phố, in cả đường đi.

### Ôn tập đề thi
Mục tiêu: chia thời gian làm bài, lấy điểm từng subtask trước, kiểm tra kỹ dữ liệu biên.
Lỗi thường gặp: dồn hết thời gian vào một bài; không có lời giải cho subtask nhỏ.
Nên luyện: làm đề thi thử trong đúng thời gian, sau đó viết lại lời giải bài sai.
