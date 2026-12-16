# Khôi phục cơ sở dữ liệu GDG

Tệp `gdg-2026-12-10.tar.gz.gpg` là bản chụp (snapshot) dữ liệu ngày 10/12/2026, mã hóa AES-256 bằng GnuPG. Bên trong có ba thứ:

- `erp.sqlite3`: cơ sở dữ liệu SQLite của ERP.
- `gdgoj.sql`: bản xuất MariaDB của OJ.
- `problems.tar.gz`: thư mục đề và test mà bộ chấm đang dùng.

Dữ liệu này thuộc môi trường GDG hackathon. Chủ repo cấp khóa giải mã riêng cho người được phép khôi phục. Nếu chỉ cần đọc tài liệu, sửa code hoặc chạy với dữ liệu mẫu thì không cần bản chụp này; clone repo là đủ.

SHA-256 của gói mã hóa là `e9f6b65ba46ac696b89c6c03d048a23ca512f2c8414078701e151d30f5a87d72`. Bản MariaDB đã được nhập thử vào một cơ sở dữ liệu thử nghiệm, và bản SQLite đã được mở thử bằng ERP.

## Giải mã

Giải mã vào một thư mục trên máy, giới hạn quyền truy cập. Chạy các lệnh sau từ thư mục gốc của repo, trên Debian có GnuPG. Trên Windows, dùng GnuPG cho Windows để giải mã và `tar.exe` để giải nén vào cùng đường dẫn.

```bash
umask 077
mkdir -p .local/restore
gpg --output .local/restore/gdg.tar.gz --decrypt database/gdg-2026-12-10.tar.gz.gpg
tar -xzf .local/restore/gdg.tar.gz -C .local/restore
```

## GDG ERP

Khôi phục vào một bản checkout mới, hoặc dùng một thư mục trạng thái mới. Trên Windows, sau khi giải nén vào `.local/restore`, chạy PowerShell từ thư mục dự án. Dòng `$env:DATABASE_URL = ''` giữ bản khôi phục ở SQLite, kể cả khi `.env` đang trỏ ERP tới Supabase.

```powershell
$env:DATABASE_URL = ''
$env:GDG_ERP_STATE = Join-Path (Get-Location) '.local/erp-restored'
New-Item -ItemType Directory -Path $env:GDG_ERP_STATE -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath '.local/restore/erp.sqlite3' -Destination $env:GDG_ERP_STATE
python -m pip install -r erp/requirements.txt
python erp/manage.py migrate
python erp/manage.py changepassword damn
python erp/manage.py localerp
```

Mở `http://127.0.0.1:18766/` và kiểm tra lớp, buổi học, hồ sơ và liên kết OJ. Nếu một ERP khác đang chạy ở cổng 18766, tắt nó trước hoặc thêm `--port` cho lệnh cuối. Trên Linux, đặt hai biến bằng `export` và dùng `cp` để chép `erp.sqlite3` vào thư mục riêng.

Với contest riêng tư, tạo token đọc mới trên OJ rồi cài lại bằng `python erp/manage.py set_oj_reader <id_lớp>`.

## GDG OJ

Chuẩn bị một máy ảo Debian 12 mới. Clone dự án vào `/opt/gdg-oj/project` và giải mã gói ngay trên máy đó. Trình cài nhập bản chụp, tạo khóa judge và khóa phiên mới, rồi xóa các phiên và token OJ chép theo từ bản cũ. Nếu máy đã có database `gdgoj` hoặc đã cài GDG OJ, hãy dùng một máy ảo khác.

```bash
cd /opt/gdg-oj/project
sudo bash deploy/install.sh "$PWD/.local/restore"
cd /opt/gdg-oj/site
sudo -u gdgsite /opt/gdg-oj/venv/bin/python manage.py changepassword giaovien
systemctl is-active gdg-web gdg-bridge gdg-worker
curl -fsS http://127.0.0.1:8000/problems/ -o /dev/null
```

Nếu ERP chạy trên máy khác, mở đường hầm SSH như trong README. Sau đó đối chiếu bài `gdgden`, bảng điểm và các lượt nộp, và thử chấm một bài mới trên bản khôi phục. Tạo lại các token OJ mà môi trường mới cần. Không đưa tệp đã giải mã và khóa giải mã vào Git.
