# Giáo trình Python cơ bản

Tài liệu mẫu của trung tâm cho lớp Python cơ bản (khối 6–8). Mỗi bài ghi mục tiêu, lỗi thường gặp và việc nên luyện. Nhóm sửa hoặc thêm bài tùy ý; giữ mỗi bài dưới một tiêu đề ###.

## Các bài học

### Biến và kiểu dữ liệu
Mục tiêu: đặt tên biến rõ nghĩa, phân biệt số nguyên, số thực và chuỗi, đọc dữ liệu bằng input() và đổi kiểu bằng int(), float().
Lỗi thường gặp: quên đổi input() sang số nên cộng chuỗi thay vì cộng số; đặt tên biến một chữ cái khó đọc.
Nên luyện: bài nhập hai số và in tổng, hiệu, tích; tự giải thích vì sao "2" + "3" cho ra "23".

### Câu lệnh if
Mục tiêu: viết điều kiện với if, elif, else; dùng and, or; xét đủ các trường hợp.
Lỗi thường gặp: nhầm = với ==; bỏ sót trường hợp bằng nhau ở biên (ví dụ điểm đúng bằng 5); thụt lề sai.
Nên luyện: bài xếp loại điểm, bài năm nhuận; trước khi nộp, tự thử các giá trị ở biên.

### Vòng lặp for
Mục tiêu: dùng for với range(), tính tổng, đếm, tìm lớn nhất; hiểu range(a, b) không gồm b.
Lỗi thường gặp: lệch một đơn vị ở range (thiếu hoặc thừa số cuối); khởi tạo biến tổng bên trong vòng lặp.
Nên luyện: tính tổng 1..n, đếm số chẵn, in bảng cửu chương; thử lại với n = 0 và n = 1.

### Vòng lặp while
Mục tiêu: lặp khi chưa biết trước số lần; viết điều kiện dừng đúng và chắc chắn biến điều kiện thay đổi trong vòng lặp.
Lỗi thường gặp: nhầm điều kiện dừng nên lặp vô hạn hoặc dừng sớm; quên cập nhật biến đếm.
Nên luyện: tách các chữ số của một số, tìm ước chung lớn nhất; tự ghi ra giá trị biến sau mỗi vòng để kiểm tra điều kiện dừng.

### Chuỗi
Mục tiêu: duyệt từng ký tự, cắt chuỗi, dùng len(), upper(), lower(), đếm ký tự.
Lỗi thường gặp: nhầm chỉ số bắt đầu từ 0; quên rằng chuỗi không sửa trực tiếp được.
Nên luyện: đếm nguyên âm, đảo chuỗi, kiểm tra chuỗi đối xứng.

### Danh sách
Mục tiêu: tạo, thêm, duyệt danh sách; tính tổng, lớn nhất; dùng sorted().
Lỗi thường gặp: truy cập vượt chỉ số; sửa danh sách trong lúc đang duyệt.
Nên luyện: đọc n số rồi in số lớn thứ hai, đếm số lần xuất hiện.

### Hàm
Mục tiêu: tách chương trình thành hàm có tham số và giá trị trả về; dùng lại hàm.
Lỗi thường gặp: in ra thay vì return; dùng biến toàn cục thay cho tham số.
Nên luyện: viết hàm kiểm tra số nguyên tố rồi dùng nó để đếm số nguyên tố nhỏ hơn n.

### Ôn tập
Mục tiêu: kết hợp if, vòng lặp, danh sách và hàm để giải bài trọn vẹn.
Lỗi thường gặp: đọc đề vội, bỏ sót ràng buộc; không thử ví dụ của đề trước khi nộp.
Nên luyện: làm lại một bài cũ chưa đạt trọn điểm, viết ra từng bước trước khi code.
