# Ngữ cảnh dự án GDG

Tệp này dành cho người tiếp tục dự án, dù là thành viên nhóm hay Codex/Claude ở máy khác. Nó ghi những gì đã chốt, mã nằm ở đâu, cách chạy và kiểm tra, và việc còn dở. Khi có thay đổi đáng kể, cập nhật mục liên quan kèm kết quả đã kiểm chứng.

## Mục tiêu và thứ tự ưu tiên

GDG là demo hackathon gồm hai hệ thống: một hệ thống chấm bài lập trình (OJ) và một hệ thống vận hành lớp học (ERP). Thứ tự làm đã thống nhất: làm chắc OJ, rồi nghiệp vụ ERP cơ bản, rồi nối dữ liệu để gia sư xem kết quả học sinh và phụ huynh theo dõi việc luyện bài. DS, ML và AI nằm ngoài phần nền móng; riêng phần Gemini gợi ý nhận xét được nhóm yêu cầu ngày 11/12/2026.

## Những gì đã chốt

### OJ

- GDG OJ dựng trên DMOJ, gồm website, bridge và worker chấm chạy độc lập.
- Contest khởi động `gdgkhoidong` có bài `gdgden`. Bài được chấm bằng Python 3 hoặc C++17, nếu bài cho phép và worker có trình biên dịch tương ứng.

### Nghiệp vụ ERP

- ERP viết bằng Django. Mặc định lưu dữ liệu trong SQLite; khi `.env` có `DATABASE_URL` thì dùng Postgres của Supabase (xem [Supabase](#supabase)).
- Luồng chính: hồ sơ học sinh, phụ huynh và gia sư, ghi danh, xếp lịch, điểm danh, học phí, thu tiền và thù lao.
- Buổi đã điểm danh giữ nguyên danh sách và đơn giá tại lúc điểm danh. Có mặt và vắng không phép đều tính học phí. Đối soát theo kỳ; điều chỉnh sau khi chốt kỳ được lưu riêng.
- Lịch gia sư xếp theo tuần, có phát hiện trùng lịch và hủy buổi. Các trường hợp đã kiểm tra nằm trong `erp/center/test_tutor_schedule.py` và `erp/center/test_practice.py`.
- Nhận xét của gia sư chọn được theo ngày, theo tuần (thứ Hai đến Chủ nhật) hoặc theo tháng, từ ngày 11/12/2026. Model `StudentFeedback` (trước là `MonthlyFeedback`) có `period` và `start` (ngày đầu kỳ). Hàm `period_bounds` và `period_label` nằm trong `erp/center/models.py`. Migration `0015` giữ nguyên các nhận xét tháng cũ.

### Nối ERP với OJ

- Mỗi hồ sơ học sinh ERP ghép với một hồ sơ OJ. Một buổi học gắn được nhiều contest trong từng mục Trên lớp, Bài tập về nhà và Khác. Điểm và lượt nộp lấy từ OJ.
- ERP đồng bộ ngay khi bấm hoặc tự chạy nền. Khi mất kết nối, ERP giữ bản đọc thành công gần nhất; khi OJ chấm lại, ERP nhận cả điểm giảm.
- Contest riêng tư dùng một tài khoản đọc OJ cho mỗi lớp ERP. Xem bảng điểm cần quyền `View contest scoreboard`; đọc lượt nộp cho báo cáo cần thêm `View contest submissions`. Cách cài token ở [hướng dẫn ERP](../erp/README.md#cấp-quyền-cho-contest-riêng-tư).
- Báo cáo luyện bài xem theo tuần, tháng hoặc toàn bộ lịch sử, theo giờ Việt Nam. Mặc định tính bài tự chọn ngoài giờ và bài về nhà. Mỗi bài chỉ tính một lần trong kỳ, và chỉ tính là đúng khi OJ đã chấm chính thức và cho trọn điểm.
- Bảng xếp hạng điểm theo tuần hoặc tháng, xếp riêng từng lớp (chốt với người dùng ngày 14/12/2026). Điểm gồm bài làm được (rating × mức nhận thức × hệ số nộp sai, chỉ tính lần AC đầu tiên), thưởng làm BTVN sớm, chuyên cần, luyện đều, contest trên lớp và vượt mức; công thức ở [hướng dẫn ERP](../erp/README.md#bảng-xếp-hạng-lớp). Mọi người trong lớp xem được thứ hạng và tổng điểm, chỉ admin và gia sư xem điểm từng phần. Admin chốt kỳ đã hết để giữ nguyên điểm và đánh dấu đã trao thưởng cho top 3.

### Gemini gợi ý nhận xét

- Có ở hai trang: nhận xét sau buổi học (sau khi điểm danh) và nhận xét theo ngày, tuần, tháng. Gemini chỉ viết bản nháp; gia sư sửa rồi mới gửi. Ollama và `GDG_FEEDBACK_MODEL` đã bỏ.
- Trước khi gọi Gemini, ERP tự lấy dữ liệu và gửi kèm (RAG). Không dùng vector database:
  - Nhận xét sau buổi học dựa trên sáu tiêu chí: bài về nhà (8 tuần), tần suất luyện (14 ngày), tiến bộ (4 tuần gần nhất so với 4 tuần trước), điểm danh (buổi này và 8 buổi gần nhất), contest OJ của buổi và nhận xét cũ. Kèm đoạn hướng dẫn theo mức trong `erp/center/feedback_rubric.md`.
  - Nhận xét theo kỳ (`feedback_ai.draft_period`) dùng dữ liệu trong đúng kỳ: điểm danh và nội dung buổi, contest, số liệu OJ so với kỳ liền trước, nhận xét sau buổi trong kỳ và nhận xét kỳ trước.
  - Cả hai trang gửi thêm khối lớp, ghi chú điểm danh, nội dung các buổi con vắng, và "So với cả lớp" (chỉ số tổng hợp, không có tên).
  - Tài liệu trung tâm trong `erp/center/knowledge/*.md` (giáo trình mẫu của 3 lớp và quy ước viết nhận xét), thêm ngày 12/12/2026. `erp/center/knowledge.py` tìm bằng BM25 trên từ không dấu, chạy trên máy, không gọi API embedding. Mỗi gợi ý lấy tối đa 2 mục theo nội dung buổi hoặc kỳ, cộng 1 mục hướng dẫn cho mỗi tiêu chí yếu. Hai phần được tách riêng vì khi gộp chung, các bài theo chủ đề chiếm hết chỗ của mục "Khi con vắng học".
- Quy tắc viết (rút ra từ bản nháp thật): không kết luận tiến bộ khi số liệu không cho thấy; không xưng thầy hay cô; nêu tên bài con chưa thử; không khen hay chê chung chung khi không có số liệu.
- Bảo mật: họ tên thay bằng "con", không gửi số điện thoại hay email. Tiêu chí không có dữ liệu chỉ ghi "không có dữ liệu", không kèm lý do, vì khi kèm lý do "chưa ghép tài khoản OJ", Gemini đã khuyên phụ huynh tự ghép tài khoản. Kỳ không có số liệu nào thì không gửi tới Gemini, vì bản nháp khi đó chỉ khen chung chung.
- Cấu hình: khóa và mô hình đọc từ `.env` (mẫu ở `.env.example`), đọc lại mỗi lần gọi nên không cần khởi động lại. Mặc định `gemini-3.5-flash`, `thinkingLevel: low`, `maxOutputTokens: 4096`. Máy hiện tại đặt `.env` thành `gemini-3.5-flash-lite`.
- ERP báo riêng từng loại lỗi: khóa sai, mô hình không tồn tại, hết lượt trong ngày, gọi quá dày trong một phút, quá thời gian, và bản nháp bị cắt.

### Supabase

- Dự án Supabase dùng chung là dự án mà `.env` trỏ tới. Kết nối Supabase có sẵn trong Claude chỉ thấy một dự án khác ("manhnguyen-tech's Project"), nên mọi thao tác với dự án này đi qua `DATABASE_URL` hoặc Dashboard.
- Dữ liệu giả, tạo ngày 11/12/2026, bằng `supabase/fake_students.sql` (dán vào SQL Editor; sinh lại y hệt bằng `supabase/make_fake_students.py`):
  - `public.students`: 30 học sinh, 10 em mỗi lớp Python cơ bản, C++ nâng cao và Thuật toán thi HSG.
  - `public.student_progress`: số liệu sáu tiêu chí tại mốc 11/12/2026, gồm 10 em giỏi, 12 em trung bình và 8 em đang gặp khó.
  - Mọi dòng có `is_demo = true`. Số điện thoại từ `0900000001` tới `0900000030`, email dùng `@example.com`. Hai bảng bật RLS, chưa có policy, không cấp quyền cho `anon`/`authenticated`. ERP không đọc hai bảng này.
- ERP chạy trên Supabase từ ngày 11/12/2026:
  - Bảng của ERP nằm trong schema `erp`. Data API không mở schema này, nên `auth_user` cũng không lộ ra ngoài. Cấu hình ở `erp/config/database.py`: session pooler cổng 5432, `sslmode=require`, giữ kết nối 60 giây.
  - Lệnh `localerp` tạo schema, chạy migrate, rồi bật RLS và thu quyền `anon`/`authenticated` (`erp/center/postgres.py`). Thư mục trạng thái của bản này là `.local/erp-supabase/`.
  - Bộ kiểm thử luôn dùng SQLite. Bản demo đặt `DATABASE_URL` rỗng nên cũng dùng SQLite.
  - Lệnh `import_fake_students` nhập 30 học sinh từ `public.students` vào ERP qua `create_lessons` có sẵn: mỗi lớp 8 buổi đã điểm danh khớp số liệu và 1 buổi sắp tới; nhận xét cũ thành nhận xét tháng 11.
  - Phần luyện bài lấy từ OJ của 30 học sinh này vẫn trống, vì OJ chưa chạy và chưa ghép tài khoản.

### Dữ liệu demo

Dùng quy mô vừa đủ. Khi trình bày hồ sơ hư cấu hoặc dữ liệu từ bản chụp, ghi rõ nguồn và mốc thời gian. Kho 99 bài CSATOJ lấy từ danh mục ngày 28/10/2026. Mức A đến F lấy từ nguồn; nhãn độ khó là giá trị quy đổi trong demo.

## Bản đồ mã nguồn

| Thành phần | Điểm bắt đầu |
| --- | --- |
| Cài OJ, quản lý dịch vụ và cấu hình MariaDB | `deploy/install.sh`, `deploy/local_settings.py` |
| Dữ liệu mẫu, đề và bộ test OJ | `deploy/seed.py`, `deploy/import_sample.py`, `data/problems/`, `data/csatoj-sample/` |
| Giao diện và API bổ sung của DMOJ | `ui/install.py`, `ui/gdg_urls.py`, `ui/gdg.css`, `deploy/gdg_catalog/` |
| Luồng ERP và phân quyền | `erp/config/urls.py`, `erp/center/models.py`, `erp/center/views.py`, `erp/center/access.py` |
| Lớp, lịch, học phí và đối soát | `erp/center/classroom_ops.py`, `erp/center/billing.py` |
| Ghép tài khoản, đọc điểm, báo cáo và nhận xét theo kỳ | `erp/center/oj.py`, `erp/center/oj_views.py`, `erp/center/practice.py` |
| Bảng xếp hạng lớp theo tuần/tháng | `erp/center/leaderboard.py`, `erp/center/templates/leaderboard.html`, API `detail=1` trong `ui/gdg_urls.py` |
| Gemini, RAG và tài liệu trung tâm | `erp/center/feedback_ai.py`, `erp/center/knowledge.py`, `erp/center/knowledge/`, `erp/center/feedback_rubric.md`, `erp/center/templates/lesson_feedback.html` |
| Database Supabase, schema `erp`, nhập học sinh giả | `erp/config/database.py`, `erp/center/postgres.py`, `erp/center/management/commands/import_fake_students.py`, `supabase/` |
| Theme chung và tài sản ERP | `erp/assets/gdg-theme.css`, `erp/assets/erp.css`, `erp/center/templates/` |

## Chạy và kiểm tra

- Trên máy gốc, ERP ở `127.0.0.1:18766`. OJ ở `127.0.0.1:18765`, chuyển tiếp tới cổng `8000` của máy ảo Debian; `start-oj.ps1` bật máy ảo QEMU đã chuẩn bị riêng. Trên máy Windows không có máy ảo QEMU, OJ chạy trong WSL2: distro `GDG-OJ` (Debian 12, dựng bằng `debootstrap` vì Debian của WSL là bản 13), cài bằng `deploy/install.sh`; nginx nghe thêm cổng `18765` để ERP đọc được. Bật bằng `start-oj-wsl.ps1` và giữ cửa sổ đó mở (script chạy `sleep infinity` để WSL không tắt distro; bản đầu chạy tiến trình này ẩn và nó bị tắt theo khi đóng terminal), tắt bằng Ctrl+C hoặc `wsl --terminate GDG-OJ`. Mật khẩu `hocsinh` và `giaovien` của bản này chép ra `.local/oj-wsl/accounts.json`. Trên máy mới, cài Debian 12 theo README rồi tạo chuyển tiếp cổng. Điểm nối ERP với OJ nằm ở `erp/center/oj.py`.
- **Chia sẻ ra Internet bằng Cloudflare Quick Tunnel** (không cần tài khoản, link đổi mỗi lần chạy): chạy ERP với `$env:GDG_ERP_PUBLIC_HOSTS = '.trycloudflare.com'` rồi `cloudflared tunnel --url http://localhost:18766`; với OJ, tệp `/etc/gdg-oj/public-hosts` trong WSL chứa `.trycloudflare.com` (đọc trong `deploy/local_settings.py`, đồng thời đóng đăng ký tự do) rồi `cloudflared tunnel --url http://127.0.0.1:18765`. Hai tunnel và ERP phải chạy trên máy này suốt buổi demo. `cloudflared` cài bằng `winget install Cloudflare.cloudflared --scope user`.
- Chạy ERP trong terminal bằng `start-erp.ps1`, không chạy qua khung xem trước của ứng dụng Claude (xem [Bài học khi vận hành](#bài-học-khi-vận-hành)).
- `python erp/manage.py test center` chạy bộ kiểm thử ERP trên cơ sở dữ liệu thử nghiệm. Đặt `GDG_ERP_STATE` để tách luôn thư mục trạng thái khi chạy thử.
- `python verify_catalog.py` kiểm tra bộ lọc và catalog OJ. `python verify.py` gửi bài thật để kiểm tra worker và bảng điểm, nên chạy trên OJ thử nghiệm. Kiểm tra lại khi đổi trình biên dịch, bộ test hoặc cách chấm.
- Sau khi sửa giao diện dùng chung, kiểm tra cả OJ và ERP trên máy tính và điện thoại. `ui/install.py` chép các tệp trong `ui/` vào DMOJ. Máy Debian đang chạy có thể khác bản code trong repo, nên đối chiếu trước khi kết luận một thay đổi đã lên máy chủ.
- Snapshot bàn giao ngày 10/12/2026 lấy từ SQLite của ERP và MariaDB của OJ trong máy ảo GDG. Dữ liệu riêng tư và quyền truy cập ở môi trường mới cần cấu hình lại theo [hướng dẫn khôi phục](../database/README.md).
- Quy trình cài hiện dành cho một máy Debian 12 riêng. Chọn VPS, đưa lên Internet hay gắn tên miền là những việc riêng.

## Bài học khi vận hành

- **Hai ERP trên cùng máy dùng chung tên cookie.** Trình duyệt không tách cookie theo cổng, nên đăng nhập bản này sẽ đăng xuất bản kia. Mở mỗi bản bằng một tên máy khác nhau, ví dụ `http://localhost:18766` và `http://127.0.0.1:18767` (kiểm chứng ngày 11/12/2026).
- **Mỗi cổng chỉ được chạy một ERP.** Trên Windows, waitress cho hai bản cùng mở một cổng mà không báo lỗi; yêu cầu rơi ngẫu nhiên vào một trong hai. Ngày 11/12/2026, một máy chủ cũ do ứng dụng Claude tự bật lại đã trả lời bằng code cũ. Nay `localerp` từ chối khởi động khi cổng đang bận, và cấu hình `gdg-erp` đã được gỡ khỏi `.claude/launch.json` của máy này.
- **Khung xem trước của ứng dụng Claude làm treo các lượt gọi Gemini** (quá 30 giây), trong khi cùng yêu cầu gửi tới ERP chạy từ terminal chỉ mất 2,7 đến 3,9 giây.
- **Khóa Gemini mới** của AI Studio bắt đầu bằng `AQ.` và dài 53 ký tự. Lần đầu khóa bị dính 6 ký tự thừa phía trước nên Google trả `API_KEY_INVALID`.
- **Tốc độ mô hình** (đo ngày 11/12/2026): `gemini-3.8-flash` mất 58 giây cho một câu chào và hơn 75 giây cho yêu cầu của ERP; `gemini-2.5-flash` không còn cấp cho khóa mới; `gemini-flash-latest` có lần mất 28 giây; `gemini-3.5-flash` mất 2,3 đến 2,4 giây; `gemini-3.5-flash-lite` mất 1,6 đến 2,7 giây (lần đo đầu 2,2 giây). Thỉnh thoảng Gemini trả lỗi 5xx tạm thời, thử lại thì được.
- **Phần "suy nghĩ" của mô hình tính vào `maxOutputTokens`.** Với `maxOutputTokens: 800`, JSON trả về bị cắt cụt.
- **Hạn mức miễn phí** là 20 lượt `generateContent` mỗi ngày cho mỗi mô hình (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`). Ngày 11/12/2026 đã dùng hết lượt của `gemini-3.5-flash` khi thử nghiệm.
- **Chuỗi `DATABASE_URL` của Supabase** có mẫu `[YOUR-PASSWORD]`; lần đầu chuỗi còn sót dấu `[` và mật khẩu sai, nên SQL dữ liệu giả được chạy bằng Dashboard. Mật khẩu đã đặt lại ngày 11/12/2026 và kết nối bằng `psycopg` đã chạy được.
- **Kiểm thử chập chờn:** một lần chạy trên Windows, `test_rejudge_roster_and_retry` thất bại ở bước ẩn contest riêng tư; chạy lại cả bộ thì đạt.

## Lịch sử kiểm chứng

- **Trước bàn giao (10/12/2026):** 99 bài mẫu đạt AC. Bộ cài UI chạy lặp được trên commit DMOJ đã ghim, cả khi cài mới lẫn khi nâng cấp từ `origin/main`. Trang tổng quan OJ dựng từ mẫu DMOJ, trang chủ ERP và báo cáo phụ huynh đã kiểm tra trên Windows ở máy tính và chiều rộng 390 px, gồm chế độ sáng và tối, điều hướng tới kho bài mẫu và đổi kỳ báo cáo. Trang **Theo dõi con** kiểm tra trên máy tính và màn hình 390 px. Bộ kiểm thử ERP lúc đó có 30, rồi 32 bài, đều đạt. Bộ chấm DMOJ vẫn cần xác minh trên Debian.
- **11/12/2026, nhận xét sau buổi học với Gemini** (nhánh `feature/gemini-lesson-feedback`): 41 kiểm thử đạt, gồm 9 bài mới trong `erp/center/test_feedback_ai.py` (Gemini và OJ giả lập). Trên bản demo `.local/erp-demo` cổng 18767, đã thử luồng gia sư viết rồi gửi và phụ huynh xem. Gọi Gemini thật: bản nháp điền đủ bốn ô, đúng số liệu, nêu tên bài chưa thử, không tự khen tiến bộ, không xưng thầy hay cô.
- **11/12/2026, Supabase:** đọc bằng khóa bí mật được 30/30 dòng ở mỗi bảng giả; khóa publishable bị từ chối (`42501`). Kiểm tra bằng SQL: mỗi bảng 30 dòng, RLS bật, `anon`/`authenticated` không có quyền SELECT, không có dòng số liệu nào lệch học sinh. ERP trên Supabase: 26 bảng `erp` đều bật RLS, khóa publishable nhận `PGRST205` và `PGRST106`; đổi tên một học sinh trong `erp.center_person` thì trang Học sinh đổi theo (đã trả lại tên cũ); mỗi trang tải 0,4 đến 0,7 giây.
- **11/12/2026, nhận xét theo kỳ:** migration `0015` chạy trên Supabase, bảng đổi tên thành `erp.center_studentfeedback`, 30 nhận xét cũ còn nguyên với kỳ `month`, RLS vẫn bật. Công bố thử một nhận xét tuần thì báo cáo hiện "Tuần 07/12 – 13/12/2026" (đã xóa bản thử). Bản demo SQLite cũng đã migrate. Bản nháp theo kỳ chạy từ terminal mất khoảng 3 giây.
- **12/12/2026, tài liệu trung tâm:** bản nháp tháng 11 bằng `gemini-3.5-flash-lite` dùng đúng hướng dẫn trung tâm ("đề nghị phụ huynh trao đổi để sắp xếp học bù") và tỉ lệ có mặt so với lớp (78% so với 25%). 60 kiểm thử đạt.

- **13/12/2026, OJ trên WSL2:** `install.sh` chạy hết trên Debian 12.15; sáu dịch vụ mariadb, memcached, nginx, gdg-web, gdg-bridge, gdg-worker đều `active`, worker báo `Judge "gdgjudge" online`. Từ Windows, `http://127.0.0.1:18765/` trả 200 và `/api/v2/user/hocsinh` trả id 2. Ghép hồ sơ ERP 31 với `hocsinh` qua `find_account` trên Supabase; trang `/students/31/oj/` hiện đúng tên. OJ vẫn trả 200 sau thời gian WSL thường tự tắt distro. Sau đó tạo 29 tài khoản OJ cho các học sinh còn lại (tên đăng nhập = họ tên không dấu + mã hồ sơ ERP, ví dụ `trandangdat2`; mật khẩu ngẫu nhiên trong `.local/oj-wsl/students.json`) và ghép qua `find_account`: 29/29 thành công, trang liên kết của cả 29 em hiện đúng tên, đăng nhập OJ bằng một tài khoản mới thành công.

- **13/12/2026, bài nộp demo trên OJ:** 20 lượt nộp thật, được bộ chấm chấm, cho 5 em: `hocsinh` (khá: contest `gdgden` 100, AC 4 bài mức A), `phanminhnam33` (trung bình: contest 50, 2 AC, 1 WA một phần), `hoangtuanbinh35` (đang gặp khó: 1 WA, 1 lỗi biên dịch), `trandangdat2` (C++: contest 100, 2 AC), `dangngocmai52` (giỏi: contest 100, AC 5 bài mức A). Lời giải tự viết, chấm trước trên máy bằng test trong `data/csatoj-sample/tests` đều đạt hết. Ngày nộp của 16 lượt ngoài contest được lùi trong `judge_submission`, rải trong 12 ngày gần nhất, để tiêu chí tần suất luyện có ý nghĩa; lượt nộp contest giữ nguyên ngày. ERP đọc được hoạt động của cả 5 em, và báo cáo phụ huynh của `phuhuynh.demo` ghi "Con làm đúng 5 trong 5 bài đã thử" cho tháng 12.

- **13/12/2026, gắn contest vào buổi học:** `gdgkhoidong` được gắn ở mục Trên lớp cho buổi gần nhất đã điểm danh của mỗi lớp: buổi 17 (Python cơ bản, 04/12), buổi 8 (C++ nâng cao, 03/12), buổi 26 (Thuật toán thi HSG, 02/12), qua biểu mẫu `/lessons/<id>/oj/`. Lần đầu gắn nhầm vào buổi 18, 9, 27; đó là các buổi "sắp tới" lúc nhập dữ liệu giả, chưa điểm danh, nên đã gỡ ra. Bảng điểm ERP: `hocsinh` 100, `phanminhnam33` 50, `hoangtuanbinh35` chưa tham gia, `trandangdat2` 100, `dangngocmai52` 100. Tiêu chí contest trong `collect_evidence` ra Tốt, Tốt, Cần cố gắng, Tốt, Tốt. Dữ liệu giả có điểm lệch: `dangngocmai52` vắng không phép ở buổi 26 nhưng vẫn có điểm contest, vì bài nộp không gắn với ngày học.

- **14/12/2026, slide thuyết trình GD2:** bộ 22 slide của đội Damn được dựng lại theo thiết kế của deck mẫu "GDGoc OJ và GDG ERP – Giới thiệu dự án" (font Archivo nhúng, đầu trang "PHẦN X ·", thanh tiến độ 5 phần, ghi chú người trình bày giữ nguyên). Tệp nằm ở `docs/slide-gd2-csat-learning-portal.pptx`; một bản Google Slides tạo từ tệp này nằm trong Google Drive cá nhân, chưa chia sẻ. Đã sửa logic: phần 3 đổi tên thành "Cơ chế nhận xét và demo", tên hệ thống thống nhất là GDGoc OJ/GDG ERP, slide lý do chọn BM25 nói rõ số liệu do ERP tính chứ không qua tìm kiếm, ví dụ nhận xét dùng đủ ba bằng chứng. Đã xem từng slide qua bản xuất PDF của PowerPoint và của Google Slides, không thấy tràn chữ. Cùng ngày, sửa tiếp sau khi đối chiếu với mã nguồn: bộ slide thành 23 trang (thêm 5.3 Kết luận); số kiểm thử ERP là 69/69 (chạy `manage.py test center` ngày 14/12/2026), không còn là 60; luồng nhận xét có bước tra hướng dẫn theo mức trong `feedback_rubric.md`; nhận xét sau buổi dùng 7 tiêu chí; "dừng trước khi gọi Gemini" chỉ áp dụng cho nhận xét theo kỳ; ảnh bìa và mock trang Theo dõi con chỉ minh họa tính năng đã có. Bản Google Slides mới có tên "[GDG] GD2 CSAT Learning Portal – bản sửa 14/12".

- **13/12/2026, Cloudflare Quick Tunnel:** ERP và OJ mở được qua hai link `*.trycloudflare.com`. Qua Internet: đăng nhập admin rồi xem bảng điểm buổi 17, đăng nhập `phuhuynh.demo` rồi xem báo cáo luyện bài, đăng nhập học sinh `dangngocmai52` trên OJ đều được. Trước khi mở ra mạng, mật khẩu `damn` đã đổi sang chuỗi ngẫu nhiên (lưu trong `first-admin.json`). DNS của router nhà có thể chưa nhận link mới trong vài phút đầu, dù DNS công khai (1.1.1.1) đã phân giải được. 60 kiểm thử ERP đạt sau khi thêm `GDG_ERP_PUBLIC_HOSTS`.

- **14/12/2026, bảng xếp hạng lớp:** migration `0016_leaderboard` chạy trên Supabase (hai bảng `center_leaderboard`, `center_leaderboardentry`). `ui/gdg_urls.py` đã chép vào OJ trong WSL rồi khởi động lại `gdg-web`; `/api/erp/classes/0/activity/26?detail=1` trả kết quả từng lượt nộp, rating và mức nhận thức, còn gọi không có `detail` thì giữ nguyên dạng cũ. Tháng 12 trên dữ liệu demo: Python cơ bản có Đặng Anh Nam (`hocsinh`) 71,1, Phan Minh Nam 37,0, Hoàng Tuấn Bình 7,0; C++ nâng cao có Trần Đăng Đạt 51,1; Thuật toán thi HSG có Đặng Ngọc Mai 78,1. Trang `/classes/2/leaderboard/` trả 200 qua ERP đang chạy. 69 kiểm thử đạt, gồm 9 bài mới trong `erp/center/test_leaderboard.py`.

- **14/12/2026, dữ liệu demo cho bảng xếp hạng:** 30 học sinh giả có lịch sử khác nhau rõ rệt để bảng xếp hạng giống thật. Trên OJ: thêm 12 contest (mỗi lớp một contest trên lớp và một bộ BTVN cho buổi đầu và buổi thứ hai của tháng 12, mã `gdg<py|cpp|hsg><lop|btvn><1|2>`) và khoảng 890 lượt nộp từ 3/11 đến sáng 14/12. Các lượt này được ghi thẳng vào MariaDB, không qua bộ chấm; mã nguồn của chúng là một dòng đánh dấu `# gdg-demo 2026-12`, nên xóa được bằng cách lọc theo dòng này. 20 lượt nộp được chấm thật trước đó vẫn giữ nguyên. Mỗi em có độ giỏi và độ chăm khác nhau: số bài, rating, số lần sai, ngày luyện và lúc làm BTVN khác nhau. Trên Supabase: điểm danh buổi 9, 10, 11/12 (trước đó chưa điểm danh), thay contest tạm `gdgkhoidong` ở buổi đầu tháng 12 bằng 12 contest mới, thêm buổi học 16, 17, 18/12 để BTVN tuần 2 có hạn nộp. Kết quả: 3 lớp × (tháng 12, tuần 7–13/12, tuần 14–20/12) không có hai em nào trùng tổng điểm; bảng tháng từ khoảng 14 đến 535 điểm.

## Còn cần làm hoặc xác minh

- Bảng xếp hạng chưa được thử bằng tài khoản học sinh, phụ huynh và gia sư thật qua trình duyệt; mới thử bằng kiểm thử tự động và trang admin. Mỗi lần tính, ERP đọc toàn bộ lịch sử nộp bài của từng em từ OJ; lớp đông hoặc lịch sử dài sẽ chậm và cần lưu đệm lâu hơn.

- OJ chạy trong WSL2 từ 13/12/2026 và cả 30 học sinh giả đã ghép tài khoản OJ. Mới 5 em có bài nộp demo; 25 em còn lại chưa có số liệu OJ. Bộ chấm chưa được kiểm tra lại bằng `verify.py`.
- Chất lượng câu chữ của Gemini trên dữ liệu thật có OJ. Bản nháp có thể sai chính tả nhẹ (đã gặp "nấc" thay cho "nốt"), nên gia sư vẫn phải đọc lại trước khi gửi.
- Giáo trình trong `erp/center/knowledge/` là bản mẫu; nhóm cần rà lại cho đúng chương trình thật.

## Bộ nhận diện GDGoc OJ và GDG ERP

- [Quy chuẩn nhận diện](BRAND_GUIDELINES.md) ghi logo, màu, kiểu chữ, họa tiết và mẫu bố cục dùng chung cho web và slide. Các giá trị triển khai nằm trong [theme dùng chung](../erp/assets/gdg-theme.css); ERP nạp trực tiếp qua `erp.css`, còn `ui/install.py` chép theme sang DMOJ.
- Trang chủ OJ dùng khối mã, terminal kính, ngoặc nhọn và con trỏ. Trang chủ ERP và báo cáo phụ huynh dùng chung mẫu minh họa cho lịch và tài liệu. Quỹ đạo chấm, bậc pixel, vòng vàng và tia sáng nối các màn hình với nhau. Ba hàng nhận xét vẫn giữ nhãn chữ; biểu mẫu, quyền xem, khoảng thời gian và dữ liệu vẫn dùng luồng cũ.
- Trang **Theo dõi con** của phụ huynh hiện lớp đang học, nhận xét gần nhất của gia sư, điểm danh 14 ngày và buổi học kế tiếp, và đổi được giữa các con đã liên kết. Trang đọc dữ liệu ERP; nút xem bài luyện mở thẳng phần luyện tập trong báo cáo.

## Hồ sơ học tập và đồng hồ OJ · 14/12/2026

- Xem [cách dùng, tiêu chí và triển khai](LEARNING.md). ERP thêm màn hình Kiến thức của lớp, đánh giá theo 44 tag, lịch sử ghi đè có lý do và 21 mã nhận xét. Gemini chỉ chọn mã đủ điều kiện. OJ ghi thời gian và mức hỗ trợ trong gdg_catalog. Để đọc dữ liệu này cần khóa learning.key riêng và quyền contest cũ.
- Đã kiểm tra 68 kiểm thử ERP trên SQLite, giao diện 390/1366 px, bộ cài DMOJ lặp lại và đồng hồ trên phiên Debian QEMU tạm thời với MariaDB, gồm chờ chấm, AC và chấm lại bằng lượt nộp giả. Máy ảo thử đã tắt. Chưa triển khai vào dữ liệu chính, chưa gọi Gemini thật cho chức năng mới. Cần hiệu chỉnh ngưỡng với dữ liệu đủ lớn.
- Hồ sơ phụ huynh nhóm 44 tag thành 8 nhóm, theo thứ tự xuất hiện trong chương trình gia sư công bố. Lớp có trên 6 mục mặc định thu gọn, mỗi cột mở một nhóm. Đã đạt 69 kiểm thử ERP và thử mở cả 8 nhóm bằng Chrome ở 320, 390 và 1366 px với dữ liệu giả.

## Tư liệu mục tiêu kỳ thi · 14/12/2026

- [Ghi chú nghiên cứu và quyết định sản phẩm](EXAM_RESEARCH.md) · [Tra cứu ngoại tuyến](../data/exam-research/index.html) · [Dữ liệu mẫu](../data/exam-research/catalog.json). Đã lập chỉ mục 156 hồ sơ chuyên 10, HSG THCS và HSG THPT. Xem kỹ 17 hồ sơ, ghi 106 nhóm điểm từ 35 bài và 10 dòng xét tuyển. Đã kiểm tra tổng điểm và giao diện 390/1366 px. Ghi rõ sai khác nguồn, chặn công bố mặc định. TikTok chưa có video xác minh được.
- Mở rộng ngày 14/12/2026 với [báo cáo toàn quốc](EXAM_RESEARCH.md) và [bảng tra cứu](../data/exam-research/toan-quoc.html). `nationwide.json` có 34 tỉnh, 82 trường, 1.145 URL qua nhiều năm, 474 trang đã mở, 148 trang có điểm từng bài và 63 trường có mốc điểm Tin 2026 tham khảo. Đã kiểm tra Excel, 2.286 đích liên kết khớp dữ liệu và giao diện 390/1366 px. Còn 15 trường cần xác minh, phải khử trùng đề liên kho và duyệt nguồn trước khi dùng.
- [Mục tiêu thi trên ERP](EXAM_GOALS.md) đã tích hợp kho nghiên cứu ở chế độ tra cứu. Migration 0017 tạo phiên bản đề đã duyệt, mục tiêu theo học sinh trong lớp và báo cáo theo tháng. Mã chính ở `erp/center/exams.py`, `exam_views.py`, `templates/exam_*.html` và `erp/assets/exams.*`. Gia sư đặt nhiều mục tiêu, xem dự thảo Gemini, duyệt để gia đình xem trong Hồ sơ học tập. Quản trị viên quản lý phiên bản chung. Không nhập hàng loạt tài liệu chưa xác minh.
- Kiểm chứng 14/12/2026 trên SQLite tách riêng với tài khoản và lượt nộp OJ giả. 79 kiểm thử ERP đạt, giao diện kiểm tra tại 390 và 1366 px. Đã thử Gemini thật cho nhận xét và tách đề. Đã kiểm tra bản nháp ẩn trước khi duyệt và hiển thị sau công bố. Tìm web qua Gemini gặp HTTP 429, có nút mở Google và kho cục bộ. Lịch sử theo tháng cập nhật khi gia sư duyệt. Chưa chạy migration trên Supabase hay thử với dữ liệu học sinh thật. Cần hiệu chuẩn quy tắc ước tính.

## Video demo sản phẩm

- **14/12/2026:** `docs/demo-gdgoc-oj-erp.mp4` là video motion graphic dài 28,3 giây, 1920×1080, 30 fps, H.264/AAC, có lời thuyết minh tiếng Việt và không có nhạc nền. Video giới thiệu luồng GDGoc OJ → GDG ERP → phụ huynh và Gemini hỗ trợ nhận xét. Các màn hình trong video là giao diện minh họa, dùng dữ liệu demo mốc 14/12/2026; đây không phải bản quay trực tiếp từ trình duyệt.

## Gộp và triển khai bản của nhóm · 14/12/2026

- Repo `IUsedToHaveALife/gdg-oj-erp-learning` (remote `friend`, commit `dadffcd`: hồ sơ học tập, đồng hồ OJ, mục tiêu thi) tách ra từ `224b4d2`, trước các commit WSL, bảng xếp hạng và tunnel. Đã gộp vào nhánh `deploy/learning-merge`:
  - `activity_pages` nhận cả `evidence` (hồ sơ học tập, tham số thứ 5) và `details` (bảng xếp hạng, truyền bằng tên).
  - API `/api/erp/classes/.../activity/...` trả cả `results`/`problems` (khi `detail=1`) và `ungraded`/`learning` (khi có khóa learning).
  - Hai migration `0016_leaderboard` và `0016_learning` được nối bằng `0018_merge_0016_leaderboard_0017_exam_goals`.
- 88 kiểm thử ERP đạt trên SQLite sau khi gộp.
- OJ trong WSL: chép `ui/` và `deploy/` vào `/opt/gdg-oj/project`, tạo `/etc/gdg-oj/learning.key`, chạy `ui/install.py`, migrate (`gdg_catalog.0002_clock`), collectstatic, khởi động lại `gdg-web`. Không chạy `import_sample.py`. Bản sao trước khi cập nhật: `/opt/gdg-oj/backup-before-learning-20261214.tgz`. Khóa learning đã chép vào `.local/erp-supabase/learning.key`.
- ERP trên Supabase: `localerp` đã chạy `0016_learning`, `0017_exam_goals`, `0018_merge` (chỉ tạo bảng mới).
- Link Quick Tunnel tối 14/12/2026 (đổi mỗi lần chạy): ERP `https://unsubscribe-easily-interest-viii.trycloudflare.com`, OJ `https://lanes-staffing-outlets-limiting.trycloudflare.com`. Lần này Cloudflare trả `429` khi tạo tunnel thứ hai liên tiếp; thử lại sau khoảng 5 phút thì được.
- Các trang ERP mới (`/exams/`, `/classes/1/knowledge/`, `/classes/1/exams/10/`, bảng xếp hạng, báo cáo học sinh 31 có đọc dữ liệu học tập từ OJ) trả 200 với tài khoản admin trên dữ liệu Supabase. Chưa thử các luồng mới bằng trình duyệt với tài khoản gia sư, phụ huynh và học sinh; chưa thử đồng hồ luyện bài trên OJ bằng một lượt làm bài thật. Nhánh `deploy/learning-merge` chưa commit.

## Đánh giá riêng cho từng học sinh demo · 14/12/2026

- Lệnh `python erp/manage.py seed_demo_evaluations` tạo đánh giá cho từng học sinh từ số liệu của chính em đó (điểm danh, contest OJ, bài về nhà, luyện bài), viết bằng quy tắc cố định, không gọi Gemini. Lệnh không ghi đè nhận xét đã có; các dòng đã tạo được liệt kê trong `STATE/demo-evaluations.json`, xóa bằng `--remove`. `--dry-run --student <mã>` chạy thử rồi hoàn tác. Kiểm thử hàm viết câu trong `erp/center/test_seed_demo.py` (91 kiểm thử ERP đạt).
- Đã chạy trên Supabase: 205 nhận xét sau buổi (mỗi em 3–9 buổi đã có mặt), 59 nhận xét theo kỳ (tháng 12 và tuần 07–13/12; mỗi em 30/30 có nội dung khác nhau), 18 chủ đề (6 tag OJ luyện nhiều nhất của mỗi lớp, đã dạy và công bố) và 78 đánh giá chủ đề của gia sư. 6 em có quá ít bài theo từng tag (dưới 2 bài) nên chưa có đánh giá chủ đề: Dương Đức An, Lý Minh Tú, Lê Anh Trí, Vũ Văn Khang, Dương Gia Trí, Lý Văn Khang.
- Đăng nhập `phuhuynh.demo` trên trình duyệt: báo cáo của Đặng Anh Nam hiện Đánh giá nhanh, Kiến thức theo chủ đề, nhận xét tuần/tháng và nhận xét sau từng buổi. Huy hiệu chủ đề phần lớn là "Chưa đủ dữ liệu", vì quy tắc tự động cần ít nhất 5 bài khác nhau mỗi tag trong 8 tuần; ý kiến của gia sư vẫn hiện trong từng mục.
- **Lỗi 403 CSRF khi dùng link tunnel (14/12/2026):** log ERP ghi `CSRF token from POST incorrect` ở `/dang-xuat/` và `/dang-nhap/`. Nguyên nhân thường là biểu mẫu mang mã cũ (bấm gửi hai lần, mở lại trang bằng Back, đăng nhập/đăng xuất ở tab khác). Gửi lại bằng cookie mới thì đăng nhập qua tunnel vẫn bình thường. `CSRF_FAILURE_VIEW = center.views.csrf_failure` nay thay trang 403: ở trang đăng nhập, người đã đăng nhập được chuyển tới `next` hoặc trang chủ, người chưa đăng nhập thấy lời nhắc rồi đăng nhập lại; biểu mẫu khác quay về trang trước (chỉ khi cùng tên miền). Kiểm thử trong `erp/center/test_csrf_failure.py`; 94 kiểm thử đạt; đã thử gửi mã cũ qua link tunnel.
- **Bỏ nhãn AI ở trang phụ huynh (14/12/2026, theo yêu cầu nhóm):** ô `ai_note` của nhận xét theo kỳ nay hiện chung trong mục "Nhận xét thêm" của gia sư, không còn tiêu đề "Nhận xét của AI". Trang gia sư đổi tên ô thành "Nhận xét tổng quát" và ghi rõ phụ huynh thấy ô này không kèm nhãn AI. Đã kiểm tra bằng `phuhuynh.hoangquan` (nhận xét tháng 12 của Phạm Hoàng Quân); 95 kiểm thử đạt.
