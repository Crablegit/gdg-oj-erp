"""Generate supabase/fake_students.sql: 30 FAKE Vietnamese students plus learning metrics for the six
feedback criteria. Deterministic (fixed seed) so the file can be regenerated identically.
Usage: python supabase/make_fake_students.py supabase/fake_students.sql
Run the SQL once in Supabase Dashboard -> SQL Editor (see the header of the generated file)."""
import random
import sys
import unicodedata
from datetime import date, timedelta

rng = random.Random(20261211)
AS_OF = date(2026, 12, 11)

SURNAMES = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý"]
MALE_MIDDLE = ["Văn", "Minh", "Đức", "Quốc", "Gia", "Hoàng", "Tuấn", "Anh"]
FEMALE_MIDDLE = ["Thị", "Ngọc", "Thu", "Khánh", "Bảo", "Minh", "Thảo", "Phương"]
MALE_GIVEN = ["An", "Bình", "Dũng", "Đạt", "Hùng", "Khoa", "Long", "Nam", "Phong", "Phúc", "Quân", "Sơn", "Trí", "Tú",
              "Việt", "Huy", "Khang", "Kiên", "Duy", "Thịnh"]
FEMALE_GIVEN = ["Anh", "Châu", "Giang", "Hà", "Lan", "Linh", "Mai", "Nhi", "Quỳnh", "Tâm", "Thảo", "Trang", "Uyên", "Vy",
                "Yến", "Hân", "My", "Ngân", "Phương", "Chi"]
PARENT_MALE = ["Hải", "Thắng", "Cường", "Tuấn", "Hưng", "Lộc", "Thành", "Hòa"]
PARENT_FEMALE = ["Hoa", "Hương", "Lan", "Nga", "Thủy", "Hạnh", "Loan", "Dung"]
CLASSES = [("Python cơ bản", [6, 7, 8]), ("C++ nâng cao", [9, 10]), ("Thuật toán thi HSG", [10, 11, 12])]
SCHOOLS = {"THCS": ["THCS Bình Minh", "THCS Hòa Bình", "THCS Sao Mai"],
           "THPT": ["THPT Ánh Dương", "THPT Hướng Dương", "THPT Tân Tiến"]}
NOTES = {
    "strong": ["Con nắm chắc vòng lặp và tự viết được hàm, có thể thử bài khó hơn.",
               "Con làm bài nhanh, cần trình bày code gọn và đặt tên biến rõ hơn.",
               "Con chủ động hỏi khi vướng, nên luyện thêm bài quy hoạch động cơ bản."],
    "average": ["Con hiểu bài trên lớp nhưng còn quên xét trường hợp biên như n = 0.",
                "Con làm được bài cơ bản, còn chậm ở bài cần mảng hai chiều.",
                "Con cần luyện đều hơn ở nhà, mỗi tuần ít nhất 3 buổi ngắn."],
    "weak": ["Con vắng 2 buổi gần đây nên còn hổng phần mảng một chiều.",
             "Con còn nhầm điều kiện dừng của vòng lặp while, cần làm lại bài cũ.",
             "Con hay bỏ dở bài khi gặp lỗi, cần tập đọc thông báo lỗi."],
}


def ascii_slug(text):
    text = text.replace("Đ", "D").replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", text) if c.isascii() and c.isalnum()).lower()


def sql(value):
    if value is None:
        return "null"
    if isinstance(value, (int, float)):
        return f"{value:g}" if isinstance(value, float) else str(value)
    if isinstance(value, date):
        return f"date '{value.isoformat()}'"
    return "'" + str(value).replace("'", "''") + "'"


def metrics(kind):
    present = {"strong": rng.randint(7, 8), "average": rng.randint(6, 8), "weak": rng.randint(3, 6)}[kind]
    given = rng.randint(6, 12)
    ratio = {"strong": rng.uniform(0.8, 1), "average": rng.uniform(0.5, 0.8), "weak": rng.uniform(0.1, 0.45)}[kind]
    days = {"strong": rng.randint(5, 10), "average": rng.randint(2, 5), "weak": rng.randint(0, 2)}[kind]
    before = {"strong": rng.randint(6, 14), "average": rng.randint(3, 9), "weak": rng.randint(1, 5)}[kind]
    recent = {"strong": before + rng.randint(1, 6), "average": max(0, before + rng.randint(-1, 2)),
              "weak": max(0, before - rng.randint(0, 4))}[kind]
    problems = rng.randint(3, 5)
    attempted = {"strong": rng.randint(problems - 1, problems), "average": rng.randint(problems // 2 + 1, problems - 1),
                 "weak": rng.randint(0, problems // 2)}[kind]
    points = {"strong": [100, 100, 50], "average": [100, 50, 0], "weak": [50, 0, 0]}[kind]
    score = float(sum(rng.choice(points) for _ in range(attempted)))
    return [present, 8, round(given * ratio), given, days, recent, before, score, attempted, problems,
            rng.choice(NOTES[kind])]


def main(output):
    kinds = ["strong"] * 10 + ["average"] * 12 + ["weak"] * 8
    rng.shuffle(kinds)
    students, progress, used = [], [], set()
    for number in range(1, 31):
        class_name, grades = CLASSES[(number - 1) // 10]
        grade = rng.choice(grades)
        male = rng.random() < 0.55
        while True:
            surname = rng.choice(SURNAMES)
            name = f"{surname} {rng.choice(MALE_MIDDLE if male else FEMALE_MIDDLE)} {rng.choice(MALE_GIVEN if male else FEMALE_GIVEN)}"
            if name not in used:
                used.add(name)
                break
        born = date(2026 - grade - 5, 1, 1) + timedelta(days=rng.randint(0, 364))
        school = rng.choice(SCHOOLS["THCS" if grade <= 9 else "THPT"])
        mother = rng.random() < 0.6
        parent = (f"{rng.choice(SURNAMES)} Thị {rng.choice(PARENT_FEMALE)}" if mother
                  else f"{surname} Văn {rng.choice(PARENT_MALE)}")
        slug = ascii_slug(name.split()[-1])
        username = f"demo_{slug}{number:02d}"
        enrolled = date(2026, 1, 5) + timedelta(days=rng.randint(0, 320))
        students.append([name, born, grade, school, class_name, parent, f"09000000{number:02d}",
                         f"phuhuynh.{slug}{number:02d}@example.com", username, enrolled])
        progress.append([username] + metrics(kinds[number - 1]))

    lines = [
        "-- DỮ LIỆU GIẢ cho demo GDG ERP: 30 học sinh hư cấu và số liệu cho 6 tiêu chí nhận xét.",
        f"-- Sinh tự động, mốc số liệu {AS_OF:%d/%m/%Y}. Tên, số điện thoại (0900000001–0900000030) và email",
        "-- (@example.com) đều là giả. Mọi dòng có is_demo = true để dễ lọc hoặc xóa.",
        "--",
        "-- Chạy một lần trong Supabase Dashboard → SQL Editor → New query → dán toàn bộ file → Run.",
        "-- Hai bảng bật RLS và không cấp quyền cho anon/authenticated: chỉ đọc được trong Dashboard hoặc",
        "-- từ máy chủ bằng khóa bí mật (service_role). Muốn web đọc bằng khóa publishable thì thêm GRANT + policy.",
        "",
        "begin;",
        "",
        "create table public.students (",
        "  id bigint generated always as identity primary key,",
        "  full_name text not null,",
        "  birth_date date,",
        "  grade smallint check (grade between 1 and 12),",
        "  school text,",
        "  class_name text not null,",
        "  parent_name text,",
        "  parent_phone text,",
        "  parent_email text,",
        "  oj_username text unique,",
        "  enrolled_on date,",
        "  is_demo boolean not null default true,",
        "  created_at timestamptz not null default now()",
        ");",
        "comment on table public.students is 'Học sinh GIẢ cho demo GDG ERP (is_demo = true).';",
        "comment on column public.students.class_name is 'Lớp đang học ở trung tâm';",
        "comment on column public.students.oj_username is 'Tài khoản GDG OJ giả';",
        "",
        "create table public.student_progress (",
        "  id bigint generated always as identity primary key,",
        "  student_id bigint not null references public.students (id) on delete cascade,",
        "  as_of date not null,",
        "  attendance_present smallint not null,",
        "  attendance_total smallint not null,",
        "  homework_done smallint not null,",
        "  homework_given smallint not null,",
        "  practice_days_14 smallint not null check (practice_days_14 between 0 and 14),",
        "  solved_recent_4w smallint not null check (solved_recent_4w >= 0),",
        "  solved_previous_4w smallint not null check (solved_previous_4w >= 0),",
        "  contest_score numeric(6, 1) not null,",
        "  contest_attempted smallint not null,",
        "  contest_problems smallint not null,",
        "  last_tutor_note text,",
        "  unique (student_id, as_of),",
        "  check (attendance_present between 0 and attendance_total),",
        "  check (homework_done between 0 and homework_given),",
        "  check (contest_attempted between 0 and contest_problems)",
        ");",
        "comment on table public.student_progress is 'Số liệu GIẢ cho 6 tiêu chí nhận xét sau buổi học, theo ngày as_of.';",
        "comment on column public.student_progress.attendance_present is 'Điểm danh: số buổi có mặt trong attendance_total buổi gần nhất';",
        "comment on column public.student_progress.homework_done is 'Hoàn thành BTVN: số bài làm đúng trong homework_given bài (8 tuần)';",
        "comment on column public.student_progress.practice_days_14 is 'Tần suất luyện tập: số ngày có nộp bài trong 14 ngày';",
        "comment on column public.student_progress.solved_recent_4w is 'Tiến bộ: số bài đúng trong 4 tuần gần nhất (so với solved_previous_4w)';",
        "comment on column public.student_progress.contest_score is 'Điểm contest OJ của buổi gần nhất';",
        "comment on column public.student_progress.last_tutor_note is 'Nhận xét cũ của gia sư';",
        "",
        "alter table public.students enable row level security;",
        "alter table public.student_progress enable row level security;",
        "revoke all on table public.students, public.student_progress from anon, authenticated;",
        "grant select, insert, update, delete on table public.students, public.student_progress to service_role;",
        "",
        "insert into public.students",
        "  (full_name, birth_date, grade, school, class_name, parent_name, parent_phone, parent_email, oj_username, enrolled_on)",
        "values",
        ",\n".join("  (" + ", ".join(sql(v) for v in row) + ")" for row in students) + ";",
        "",
        "insert into public.student_progress",
        "  (student_id, as_of, attendance_present, attendance_total, homework_done, homework_given, practice_days_14,",
        "   solved_recent_4w, solved_previous_4w, contest_score, contest_attempted, contest_problems, last_tutor_note)",
        f"select s.id, {sql(AS_OF)}, v.attendance_present, v.attendance_total, v.homework_done, v.homework_given,",
        "       v.practice_days_14, v.solved_recent_4w, v.solved_previous_4w, v.contest_score, v.contest_attempted,",
        "       v.contest_problems, v.last_tutor_note",
        "from (values",
        ",\n".join("  (" + ", ".join(sql(v) for v in row) + ")" for row in progress),
        ") as v (oj_username, attendance_present, attendance_total, homework_done, homework_given, practice_days_14,",
        "        solved_recent_4w, solved_previous_4w, contest_score, contest_attempted, contest_problems, last_tutor_note)",
        "join public.students s using (oj_username);",
        "",
        "commit;",
        "",
        "-- Kiểm tra nhanh sau khi chạy:",
        "-- select class_name, count(*) from public.students group by 1 order by 1;",
        "-- select count(*) from public.student_progress;",
        "",
    ]
    with open(output, "w", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines))
    from collections import Counter
    print("Hoc sinh theo lop:", dict(Counter(row[4] for row in students)))
    print("Nhom nang luc:", dict(Counter(kinds)))
    print("Vi du 3 hoc sinh:")
    for row, prog in list(zip(students, progress))[:3]:
        print(f"  {row[0]} | lop {row[2]} {row[3]} | {row[4]} | OJ {row[8]} | co mat {prog[1]}/{prog[2]}, "
              f"BTVN {prog[3]}/{prog[4]}, luyen {prog[5]}/14 ngay, bai dung {prog[7]}->{prog[6]}, contest {prog[8]:g} diem")


if __name__ == "__main__":
    main(sys.argv[1])
