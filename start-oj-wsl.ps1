param([string]$Distro = 'GDG-OJ')
# Chạy GDG OJ trong WSL2 (Debian 12). WSL tắt distro khi không còn tiến trình nào giữ nó,
# nên script chạy "sleep infinity" ngay trong cửa sổ này: giữ cửa sổ mở để OJ chạy,
# bấm Ctrl+C hoặc gọi `wsl --terminate GDG-OJ` để tắt. (Tiến trình chạy ẩn từng bị tắt ngang, nên không dùng.)
$ErrorActionPreference = 'Stop'
$wsl = "$env:ProgramFiles\WSL\wsl.exe"
if (-not (Test-Path $wsl)) { $wsl = 'wsl.exe' }
# Mở thêm cổng 18765 cho nginx (ERP đọc OJ ở http://127.0.0.1:18765). Lệnh không làm gì nếu đã có.
& $wsl -d $Distro -u root -- sh -c "grep -q 'listen 18765' /etc/nginx/conf.d/gdg-oj.conf || sed -i 's/    listen 8000;/    listen 8000;\n    listen 18765;/' /etc/nginx/conf.d/gdg-oj.conf; systemctl reload nginx"
for ($i = 0; $i -lt 30; $i++) {
    try {
        if ((Invoke-WebRequest 'http://127.0.0.1:18765/' -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200) {
            Write-Output 'GDG OJ đang chạy: http://127.0.0.1:18765/contest/gdgkhoidong'
            Write-Output 'Giữ cửa sổ này mở để OJ tiếp tục chạy. Bấm Ctrl+C để tắt.'
            & $wsl -d $Distro -u root -- sleep infinity
            return
        }
    } catch { Start-Sleep -Seconds 2 }
}
throw 'OJ chưa trả lời ở cổng 18765. Xem log: wsl -d GDG-OJ -u root -- journalctl -u gdg-web -n 50'
