from datetime import date

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import CommandError
from django.test import SimpleTestCase, TestCase

from config.database import postgres_settings
from .management.commands.import_fake_students import import_students
from .models import Attendance, Classroom, Enrollment, Lesson, Person, StudentFeedback, PARENT, STUDENT, TUTOR
from .postgres import lock_down_schema, prepare_schema


class DatabaseSettingsTests(SimpleTestCase):
    def test_reads_a_supabase_url_into_the_erp_schema(self):
        db = postgres_settings("postgresql://postgres.abc:p%40ss%2Fw0rd@aws-1-ap-southeast-1.pooler.supabase.com/postgres")
        self.assertEqual((db["USER"], db["PASSWORD"], db["PORT"], db["NAME"]), ("postgres.abc", "p@ss/w0rd", 5432, "postgres"))
        self.assertEqual(db["OPTIONS"]["options"], "-c search_path=erp")
        self.assertEqual(db["OPTIONS"]["sslmode"], "require")

    def test_rejects_template_leftovers_without_echoing_the_password(self):
        for url in ("postgresql://postgres:[secret-pass@host:5432/postgres", "mysql://u:secret-pass@host/db",
                    "secret-pass"):
            with self.assertRaises(ValueError) as caught:
                postgres_settings(url)
            self.assertNotIn("secret-pass", str(caught.exception))

    def test_tests_never_use_the_database_in_env(self):
        self.assertEqual(settings.DATABASES["default"]["ENGINE"], "django.db.backends.sqlite3")


class ImportFakeStudentsTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("quantri")
        base = {"birth_date": date(2014, 5, 1), "grade": 7, "school": "THCS Bình Minh", "enrolled_on": date(2026, 3, 2),
                "as_of": date(2026, 12, 11), "attendance_total": 8}
        self.rows = [
            {**base, "full_name": "Học Sinh A", "class_name": "Python cơ bản", "parent_name": "Phụ Huynh A",
             "parent_phone": "0900000001", "parent_email": "a@example.com", "attendance_present": 6,
             "last_tutor_note": "Con cần luyện đều hơn."},
            {**base, "full_name": "Học Sinh B", "class_name": "Python cơ bản", "parent_name": "Phụ Huynh B",
             "parent_phone": "0900000002", "parent_email": "b@example.com", "attendance_present": 8,
             "last_tutor_note": ""},
            {**base, "full_name": "Học Sinh C", "class_name": "Lớp khác", "parent_name": None, "parent_phone": None,
             "parent_email": None, "attendance_present": 3, "enrolled_on": date(2026, 12, 1), "last_tutor_note": None},
        ]

    def test_builds_classes_lessons_and_matching_attendance(self):
        self.assertEqual(import_students(self.rows, self.admin), (2, 3, 18))
        room = Classroom.objects.get(name="Python cơ bản")
        self.assertEqual(room.tutor.name, "Nguyễn Thu Hà")
        self.assertEqual(Person.objects.filter(kind=TUTOR).count(), 2)
        self.assertEqual(set(room.students.values_list("name", flat=True)), {"Học Sinh A", "Học Sinh B"})
        self.assertEqual(Enrollment.objects.filter(left_on__isnull=True).count(), 3)
        student = Person.objects.get(name="Học Sinh A", kind=STUDENT)
        self.assertEqual(list(student.parents.values_list("kind", "phone")), [(PARENT, "0900000001")])

        lessons = list(room.lessons.order_by("date"))
        self.assertEqual(len(lessons), 9)
        self.assertEqual((lessons[0].date, lessons[-2].date, lessons[-1].date),
                         (date(2026, 10, 16), date(2026, 12, 4), date(2026, 12, 11)))
        self.assertEqual([lesson.roll_started for lesson in lessons], [True] * 8 + [False])
        self.assertEqual((lessons[2].topic, lessons[-1].topic), ("Vòng lặp for", "Buổi học tiếp theo"))

        def statuses(name):
            marks = Attendance.objects.filter(student__name=name, lesson__roll_started=True)
            return sorted(marks.values_list("status", flat=True))
        self.assertEqual(statuses("Học Sinh A"), sorted([Attendance.PRESENT] * 6 + [Attendance.EXCUSED, Attendance.ABSENT]))
        self.assertEqual(statuses("Học Sinh B"), [Attendance.PRESENT] * 8)
        self.assertEqual(statuses("Học Sinh C").count(Attendance.PRESENT), 3)
        self.assertEqual(Attendance.objects.filter(lesson=lessons[-1], status=Attendance.PENDING).count(), 2)
        # Joining after the first lesson still counts the student in from that lesson.
        # (Classes outside the known three are placed 3 days before the data date: first lesson 13/10.)
        self.assertEqual(Enrollment.objects.get(student__name="Học Sinh C").joined_on, date(2026, 10, 13))

        note = StudentFeedback.objects.get()
        self.assertEqual((note.student, note.period, note.start, note.tutor_note, note.author),
                         (student, "month", date(2026, 11, 1), "Con cần luyện đều hơn.", self.admin))

    def test_refuses_a_second_import(self):
        import_students(self.rows, self.admin)
        with self.assertRaises(CommandError):
            import_students(self.rows, self.admin)
        self.assertEqual(Classroom.objects.count(), 2)
        self.assertEqual(Lesson.objects.count(), 18)

    def test_postgres_housekeeping_is_a_no_op_on_sqlite(self):
        prepare_schema()
        lock_down_schema()


class LocalErpPortTests(SimpleTestCase):
    def test_refuses_to_start_a_second_server_on_a_busy_port(self):
        import socket
        from django.core.management import call_command
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen()
            port = busy.getsockname()[1]
            with self.assertRaises(CommandError) as caught:
                call_command("localerp", "--port", str(port))
        self.assertIn(f"Cổng {port} đang có một ERP khác chạy", str(caught.exception))
