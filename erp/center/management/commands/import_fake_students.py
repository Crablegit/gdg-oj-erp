"""Nhập học sinh GIẢ từ bảng public.students và public.student_progress (tạo bằng supabase/fake_students.sql)
vào các bảng của ERP trên cùng database Supabase."""
import random
from datetime import time, timedelta

from django.contrib.auth.models import User
from django.core.management import BaseCommand, CommandError
from django.db import connection, transaction

from center.classroom_ops import create_lessons
from center.models import Attendance, Classroom, Enrollment, Lesson, Person, StudentFeedback, PARENT, STUDENT, TUTOR

DEMO_NOTE = "Lớp demo: dữ liệu GIẢ nhập từ bảng public.students trên Supabase."
# Fictional tutor, weekday offset from the data date (so the three classes fall on different days),
# lesson hours and the topics of the eight lessons before that date.
CLASSES = {
    "Python cơ bản": ("Nguyễn Thu Hà", 0, time(17, 30), time(19, 0),
                      ["Biến và kiểu dữ liệu", "Câu lệnh if", "Vòng lặp for", "Vòng lặp while", "Chuỗi",
                       "Danh sách", "Hàm", "Ôn tập"]),
    "C++ nâng cao": ("Trần Minh Khôi", 1, time(19, 15), time(20, 45),
                     ["Mảng một chiều", "Mảng hai chiều", "Xâu ký tự", "Hàm và tham chiếu", "Sắp xếp",
                      "Tìm kiếm nhị phân", "Đệ quy", "Ôn tập"]),
    "Thuật toán thi HSG": ("Lê Hoàng Phúc", 2, time(18, 0), time(19, 30),
                           ["Độ phức tạp thuật toán", "Mảng cộng dồn", "Hai con trỏ", "Tham lam",
                            "Quy hoạch động cơ bản", "Duyệt đồ thị BFS và DFS", "Đường đi ngắn nhất", "Ôn tập đề thi"]),
}
OTHER_CLASS = ("Gia sư demo", 3, time(18, 0), time(19, 30), [f"Buổi {number}" for number in range(1, 9)])
QUERY = """
    select s.full_name, s.birth_date, s.grade, s.school, s.class_name, s.parent_name, s.parent_phone,
           s.parent_email, s.enrolled_on, p.as_of, p.attendance_present, p.attendance_total, p.last_tutor_note
    from public.students s join public.student_progress p on p.student_id = s.id
    order by s.id
"""


def import_students(rows, author, seed=20261211):
    """Create classes, students with parents, enrollments, past lessons with matching attendance, the next
    lesson, and last month's tutor note. Returns (classes, students, lessons) counts."""
    names = sorted({row["class_name"] for row in rows})
    if Classroom.objects.filter(name__in=names).exists():
        raise CommandError("ERP đã có lớp " + ", ".join(names) + ". Có vẻ dữ liệu đã được nhập trước đó.")
    rng = random.Random(seed)
    lesson_count = 0
    with transaction.atomic():
        for class_name in names:
            members = [row for row in rows if row["class_name"] == class_name]
            tutor_name, offset, start, end, topics = CLASSES.get(class_name, OTHER_CLASS)
            as_of = max(row["as_of"] for row in members)
            past_days = [as_of - timedelta(days=offset + 7 * weeks) for weeks in range(len(topics), 0, -1)]
            tutor = Person.objects.create(kind=TUTOR, name=tutor_name)
            classroom = Classroom.objects.create(name=class_name, tutor=tutor, rate=150000, tutor_fee=100000,
                                                 program="Lập trình", teaching_format="Trực tiếp",
                                                 description=DEMO_NOTE)
            students = []
            for row in members:
                student = Person.objects.create(kind=STUDENT, name=row["full_name"], birth_date=row["birth_date"],
                                                grade=row["grade"], school=row["school"] or "")
                parent = Person.objects.create(kind=PARENT, name=row["parent_name"] or "Phụ huynh",
                                               phone=row["parent_phone"] or "", email=row["parent_email"] or "")
                student.parents.add(parent)
                Enrollment.objects.create(classroom=classroom, student=student,
                                          joined_on=min(row["enrolled_on"] or past_days[0], past_days[0]))
                classroom.students.add(student)
                students.append((student, row))

            slots = [(day, start, end) for day in past_days] + [(past_days[-1] + timedelta(days=7), start, end)]
            lessons = create_lessons(classroom, slots)
            for lesson, topic in zip(lessons, topics + ["Buổi học tiếp theo"]):
                lesson.topic = topic
            past = lessons[:-1]
            for lesson in past:
                lesson.roll_started = True
            Lesson.objects.bulk_update(lessons, ["topic", "roll_started"])
            lesson_count += len(lessons)

            marks = []
            for student, row in students:
                present = max(0, min(row["attendance_present"], len(past)))
                missed = sorted(rng.sample(range(len(past)), len(past) - present))
                excused = set(missed[:1]) if len(missed) >= 2 else set()
                by_lesson = {mark.lesson_id: mark for mark in Attendance.objects.filter(student=student, lesson__in=past)}
                for index, lesson in enumerate(past):
                    mark = by_lesson[lesson.pk]
                    mark.status = (Attendance.PRESENT if index not in missed else
                                   Attendance.EXCUSED if index in excused else Attendance.ABSENT)
                    marks.append(mark)
                if row["last_tutor_note"]:
                    month = (as_of.replace(day=1) - timedelta(days=1)).replace(day=1)
                    StudentFeedback.objects.create(student=student, author=author, period="month", start=month,
                                                   tutor_note=row["last_tutor_note"])
            Attendance.objects.bulk_update(marks, ["status"])
    return len(names), len(rows), lesson_count


class Command(BaseCommand):
    help = "Nhập học sinh giả từ public.students trên Supabase vào ERP (chạy một lần)."

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            raise CommandError("Lệnh này đọc bảng public.students trên Supabase. Hãy đặt DATABASE_URL trong .env.")
        author = User.objects.filter(is_superuser=True).order_by("pk").first()
        if author is None:
            raise CommandError("Chưa có tài khoản quản trị. Chạy python erp/manage.py localerp --init-only trước.")
        with connection.cursor() as cursor:
            cursor.execute(QUERY)
            columns = [column.name for column in cursor.description]
            rows = [dict(zip(columns, values)) for values in cursor.fetchall()]
        if not rows:
            raise CommandError("Không tìm thấy học sinh trong public.students. Hãy chạy supabase/fake_students.sql trước.")
        classes, students, lessons = import_students(rows, author)
        self.stdout.write(f"Đã nhập {students} học sinh vào {classes} lớp và tạo {lessons} buổi học.")
