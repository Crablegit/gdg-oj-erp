-- DỮ LIỆU GIẢ cho demo GDG ERP: 30 học sinh hư cấu và số liệu cho 6 tiêu chí nhận xét.
-- Sinh tự động, mốc số liệu 11/12/2026. Tên, số điện thoại (0900000001–0900000030) và email
-- (@example.com) đều là giả. Mọi dòng có is_demo = true để dễ lọc hoặc xóa.
--
-- Chạy một lần trong Supabase Dashboard → SQL Editor → New query → dán toàn bộ file → Run.
-- Hai bảng bật RLS và không cấp quyền cho anon/authenticated: chỉ đọc được trong Dashboard hoặc
-- từ máy chủ bằng khóa bí mật (service_role). Muốn web đọc bằng khóa publishable thì thêm GRANT + policy.

begin;

create table public.students (
  id bigint generated always as identity primary key,
  full_name text not null,
  birth_date date,
  grade smallint check (grade between 1 and 12),
  school text,
  class_name text not null,
  parent_name text,
  parent_phone text,
  parent_email text,
  oj_username text unique,
  enrolled_on date,
  is_demo boolean not null default true,
  created_at timestamptz not null default now()
);
comment on table public.students is 'Học sinh GIẢ cho demo GDG ERP (is_demo = true).';
comment on column public.students.class_name is 'Lớp đang học ở trung tâm';
comment on column public.students.oj_username is 'Tài khoản GDG OJ giả';

create table public.student_progress (
  id bigint generated always as identity primary key,
  student_id bigint not null references public.students (id) on delete cascade,
  as_of date not null,
  attendance_present smallint not null,
  attendance_total smallint not null,
  homework_done smallint not null,
  homework_given smallint not null,
  practice_days_14 smallint not null check (practice_days_14 between 0 and 14),
  solved_recent_4w smallint not null check (solved_recent_4w >= 0),
  solved_previous_4w smallint not null check (solved_previous_4w >= 0),
  contest_score numeric(6, 1) not null,
  contest_attempted smallint not null,
  contest_problems smallint not null,
  last_tutor_note text,
  unique (student_id, as_of),
  check (attendance_present between 0 and attendance_total),
  check (homework_done between 0 and homework_given),
  check (contest_attempted between 0 and contest_problems)
);
comment on table public.student_progress is 'Số liệu GIẢ cho 6 tiêu chí nhận xét sau buổi học, theo ngày as_of.';
comment on column public.student_progress.attendance_present is 'Điểm danh: số buổi có mặt trong attendance_total buổi gần nhất';
comment on column public.student_progress.homework_done is 'Hoàn thành BTVN: số bài làm đúng trong homework_given bài (8 tuần)';
comment on column public.student_progress.practice_days_14 is 'Tần suất luyện tập: số ngày có nộp bài trong 14 ngày';
comment on column public.student_progress.solved_recent_4w is 'Tiến bộ: số bài đúng trong 4 tuần gần nhất (so với solved_previous_4w)';
comment on column public.student_progress.contest_score is 'Điểm contest OJ của buổi gần nhất';
comment on column public.student_progress.last_tutor_note is 'Nhận xét cũ của gia sư';

alter table public.students enable row level security;
alter table public.student_progress enable row level security;
revoke all on table public.students, public.student_progress from anon, authenticated;
grant select, insert, update, delete on table public.students, public.student_progress to service_role;

insert into public.students
  (full_name, birth_date, grade, school, class_name, parent_name, parent_phone, parent_email, oj_username, enrolled_on)
values
  ('Võ Gia Khoa', date '2014-12-27', 7, 'THCS Bình Minh', 'Python cơ bản', 'Huỳnh Thị Thủy', '0900000001', 'phuhuynh.khoa01@example.com', 'demo_khoa01', date '2026-09-11'),
  ('Dương Gia Trí', date '2015-06-23', 6, 'THCS Hòa Bình', 'Python cơ bản', 'Dương Văn Tuấn', '0900000002', 'phuhuynh.tri02@example.com', 'demo_tri02', date '2026-08-24'),
  ('Phan Khánh Thảo', date '2014-01-03', 7, 'THCS Bình Minh', 'Python cơ bản', 'Phan Văn Hưng', '0900000003', 'phuhuynh.thao03@example.com', 'demo_thao03', date '2026-04-28'),
  ('Phạm Quốc Nam', date '2013-01-24', 8, 'THCS Bình Minh', 'Python cơ bản', 'Trần Thị Hoa', '0900000004', 'phuhuynh.nam04@example.com', 'demo_nam04', date '2026-10-01'),
  ('Đặng Anh Nam', date '2015-11-09', 6, 'THCS Hòa Bình', 'Python cơ bản', 'Đặng Văn Lộc', '0900000005', 'phuhuynh.nam05@example.com', 'demo_nam05', date '2026-03-31'),
  ('Phan Minh Nam', date '2014-09-04', 7, 'THCS Sao Mai', 'Python cơ bản', 'Phan Văn Lộc', '0900000006', 'phuhuynh.nam06@example.com', 'demo_nam06', date '2026-02-15'),
  ('Hoàng Tuấn Bình', date '2013-08-24', 8, 'THCS Hòa Bình', 'Python cơ bản', 'Hoàng Văn Thành', '0900000007', 'phuhuynh.binh07@example.com', 'demo_binh07', date '2026-01-10'),
  ('Phan Gia Đạt', date '2013-04-30', 8, 'THCS Bình Minh', 'Python cơ bản', 'Võ Thị Dung', '0900000008', 'phuhuynh.dat08@example.com', 'demo_dat08', date '2026-01-21'),
  ('Lý Văn Khang', date '2013-01-25', 8, 'THCS Bình Minh', 'Python cơ bản', 'Nguyễn Thị Hạnh', '0900000009', 'phuhuynh.khang09@example.com', 'demo_khang09', date '2026-07-22'),
  ('Hồ Thị Phương', date '2015-02-15', 6, 'THCS Sao Mai', 'Python cơ bản', 'Hồ Văn Lộc', '0900000010', 'phuhuynh.phuong10@example.com', 'demo_phuong10', date '2026-05-30'),
  ('Đỗ Đức Quân', date '2012-03-31', 9, 'THCS Hòa Bình', 'C++ nâng cao', 'Huỳnh Thị Hoa', '0900000011', 'phuhuynh.quan11@example.com', 'demo_quan11', date '2026-02-21'),
  ('Trần Hoàng Tú', date '2011-08-04', 10, 'THPT Ánh Dương', 'C++ nâng cao', 'Trần Văn Tuấn', '0900000012', 'phuhuynh.tu12@example.com', 'demo_tu12', date '2026-11-21'),
  ('Ngô Gia Quân', date '2011-07-26', 10, 'THPT Hướng Dương', 'C++ nâng cao', 'Nguyễn Thị Thủy', '0900000013', 'phuhuynh.quan13@example.com', 'demo_quan13', date '2026-08-23'),
  ('Phạm Hoàng Quân', date '2012-01-23', 9, 'THCS Bình Minh', 'C++ nâng cao', 'Phạm Văn Hải', '0900000014', 'phuhuynh.quan14@example.com', 'demo_quan14', date '2026-05-26'),
  ('Dương Đức An', date '2011-10-28', 10, 'THPT Ánh Dương', 'C++ nâng cao', 'Lê Thị Lan', '0900000015', 'phuhuynh.an15@example.com', 'demo_an15', date '2026-08-30'),
  ('Lý Minh Tú', date '2011-01-23', 10, 'THPT Tân Tiến', 'C++ nâng cao', 'Đỗ Thị Thủy', '0900000016', 'phuhuynh.tu16@example.com', 'demo_tu16', date '2026-01-21'),
  ('Phan Gia Quân', date '2012-08-27', 9, 'THCS Sao Mai', 'C++ nâng cao', 'Phan Văn Hải', '0900000017', 'phuhuynh.quan17@example.com', 'demo_quan17', date '2026-03-17'),
  ('Lê Anh Trí', date '2012-01-11', 9, 'THCS Hòa Bình', 'C++ nâng cao', 'Bùi Thị Hoa', '0900000018', 'phuhuynh.tri18@example.com', 'demo_tri18', date '2026-10-22'),
  ('Lý Khánh Chi', date '2011-10-06', 10, 'THPT Tân Tiến', 'C++ nâng cao', 'Phan Thị Thủy', '0900000019', 'phuhuynh.chi19@example.com', 'demo_chi19', date '2026-10-22'),
  ('Vũ Văn Khang', date '2012-09-11', 9, 'THCS Sao Mai', 'C++ nâng cao', 'Vũ Văn Hải', '0900000020', 'phuhuynh.khang20@example.com', 'demo_khang20', date '2026-08-18'),
  ('Bùi Thảo Thảo', date '2010-11-26', 11, 'THPT Hướng Dương', 'Thuật toán thi HSG', 'Bùi Văn Tuấn', '0900000021', 'phuhuynh.thao21@example.com', 'demo_thao21', date '2026-02-05'),
  ('Hồ Minh Phong', date '2009-02-07', 12, 'THPT Tân Tiến', 'Thuật toán thi HSG', 'Dương Thị Loan', '0900000022', 'phuhuynh.phong22@example.com', 'demo_phong22', date '2026-10-10'),
  ('Đỗ Gia Hùng', date '2011-05-10', 10, 'THPT Ánh Dương', 'Thuật toán thi HSG', 'Lê Thị Hạnh', '0900000023', 'phuhuynh.hung23@example.com', 'demo_hung23', date '2026-07-20'),
  ('Hồ Bảo Lan', date '2011-05-01', 10, 'THPT Tân Tiến', 'Thuật toán thi HSG', 'Lý Thị Lan', '0900000024', 'phuhuynh.lan24@example.com', 'demo_lan24', date '2026-02-16'),
  ('Đặng Ngọc Mai', date '2010-11-22', 11, 'THPT Tân Tiến', 'Thuật toán thi HSG', 'Huỳnh Thị Hạnh', '0900000025', 'phuhuynh.mai25@example.com', 'demo_mai25', date '2026-06-24'),
  ('Hồ Phương Trang', date '2009-03-29', 12, 'THPT Ánh Dương', 'Thuật toán thi HSG', 'Lê Thị Thủy', '0900000026', 'phuhuynh.trang26@example.com', 'demo_trang26', date '2026-04-25'),
  ('Đỗ Văn Việt', date '2011-06-03', 10, 'THPT Tân Tiến', 'Thuật toán thi HSG', 'Đỗ Văn Cường', '0900000027', 'phuhuynh.viet27@example.com', 'demo_viet27', date '2026-08-01'),
  ('Phan Minh Huy', date '2009-03-17', 12, 'THPT Hướng Dương', 'Thuật toán thi HSG', 'Hoàng Thị Hạnh', '0900000028', 'phuhuynh.huy28@example.com', 'demo_huy28', date '2026-03-27'),
  ('Bùi Gia Hùng', date '2011-01-25', 10, 'THPT Hướng Dương', 'Thuật toán thi HSG', 'Vũ Thị Nga', '0900000029', 'phuhuynh.hung29@example.com', 'demo_hung29', date '2026-05-25'),
  ('Đặng Thảo Trang', date '2011-07-01', 10, 'THPT Ánh Dương', 'Thuật toán thi HSG', 'Đặng Văn Cường', '0900000030', 'phuhuynh.trang30@example.com', 'demo_trang30', date '2026-02-06');

insert into public.student_progress
  (student_id, as_of, attendance_present, attendance_total, homework_done, homework_given, practice_days_14,
   solved_recent_4w, solved_previous_4w, contest_score, contest_attempted, contest_problems, last_tutor_note)
select s.id, date '2026-12-11', v.attendance_present, v.attendance_total, v.homework_done, v.homework_given,
       v.practice_days_14, v.solved_recent_4w, v.solved_previous_4w, v.contest_score, v.contest_attempted,
       v.contest_problems, v.last_tutor_note
from (values
  ('demo_khoa01', 5, 8, 2, 9, 2, 1, 4, 0, 1, 4, 'Con vắng 2 buổi gần đây nên còn hổng phần mảng một chiều.'),
  ('demo_tri02', 3, 8, 4, 10, 1, 1, 2, 0, 0, 5, 'Con hay bỏ dở bài khi gặp lỗi, cần tập đọc thông báo lỗi.'),
  ('demo_thao03', 7, 8, 8, 8, 10, 11, 10, 300, 4, 4, 'Con chủ động hỏi khi vướng, nên luyện thêm bài quy hoạch động cơ bản.'),
  ('demo_nam04', 3, 8, 3, 11, 0, 0, 3, 0, 1, 3, 'Con vắng 2 buổi gần đây nên còn hổng phần mảng một chiều.'),
  ('demo_nam05', 8, 8, 9, 10, 5, 9, 8, 350, 4, 5, 'Con nắm chắc vòng lặp và tự viết được hàm, có thể thử bài khó hơn.'),
  ('demo_nam06', 7, 8, 3, 6, 3, 8, 9, 150, 3, 5, 'Con làm được bài cơ bản, còn chậm ở bài cần mảng hai chiều.'),
  ('demo_binh07', 8, 8, 5, 6, 5, 11, 9, 300, 3, 3, 'Con làm bài nhanh, cần trình bày code gọn và đặt tên biến rõ hơn.'),
  ('demo_dat08', 6, 8, 9, 11, 4, 5, 5, 250, 4, 5, 'Con hiểu bài trên lớp nhưng còn quên xét trường hợp biên như n = 0.'),
  ('demo_khang09', 3, 8, 3, 7, 2, 0, 3, 0, 1, 4, 'Con vắng 2 buổi gần đây nên còn hổng phần mảng một chiều.'),
  ('demo_phuong10', 7, 8, 9, 9, 8, 13, 10, 250, 4, 5, 'Con làm bài nhanh, cần trình bày code gọn và đặt tên biến rõ hơn.'),
  ('demo_quan11', 8, 8, 9, 11, 6, 13, 11, 200, 2, 3, 'Con làm bài nhanh, cần trình bày code gọn và đặt tên biến rõ hơn.'),
  ('demo_tu12', 8, 8, 7, 8, 10, 19, 14, 300, 4, 5, 'Con làm bài nhanh, cần trình bày code gọn và đặt tên biến rõ hơn.'),
  ('demo_quan13', 8, 8, 4, 6, 3, 8, 9, 0, 2, 3, 'Con hiểu bài trên lớp nhưng còn quên xét trường hợp biên như n = 0.'),
  ('demo_quan14', 7, 8, 5, 9, 3, 7, 5, 100, 3, 4, 'Con làm được bài cơ bản, còn chậm ở bài cần mảng hai chiều.'),
  ('demo_an15', 6, 8, 5, 9, 4, 6, 6, 300, 3, 4, 'Con làm được bài cơ bản, còn chậm ở bài cần mảng hai chiều.'),
  ('demo_tu16', 7, 8, 6, 9, 5, 5, 5, 200, 2, 3, 'Con cần luyện đều hơn ở nhà, mỗi tuần ít nhất 3 buổi ngắn.'),
  ('demo_quan17', 3, 8, 2, 9, 0, 0, 3, 0, 2, 4, 'Con còn nhầm điều kiện dừng của vòng lặp while, cần làm lại bài cũ.'),
  ('demo_tri18', 7, 8, 8, 12, 4, 6, 6, 100, 3, 4, 'Con cần luyện đều hơn ở nhà, mỗi tuần ít nhất 3 buổi ngắn.'),
  ('demo_chi19', 7, 8, 5, 7, 3, 4, 4, 200, 3, 5, 'Con làm được bài cơ bản, còn chậm ở bài cần mảng hai chiều.'),
  ('demo_khang20', 7, 8, 8, 10, 8, 12, 11, 300, 3, 3, 'Con làm bài nhanh, cần trình bày code gọn và đặt tên biến rõ hơn.'),
  ('demo_thao21', 5, 8, 4, 11, 1, 0, 1, 100, 2, 5, 'Con còn nhầm điều kiện dừng của vòng lặp while, cần làm lại bài cũ.'),
  ('demo_phong22', 7, 8, 7, 12, 3, 9, 9, 200, 3, 4, 'Con cần luyện đều hơn ở nhà, mỗi tuần ít nhất 3 buổi ngắn.'),
  ('demo_hung23', 8, 8, 4, 7, 2, 4, 4, 100, 3, 5, 'Con cần luyện đều hơn ở nhà, mỗi tuần ít nhất 3 buổi ngắn.'),
  ('demo_lan24', 8, 8, 3, 6, 4, 3, 4, 100, 2, 3, 'Con hiểu bài trên lớp nhưng còn quên xét trường hợp biên như n = 0.'),
  ('demo_mai25', 4, 8, 3, 10, 2, 2, 2, 0, 1, 5, 'Con còn nhầm điều kiện dừng của vòng lặp while, cần làm lại bài cũ.'),
  ('demo_trang26', 4, 8, 3, 10, 1, 1, 1, 0, 2, 5, 'Con vắng 2 buổi gần đây nên còn hổng phần mảng một chiều.'),
  ('demo_viet27', 7, 8, 5, 6, 9, 14, 13, 200, 2, 3, 'Con chủ động hỏi khi vướng, nên luyện thêm bài quy hoạch động cơ bản.'),
  ('demo_huy28', 8, 8, 10, 11, 9, 9, 7, 200, 3, 4, 'Con chủ động hỏi khi vướng, nên luyện thêm bài quy hoạch động cơ bản.'),
  ('demo_hung29', 8, 8, 6, 6, 7, 13, 8, 300, 4, 4, 'Con nắm chắc vòng lặp và tự viết được hàm, có thể thử bài khó hơn.'),
  ('demo_trang30', 6, 8, 6, 8, 3, 9, 9, 150, 3, 5, 'Con hiểu bài trên lớp nhưng còn quên xét trường hợp biên như n = 0.')
) as v (oj_username, attendance_present, attendance_total, homework_done, homework_given, practice_days_14,
        solved_recent_4w, solved_previous_4w, contest_score, contest_attempted, contest_problems, last_tutor_note)
join public.students s using (oj_username);

commit;

-- Kiểm tra nhanh sau khi chạy:
-- select class_name, count(*) from public.students group by 1 order by 1;
-- select count(*) from public.student_progress;
