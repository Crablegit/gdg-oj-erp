# Giáo trình C++ nâng cao

Tài liệu mẫu của trung tâm cho lớp C++ nâng cao (khối 9–10). Mỗi bài ghi mục tiêu, lỗi thường gặp và việc nên luyện.

## Các bài học

### Mảng một chiều
Mục tiêu: khai báo mảng đủ lớn, duyệt, tính tổng, tìm lớn nhất, đếm theo điều kiện.
Lỗi thường gặp: khai báo mảng thiếu kích thước theo ràng buộc; dùng int khi tổng vượt 2 tỉ (cần long long).
Nên luyện: tổng các phần tử chẵn, đếm phần tử lớn hơn trung bình; kiểm tra với n lớn nhất của đề.

### Mảng hai chiều
Mục tiêu: duyệt theo hàng, cột, đường chéo; xử lý ô lân cận.
Lỗi thường gặp: đảo chỉ số hàng và cột; ra ngoài biên khi xét ô lân cận.
Nên luyện: tổng từng hàng, đếm ô lớn hơn mọi ô kề; vẽ bảng nhỏ ra giấy trước khi code.

### Xâu ký tự
Mục tiêu: dùng string, getline, duyệt ký tự, đếm và biến đổi xâu.
Lỗi thường gặp: trộn cin với getline làm mất dòng; so sánh ký tự với chuỗi.
Nên luyện: chuẩn hóa họ tên, đếm từ trong câu.

### Hàm và tham chiếu
Mục tiêu: viết hàm, truyền tham chiếu để sửa biến, tách bài thành nhiều hàm nhỏ.
Lỗi thường gặp: truyền giá trị nên hàm không sửa được biến gốc; hàm thiếu return ở một nhánh.
Nên luyện: hàm hoán đổi hai số, hàm đọc mảng dùng chung cho nhiều bài.

### Sắp xếp
Mục tiêu: dùng sort với hàm so sánh, sắp xếp theo nhiều tiêu chí.
Lỗi thường gặp: hàm so sánh trả về true khi bằng nhau; sắp xếp mà làm mất thứ tự gốc khi đề cần giữ.
Nên luyện: sắp xếp học sinh theo điểm giảm dần, cùng điểm thì theo tên.

### Tìm kiếm nhị phân
Mục tiêu: tìm trên mảng đã sắp xếp, dùng lower_bound, upper_bound; tìm kiếm nhị phân theo đáp án.
Lỗi thường gặp: vòng lặp không dừng do cập nhật lo, hi sai; quên sắp xếp trước khi tìm.
Nên luyện: đếm số phần tử trong đoạn [a, b]; tự kiểm tra với mảng 1 và 2 phần tử.

### Đệ quy
Mục tiêu: viết hàm đệ quy có điểm dừng rõ ràng; hiểu cây lời gọi.
Lỗi thường gặp: thiếu điểm dừng gây tràn bộ nhớ; tính lặp lại nhiều lần một giá trị.
Nên luyện: tính giai thừa, Fibonacci có ghi nhớ, sinh các xâu nhị phân độ dài n.

### Ôn tập
Mục tiêu: chọn đúng cấu trúc dữ liệu và kiểu số cho từng ràng buộc.
Lỗi thường gặp: không ước lượng độ phức tạp nên quá thời gian; tràn số.
Nên luyện: làm lại bài cũ bị quá thời gian và ghi ra vì sao cách cũ chậm.
