# GDGoc OJ và GDG ERP

Repo này chứa hai website dùng cho một trung tâm dạy lập trình:

- **GDGoc OJ** (Online Judge) là nơi học sinh làm bài lập trình. Học sinh nộp code, máy chấm tự động và xếp hạng. OJ dựng trên DMOJ.
- **GDG ERP** là nơi trung tâm quản lý hồ sơ học sinh, lớp, lịch học, điểm danh, học phí và nhận xét gửi phụ huynh. Gia sư có thể nhờ Gemini viết bản nháp nhận xét.

Hai website nối với nhau: ERP lấy điểm và lượt nộp bài từ OJ để làm báo cáo cho phụ huynh.

Repo còn có kho bài mẫu kèm bộ test chấm và [bản sao đã mã hóa của hai cơ sở dữ liệu](database/README.md).

Tài liệu khác:

- [Ngữ cảnh dự án](docs/PROJECT_CONTEXT.md): các quyết định đã chốt, bản đồ mã nguồn và trạng thái hiện tại. Đọc tệp này trước khi sửa code. `AGENTS.md` ghi quy tắc làm việc cho Codex và Claude.
- [Hướng dẫn ERP](erp/README.md): cách dùng từng màn hình của ERP.
- [Quy chuẩn nhận diện](docs/BRAND_GUIDELINES.md): logo, màu, kiểu chữ, Liquid Glass và họa tiết dùng trên web, slide và ấn phẩm. Có kèm [slide bộ nhận diện (.pptx)](docs/Bo-nhan-dien-GDGoc-OJ-va-GDG-ERP.pptx).
- [Thay đổi so với repo gốc](README-CHANGES.md).
- [Link và tài khoản demo](docs/DEMO_ACCESS.md).

## Chạy trên máy mới

### ERP

Trên Windows, cài Python rồi chạy lệnh sau trong PowerShell, ở thư mục gốc của repo:

```powershell
./start-erp.ps1
```

Trên Linux, cài `erp/requirements.txt` trong virtualenv rồi chạy `python erp/manage.py localerp`.

Sau đó mở `http://127.0.0.1:18766/`. Lần chạy đầu tiên, ERP tự tạo cơ sở dữ liệu và tài khoản quản trị trong `.local/erp/`.

Nếu tệp `.env` có `DATABASE_URL` của Supabase, ERP lưu dữ liệu trên Supabase thay cho máy, và tài khoản quản trị nằm trong `.local/erp-supabase/` ([hướng dẫn](erp/README.md#dùng-supabase-làm-database)). Mẫu các biến cần điền nằm trong `.env.example`.

### OJ

OJ cần một máy hoặc máy ảo Debian 12 dành riêng. Clone repo vào `/opt/gdg-oj/project` rồi chạy:

```bash
sudo bash /opt/gdg-oj/project/deploy/install.sh
```

Lệnh này cài DMOJ, bridge và worker từ hai commit đã ghim (xem mục [Môi trường chạy](#môi-trường-chạy)). OJ chạy ở cổng `8000` trên máy Debian.

ERP mặc định đọc OJ ở `http://127.0.0.1:18765/`. Nếu ERP chạy trên máy khác, mở đường hầm SSH:

```bash
ssh -N -L 18765:127.0.0.1:8000 user@debian-host
```

### Dùng dữ liệu thật thay cho dữ liệu mẫu

Làm theo [hướng dẫn khôi phục snapshot](database/README.md) trong một môi trường riêng, trước lần chạy đầu tiên.

### Mở dự án bằng Codex ở máy khác

Đăng nhập GitHub bằng tài khoản đọc được repo. Dán link GitHub rồi gửi prompt sau trong Codex. Nếu đã clone repo, mở thư mục gốc làm project cho cuộc chat.

> Clone hoặc mở repo GitHub ở trên. Đọc `AGENTS.md`, `docs/PROJECT_CONTEXT.md` và các mục liên quan trong `README.md`, rồi kiểm tra mã nguồn thực tế. Tóm tắt các quyết định nghiệp vụ, trạng thái hiện tại và các mục còn cần xác minh. Dùng các tệp đó làm ngữ cảnh để tiếp tục yêu cầu của tôi. Khi có thay đổi đáng kể, cập nhật `docs/PROJECT_CONTEXT.md` với kết quả đã kiểm chứng.

## Dùng hai website

Theo kế hoạch hackathon, OJ là bước 1, ERP là bước 2 và nối hai hệ thống là bước 3.

### Bước 1: Online Judge

OJ cục bộ có sẵn contest [GDG – Khởi động](http://127.0.0.1:18765/contest/gdgkhoidong) với bài [Nhịp đèn sân khấu](http://127.0.0.1:18765/problem/gdgden).

1. Đăng nhập bằng tài khoản `hocsinh`. Tài khoản `giaovien` dùng để quản trị tại `/admin/`.
2. Tham gia contest, mở bài, chọn **Nộp bài**, chọn Python 3 hoặc C++17 rồi gửi code.
3. Chấm xong, mở lại trang lượt nộp để xem kết quả. Bảng xếp hạng giữ điểm cao nhất của mỗi học sinh cho từng bài.

Contest mở trong 30 ngày kể từ lần khởi tạo. Mỗi nhóm test chỉ có điểm khi đúng tất cả test trong nhóm. Bài giới hạn 1 giây và 256 MiB.

### Bước 2: GDG ERP

[Mở ERP](http://127.0.0.1:18766/) để quản lý lớp, điểm danh và học phí. ERP có tài khoản, tiến trình và cơ sở dữ liệu riêng, tách khỏi OJ. [Hướng dẫn ERP](erp/README.md) có cách khởi động, lấy tài khoản quản trị và chạy buổi học đầu tiên.

### Bước 3: Nối ERP với OJ

Quản trị viên ghép tài khoản OJ vào hồ sơ học sinh trong ERP. Gia sư mở buổi học của mình, chọn **Contest và điểm OJ** rồi nhập mã contest. ERP lấy điểm từ bảng xếp hạng OJ và tự cập nhật khi OJ chấm lại. Chi tiết ở [hướng dẫn kết nối và đồng bộ](erp/README.md#contest-và-điểm-oj).

## Kho bài mẫu CSATOJ

Trang [Bài tập](http://127.0.0.1:18765/problems/) cho tìm bài theo tên hoặc mã, và lọc theo mức độ nhận thức, độ khó, tag, danh mục, dạng bài và khoảng điểm. Mỗi đề mẫu có link về bài gốc. Giáo viên sửa phân loại tại **Quản trị → Bài tập → Phân loại bài tập**.

Kho mẫu gồm 99 bài lấy từ danh mục CSATOJ ngày 28/10/2026. Kho phủ đủ các mức A đến F, và mỗi tag trong 44 tag có ít nhất ba bài. Tất cả bài trong bản chụp đều thuộc dạng Batch.

- [problems.jsonl](data/csatoj-sample/problems.jsonl) có một bài trên mỗi dòng: nội dung đề, nhãn CSATOJ, điểm, giới hạn, nguồn và cấu hình chấm. `source.id` và `source.code` là mã của bài trên CSATOJ, còn `code` là mã trên GDG OJ.
- [coverage.json](data/csatoj-sample/coverage.json) đếm số bài theo tag, mức, mốc điểm và dạng bài, kèm thời điểm chụp danh mục.

Mức nhận thức A đến F lấy nguyên từ danh mục gốc. Độ khó trên GDG OJ thì được quy đổi từ điểm: 800, 1000, 1200, 1500, 1800 và 2000 điểm lần lượt thành Rất dễ, Dễ, Trung bình, Khá, Khó và Thử thách. Vì độ khó suy ra từ điểm, khi đánh giá một mô hình dự đoán độ khó, hãy bỏ trường điểm khỏi dữ liệu đầu vào. Bộ mẫu chỉ có đề và nhãn; lượt làm bài của học sinh phải thu thập riêng.

Các bài mẫu được chọn từ những bài công khai có gói chấm khớp với nội dung bản chụp. Để dựng lại kho từ bản chụp và thư mục gói CSATOJ (cần PyYAML):

```bash
python deploy/prepare_sample.py SNAPSHOT PACKAGES OUTPUT PRIVATE_SOLUTIONS --keep data/csatoj-sample/problems.jsonl
```

Để thư mục lời giải dùng kiểm chứng ở ngoài các tệp triển khai. Để nạp kho mới vào máy Debian đã cài, chép mã nguồn cập nhật vào `/opt/gdg-oj/project` rồi chạy `sudo bash /opt/gdg-oj/project/deploy/update-catalog.sh`.

## Kiểm tra lại OJ

`python verify.py` (cần `requests` và `beautifulsoup4`) gửi bốn bài mới qua biểu mẫu của học sinh, đọc kết quả từ API của DMOJ và so với bảng xếp hạng. Kết quả lưu ở `verification.json`.

`python verify_catalog.py` kiểm tra bộ lọc và từng trang đề của kho mẫu. Thêm `--solutions ĐƯỜNG_DẪN` để gửi lời giải chuẩn bằng tài khoản giáo viên và so với kết quả chấm.

## Máy Windows gốc của dự án

Các mục dưới đây chỉ áp dụng cho máy Windows nơi dự án được dựng lần đầu. Máy này có sẵn máy ảo Debian chạy OJ.

- Nếu máy ảo đang tắt, chạy `./start-oj.ps1` trong PowerShell, đợi Debian khởi động xong rồi mở trang contest.
- Mật khẩu của `hocsinh` và `giaovien` nằm trong `.local/accounts.json`.

### Môi trường chạy

Windows chuyển tiếp cổng 18765 và 18222 trên loopback tới website và SSH của máy ảo. Dữ liệu MariaDB, đề, test và bài nộp nằm trong ổ đĩa Debian `D:\gdg-oj-runtime\debian.qcow2`. Tắt máy ảo bằng lệnh sau để MariaDB kịp ghi xong dữ liệu:

```powershell
ssh -o UserKnownHostsFile=D:/gdg-oj-runtime/known_hosts -i D:/gdg-oj-runtime/vm_key -p 18222 debian@127.0.0.1 'sudo poweroff'
```

Trong Debian, ba dịch vụ `gdg-web`, `gdg-bridge` và `gdg-worker` tự chạy khi máy bật. Xem trạng thái bằng `systemctl status gdg-{web,bridge,worker}`. Tiến trình chấm chạy dưới một tài khoản Linux riêng, trong sandbox của DMOJ.

Trình cài lấy [website DMOJ](https://github.com/DMOJ/online-judge/tree/6aaddea6aaeabf4927b83787714509ff9fff8897) và [judge-server](https://github.com/DMOJ/judge-server/tree/1245dc4158dbb9e906c4c103e1ea939e012ee79b) theo hai commit đã ghim. Nginx phục vụ ứng dụng ở cổng 8000 trong máy ảo. Khi cài với dữ liệu mẫu, thông tin tài khoản thử nghiệm được sinh vào `/var/lib/gdg-oj/accounts.json`.
