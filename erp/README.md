# GDG ERP

GDG ERP là phần mềm quản lý của trung tâm: hồ sơ học sinh, phụ huynh và gia sư, lớp học, lịch học, điểm danh, học phí, thù lao gia sư và nhận xét gửi phụ huynh. Gia sư có thể nhờ Gemini viết bản nháp nhận xét từ dữ liệu của học sinh.

## Khởi động

Chạy lệnh sau ở thư mục gốc dự án và giữ cửa sổ PowerShell mở trong lúc dùng. Lần đầu cần Python và mạng để cài các gói trong `erp/requirements.txt`. Nếu ERP đang chạy sẵn thì chỉ cần mở trang web.

```powershell
.\start-erp.ps1
```

Mở [GDG ERP](http://127.0.0.1:18766/). Tài khoản quản trị là `damn`. Khi tạo cơ sở dữ liệu mới, ERP sinh một mật khẩu riêng và ghi vào [first-admin.json](../.local/erp/first-admin.json). Đổi mật khẩu tại **Phân quyền → Sửa**.

ERP chỉ nhận kết nối từ chính máy này (loopback), ở cổng 18766. Dữ liệu nằm trong `.local/erp/erp.sqlite3`, khóa phiên nằm cùng thư mục, và các lần khởi động sau dùng lại dữ liệu cũ. Nếu `.env` có `DATABASE_URL`, ERP lưu dữ liệu trên Supabase (xem [Dùng Supabase làm database](#dùng-supabase-làm-database)). OJ chạy riêng ở cổng 18765. Logo GDG trong ERP là bản sao từ giao diện OJ.

Hai lưu ý khi chạy:

- Hãy chạy ERP trong một terminal bình thường. Khi ERP được bật qua khung xem trước của ứng dụng Claude, các lượt gọi Gemini nhiều lần bị treo quá 30 giây, trong khi cùng code chạy từ terminal chỉ mất khoảng 3 giây.
- Mỗi cổng chỉ chạy một ERP. Trên Windows, hai bản có thể cùng mở một cổng mà không báo lỗi rồi trả lời lẫn lộn, nên lệnh khởi động sẽ từ chối chạy nếu cổng đã có ERP khác.

## Ai được làm gì

| Vai trò | Phạm vi |
| --- | --- |
| Quản trị viên | Quản lý hồ sơ, lớp, lịch, điểm danh, khoản thu và tài khoản. |
| Gia sư | Xem lớp hiện tại, các buổi mình được phân công và thù lao theo tháng. Điểm danh những buổi mình phụ trách trong kỳ còn mở. |
| Phụ huynh | Xem lớp, lịch, điểm danh và học phí của các con đã liên kết. |
| Học sinh | Xem lớp, lịch, điểm danh và học phí của chính mình. |

## Từ hồ sơ đến học phí

1. Tạo hồ sơ ở **Gia sư**, **Phụ huynh** và **Học sinh**. Trang chi tiết học sinh có lịch sử ghi danh, điểm danh và giao dịch, tùy quyền người xem. Quản trị viên liên kết học sinh với phụ huynh ngay trên hồ sơ phụ huynh.
2. Tạo lớp trong **Lớp học**: chọn gia sư, học sinh, học phí và thù lao mỗi buổi. Trang lớp có thông tin chung, danh sách học sinh và lịch từng buổi. Khi thêm buổi, có thể đặt lịch lặp theo tuần; ERP kiểm tra trùng lịch trước khi lưu cả đợt. Giờ trong lịch là giờ Việt Nam.
3. Tab **Học sinh** của trang lớp dùng để ghi danh, đặt học phí riêng cho từng em và kết thúc ghi danh. Thay đổi ở lớp chỉ áp dụng cho các buổi từ hôm nay trở đi chưa điểm danh. Buổi đã điểm danh giữ nguyên danh sách, gia sư và đơn giá lúc đó. Quản trị viên có thể hủy buổi chưa điểm danh, kèm lý do. Lịch sử lớp ghi lại việc ghi danh, đổi phân công và đổi trạng thái.
4. **Kế toán** dùng để đối soát dòng tiền, công nợ và thù lao. Buổi **Có mặt** và **Vắng không phép** đều tính học phí theo đơn giá của buổi. Quản trị viên ghi nhận khoản thu và hoàn tiền. Hết tháng thì đối soát và chốt kỳ để ghi chi thù lao. Điều chỉnh khoản phải thu sau khi chốt được lưu riêng, kèm lý do và người ghi.
5. **Phân quyền** dùng để tạo tài khoản, chọn vai trò và hồ sơ đi kèm. Quản trị viên có thể đặt lại mật khẩu, đổi hồ sơ liên kết và khóa quyền đăng nhập.

## Contest và điểm OJ

1. Bật OJ bằng `./start-oj.ps1` và ERP bằng `./start-erp.ps1`. Trong **Học sinh**, mở hồ sơ, chọn **Cập nhật liên kết** và nhập tên đăng nhập OJ của em đó. ERP tra mã hồ sơ trên OJ và kiểm tra trùng trước khi lưu. Chỉ quản trị viên được ghép hoặc gỡ tài khoản.
2. Từ **Lớp học → Lịch học**, mở buổi cần gắn, chọn **Contest và điểm OJ**, nhập mã contest (ví dụ `gdgkhoidong`) vào mục **Trên lớp**, **Bài tập về nhà** hoặc **Khác**, rồi chọn **Gắn contest**. Mỗi mục gắn được nhiều contest; từng contest có thể xem bảng điểm, đồng bộ hoặc gỡ riêng. Quản trị viên và gia sư phụ trách buổi đều quản lý được contest của buổi.
3. Bảng điểm hiện tổng điểm chính thức, điểm từng bài và số lượt nộp của mỗi học sinh trong buổi. OJ quyết định ai được xem bảng điểm và tên bài. Các trường hợp chưa ghép tài khoản, chưa tham gia, đã tham gia nhưng chưa nộp, hoặc bị loại đều có trạng thái riêng.
4. Trong lúc ERP chạy, cứ mỗi 60 giây nó cập nhật contest của các buổi chưa hủy. Khi OJ chấm lại và tính lại bảng xếp hạng, lần đồng bộ sau lấy điểm mới, kể cả khi điểm giảm. Bấm **Đồng bộ ngay** để lấy điểm tức thì, hoặc tải lại trang để xem lần đồng bộ nền gần nhất. Khi mất kết nối, ERP giữ điểm và thời gian của lần đồng bộ thành công gần nhất.

### Cấp quyền cho contest riêng tư

Contest công khai dùng được ngay. Với contest riêng tư, quản trị viên tạo một tài khoản đọc trên OJ cho mỗi lớp trong ERP. Ví dụ, lớp có đường dẫn `/classes/12/` dùng tài khoản OJ `erpclass12`.

1. Trên OJ, tạo tài khoản thường `erpclass12` do quản trị viên giữ. Trong trang sửa hồ sơ của tài khoản này, tạo API token.
2. Trên máy chạy ERP, chạy `python erp/manage.py set_oj_reader 12` rồi nhập token khi được hỏi. Token được lưu trong thư mục dữ liệu của ERP. Đổi token trên OJ thì chạy lại lệnh này.
3. Trong trang quản trị OJ, mở contest riêng tư, bật hiển thị cho người có quyền, rồi thêm `erpclass12` vào danh sách **View contest scoreboard**. Quay lại buổi học của lớp 12 và gắn mã contest. Muốn thu hồi quyền, bỏ tài khoản khỏi danh sách này.

## Báo cáo luyện bài

Trong **Học sinh → Báo cáo học tập**, phụ huynh chọn xem theo tuần, tháng hoặc toàn bộ lịch sử. Mặc định báo cáo tính bài tự chọn ngoài giờ và bài về nhà, theo giờ Việt Nam. Mỗi bài chỉ tính một lần trong kỳ dù con nộp lại nhiều ngày. Một bài chỉ được tính là đúng khi OJ đã chấm chính thức và cho trọn điểm.

Với contest riêng tư, tài khoản đọc của lớp cần cả quyền **View contest scoreboard** và **View contest submissions** thì báo cáo mới lấy được lịch sử lượt nộp. Nếu OJ chưa cho phép, báo cáo ghi là thiếu dữ liệu.

## Bảng xếp hạng lớp

Mở trang lớp rồi bấm **Bảng xếp hạng**, sau đó chọn **Theo tuần** hoặc **Theo tháng**. Nút **Kỳ trước** và **Kỳ sau** dùng để xem kỳ khác. ERP tự tính điểm cho mọi học sinh ghi danh trong lớp ở kỳ đó, từ bài làm trên OJ và dữ liệu điểm danh, contest.

| Phần điểm | Cách tính |
| --- | --- |
| Bài làm được | Mỗi bài chỉ tính lần làm đúng đầu tiên, nếu lần đó rơi vào kỳ đang xem. Điểm = 10 × (rating của bài ÷ 1000) × hệ số mức nhận thức (A 1,0 đến F 1,5) × hệ số nộp sai. |
| Nộp sai | Mỗi lần nộp sai trước khi làm đúng trừ 10% điểm bài, giữ lại ít nhất 50%. Lỗi biên dịch không tính là sai. |
| Thưởng BTVN | Làm đúng bài về nhà trong 48 giờ sau buổi học được thêm 50% điểm bài. Làm đúng trước buổi học kế tiếp của lớp được thêm 30%. Nếu lớp chưa có buổi kế tiếp thì hạn là 7 ngày. |
| Chuyên cần | 3 điểm cho mỗi buổi có mặt. |
| Luyện đều | 2 điểm cho mỗi ngày có nộp bài trên OJ, tối đa 5 ngày mỗi tuần. |
| Contest trên lớp | Mỗi contest mục Trên lớp: 20 × điểm của con ÷ điểm cao nhất lớp. |
| Vượt mức | 5 điểm mỗi khi con làm đúng một bài có rating cao hơn mọi bài con từng làm đúng. |

Học sinh bằng điểm nhau được xếp cùng hạng. Quản trị viên và gia sư thấy điểm từng phần. Học sinh và phụ huynh thấy thứ hạng và tổng điểm của cả lớp; dòng của chính mình hoặc của con được tô đậm.

Kỳ đang diễn ra là điểm tạm tính, cập nhật khoảng 2 phút một lần. Khi kỳ đã kết thúc, quản trị viên bấm **Chốt kỳ và ghi nhận top 3**. Từ lúc đó điểm được giữ nguyên dù OJ chấm lại. Quản trị viên đánh dấu **Đã trao** cho từng em trong top 3 khi trao thưởng. Bấm **Mở lại kỳ** thì xóa bản chốt và tính lại từ dữ liệu hiện tại.

Để tính điểm, ERP gọi API hoạt động của OJ với `detail=1`. OJ trả thêm kết quả từng lượt nộp, rating và mức nhận thức của bài. OJ cũ chưa có thay đổi này trong `ui/gdg_urls.py` thì phải cài lại giao diện OJ (`ui/install.py`) rồi khởi động lại `gdg-web`.

## Nhận xét gửi phụ huynh

ERP có hai loại nhận xét. Cả hai đều có nút **Gợi ý bằng Gemini**. Gemini chỉ viết bản nháp; gia sư đọc, sửa, rồi tự bấm gửi. Biến `GDG_FEEDBACK_MODEL` và Ollama của phiên bản cũ không còn được dùng.

### Nhận xét sau buổi học

Sau khi điểm danh, gia sư phụ trách hoặc quản trị viên bấm **Viết nhận xét** cạnh tên học sinh trên trang buổi học. Trang này có bảng số liệu của học sinh theo sáu tiêu chí: hoàn thành bài về nhà, tần suất luyện tập, tiến bộ theo thời gian, điểm danh, điểm contest OJ và nhận xét cũ. Mỗi tiêu chí có mức đánh giá và số liệu lấy từ ERP và OJ.

1. Bấm **Gợi ý bằng Gemini** để nhận bản nháp gồm ba dòng ngắn và một đoạn nhận xét thêm.
2. Sửa bản nháp. **Lưu nháp** cất nội dung lại, phụ huynh chưa thấy. **Gửi phụ huynh** đưa nhận xét lên trang **Theo dõi con** và báo cáo học tập.
3. Khi OJ chưa kết nối hoặc học sinh chưa ghép tài khoản, các tiêu chí về luyện bài ghi "Chưa có dữ liệu" và bản nháp bỏ qua phần đó.

### Nhận xét theo ngày, tuần hoặc tháng

Trên hồ sơ học sinh, gia sư hoặc quản trị viên chọn **Viết nhận xét học tập**. Trang có ba tab:

- **Theo ngày**: nhận xét cho một ngày.
- **Theo tuần**: nhận xét cho cả tuần, từ thứ Hai đến Chủ nhật. Chỉ cần chọn một ngày bất kỳ trong tuần.
- **Theo tháng**: nhận xét cho một tháng.

Không chọn được ngày, tuần hay tháng trong tương lai. Mỗi gia sư có một nhận xét cho mỗi kỳ; công bố lại cùng kỳ thì nội dung cũ được cập nhật.

Bản nháp Gemini ở trang này dựa trên dữ liệu trong đúng kỳ đang chọn: điểm danh và nội dung các buổi, điểm contest, bài về nhà, số ngày luyện và số bài đúng trên OJ so với kỳ liền trước, cùng các nhận xét sau buổi học trong kỳ và nhận xét kỳ trước. Gemini điền ba dòng nhận xét nhanh và ô **Nhận xét tổng quát**; ô nhận xét riêng của gia sư được giữ nguyên. Phụ huynh thấy ô này trong phần **Nhận xét thêm** của gia sư, không có nhãn AI. Nếu kỳ đang chọn chưa có số liệu nào (các buổi chưa điểm danh, chưa có kết quả luyện bài), ERP không gọi Gemini mà nhắc gia sư điểm danh, chọn kỳ khác hoặc tự viết. Nhờ vậy bản nháp không khen chung chung và đỡ tốn lượt gọi.

Trang **Theo dõi con** hiện nhận xét của kỳ gần nhất, kèm nhãn như "Tuần 07/12 – 13/12/2026". **Báo cáo học tập** liệt kê mọi nhận xét có thời gian giao với khoảng đang xem, mới nhất lên trước. Nhận xét tháng cũ vẫn còn và được xếp vào kỳ tháng. Link cũ dạng `?month=YYYY-MM` vẫn mở đúng trang.

### Gemini viết nháp dựa vào đâu

Gemini không tự đọc được dữ liệu của ERP. Trước mỗi lần gọi, ERP tự lấy dữ liệu cần thiết rồi gửi kèm cho Gemini (cách làm này gọi là RAG). Có ba nguồn:

1. **Số liệu của học sinh trong ERP và OJ**: sáu tiêu chí ở trên, cùng khối lớp, tên lớp, ghi chú điểm danh, nội dung các buổi con vắng, và dòng **So với cả lớp** (tỉ lệ có mặt và tỉ lệ bài contest đã thử của cả lớp, không có tên học sinh khác).
2. **Bộ tiêu chí** trong [`center/feedback_rubric.md`](center/feedback_rubric.md), chỉ dùng cho nhận xét sau buổi học. Với mỗi tiêu chí, ERP gửi đúng đoạn ứng với mức của học sinh. Nhóm sửa câu chữ và câu mẫu trong tệp này; giữ nguyên mã tiêu chí sau `##` và mã mức sau `###`.
3. **Tài liệu của trung tâm** trong thư mục [`center/knowledge/`](center/knowledge/). Hiện có giáo trình mẫu của ba lớp (Python cơ bản, C++ nâng cao, Thuật toán thi HSG) và quy ước viết nhận xét. Mỗi lần gợi ý, ERP lấy tối đa hai mục khớp với nội dung buổi học, tên lớp và nhận xét cũ, cộng một mục hướng dẫn cho mỗi tiêu chí yếu, ví dụ "Khi con vắng học". Tên các mục đã dùng hiện dưới bảng số liệu để gia sư biết bản nháp dựa vào đâu.

Việc tìm trong tài liệu chạy ngay trên máy: so khớp từ khóa (BM25), không phân biệt dấu tiếng Việt, không gọi API nên không tốn lượt Gemini. Thêm hoặc sửa tệp xong là ERP dùng ngay. Khi viết tài liệu mới, mở đầu tệp bằng một tiêu đề `#` làm tên tài liệu, và đặt mỗi mục (ví dụ một bài học) dưới một tiêu đề `###`, gồm mục tiêu, lỗi thường gặp và việc nên luyện.

Trước khi gửi, ERP thay họ tên học sinh bằng "con" và bỏ số điện thoại, email. Tiêu chí không có dữ liệu chỉ được ghi là "không có dữ liệu", không kèm lý do. (Khi gửi kèm lý do "chưa ghép tài khoản OJ", Gemini từng khuyên phụ huynh tự đi ghép tài khoản.)

### Cài khóa Gemini

Chép [`.env.example`](../.env.example) thành `.env` ở thư mục gốc dự án, rồi dán khóa vào dòng `GEMINI_API_KEY=`. Git bỏ qua tệp `.env`. ERP đọc lại tệp này mỗi lần cần khóa, nên sửa xong không phải khởi động lại. Nếu máy có biến môi trường cùng tên thì biến môi trường được ưu tiên.

Từ giữa năm 2026, khóa mới của Google AI Studio bắt đầu bằng `AQ.` và có dấu chấm. Hãy chép bằng nút sao chép và đừng để ký tự thừa phía trước. Đổi mô hình bằng `GDG_GEMINI_MODEL`, mặc định là `gemini-3.5-flash`. Khi chưa có khóa, nút gợi ý bị tắt nhưng gia sư vẫn tự viết và gửi nhận xét được.

Gói miễn phí của Gemini chỉ cho 20 lượt gọi mỗi ngày cho mỗi mô hình, tính riêng từng mô hình. Khi hết lượt, trang báo rõ. Khi đó có thể đổi `GDG_GEMINI_MODEL` sang mô hình khác (ví dụ `gemini-3.5-flash-lite`, trả lời trong khoảng 3 giây), chờ sang ngày, hoặc bật thanh toán trong Google AI Studio.

## Dùng Supabase làm database

Khi tệp `.env` ở thư mục gốc có `DATABASE_URL`, ERP lưu mọi dữ liệu trên Postgres của Supabase. Lấy chuỗi kết nối tại **Connect → Session pooler**, và thay cả cụm `[YOUR-PASSWORD]` (kể cả hai dấu ngoặc) bằng mật khẩu database. Sửa dữ liệu trên Supabase thì web đổi theo ngay, và ngược lại.

1. Chạy `.\start-erp.ps1` hoặc `python erp/manage.py localerp`. Lần đầu, ERP tạo schema `erp`, tạo các bảng và tạo tài khoản `damn`. Mật khẩu nằm trong `.local/erp-supabase/first-admin.json`.
2. Để xem hoặc sửa dữ liệu, mở **Table Editor** trên Supabase và chọn schema `erp`:
   - `center_person`: hồ sơ học sinh, phụ huynh và gia sư.
   - `center_classroom`: lớp học.
   - `center_lesson`: buổi học.
   - `center_attendance`: điểm danh.

   Sửa xong, tải lại trang web để thấy thay đổi.
3. Data API của Supabase không mở schema `erp`, nên khóa publishable không đọc được bảng nào của ERP, kể cả bảng tài khoản. Mỗi lần khởi động, ERP còn bật RLS cho mọi bảng trong `erp` và thu quyền của `anon` và `authenticated`.
4. Để nhập học sinh giả, chạy `supabase/fake_students.sql` trong **SQL Editor** trước, rồi chạy `python erp/manage.py import_fake_students` một lần. Lệnh này tạo 3 lớp, 30 học sinh kèm phụ huynh, và cho mỗi lớp 8 buổi đã điểm danh khớp số liệu cùng 1 buổi sắp tới, kèm nhận xét tháng trước của gia sư. ERP không đọc hai bảng gốc `public.students` và `public.student_progress`.

Muốn quay về SQLite, xóa `DATABASE_URL` khỏi `.env`. Một bản chạy riêng có thể đặt biến môi trường `DATABASE_URL` rỗng để vẫn dùng SQLite. Bộ kiểm thử luôn dùng SQLite tạm, kể cả khi `.env` có `DATABASE_URL`. Máy chủ Supabase đặt ở Singapore, nên mỗi trang tải mất khoảng 0,4 đến 0,7 giây.

## Kiểm tra

```powershell
python erp/manage.py test center
```

Bộ kiểm thử chạy trên một cơ sở dữ liệu thử nghiệm riêng. Nó kiểm tra các luồng hồ sơ, lịch trùng, quyền của từng người, khóa tài khoản, cập nhật học phí, ghi thu, đồng bộ OJ, báo cáo luyện bài và nhận xét, cùng phần gợi ý Gemini (với Gemini và OJ giả lập).
