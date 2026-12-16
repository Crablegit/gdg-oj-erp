from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from . import feedback_ai, knowledge
from .models import Attendance, Classroom, Lesson, LessonContest, OJAccount, Person, STUDENT, TUTOR


class KnowledgeSearchTests(SimpleTestCase):
    def test_finds_the_topic_with_or_without_diacritics_and_favours_the_course(self):
        for query in ("Vòng lặp while con còn nhầm điều kiện dừng", "vong lap while dieu kien dung"):
            self.assertEqual(knowledge.search(query)[0]["heading"].split(" › ")[-1], "Vòng lặp while")
        top = knowledge.search("Ôn tập Thuật toán thi HSG")[0]
        self.assertEqual(top["source"], "Giáo trình Thuật toán thi học sinh giỏi")
        self.assertEqual(knowledge.search(""), [])
        self.assertLessEqual(sum(len(item["text"]) for item in knowledge.search("vòng lặp mảng xâu", max_chars=300)), 300)

    def test_reads_new_files_without_a_restart(self):
        with TemporaryDirectory() as folder, patch.object(knowledge, "KNOWLEDGE_DIR", Path(folder)):
            self.assertEqual(knowledge.search("robot"), [])
            Path(folder, "robot.md").write_text("# Lớp Robot\n\n## Bài 1\n\n### Lắp robot\nNên luyện: lắp robot dò line.\n",
                                                encoding="utf-8")
            found = knowledge.search("robot dò line")
            self.assertEqual((found[0]["source"], found[0]["heading"]), ("Lớp Robot", "Bài 1 › Lắp robot"))


@patch("center.feedback_ai.timezone.localdate", return_value=date(2026, 12, 11))
@patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"})
@override_settings(ENV_FILE=Path("khong-ton-tai.env"))
class ExtraEvidenceTests(TestCase):
    def setUp(self):
        tutor = Person.objects.create(kind=TUTOR, name="Cô Hà", user=User.objects.create_user("tutor"))
        self.child = Person.objects.create(kind=STUDENT, name="Lê Minh An", grade=7)
        self.friend = Person.objects.create(kind=STUDENT, name="Trần Bình")
        room = Classroom.objects.create(name="Python cơ bản", rate=0, tutor=tutor)
        self.lesson = Lesson.objects.create(classroom=room, tutor=tutor, date=date(2026, 12, 10), start="18:00",
                                            end="19:30", rate=0, topic="Vòng lặp while", roll_started=True)
        missed = Lesson.objects.create(classroom=room, tutor=tutor, date=date(2026, 12, 8), start="18:00",
                                       end="19:30", rate=0, topic="Chuỗi", roll_started=True)
        Attendance.objects.create(lesson=self.lesson, student=self.child, status=Attendance.PRESENT,
                                  note="Lê Minh An đến muộn 10 phút")
        Attendance.objects.create(lesson=self.lesson, student=self.friend, status=Attendance.ABSENT)
        Attendance.objects.create(lesson=missed, student=self.child, status=Attendance.ABSENT)
        Attendance.objects.create(lesson=missed, student=self.friend, status=Attendance.PRESENT)
        OJAccount.objects.create(student=self.child, profile_id=1, username="an")
        OJAccount.objects.create(student=self.friend, profile_id=2, username="binh")
        LessonContest.objects.create(lesson=self.lesson, contest_id=7, key="c7", name="Buổi 9", visible=True,
                                     problems=["A", "B"], synced_at=timezone.now(), scores={
                                         "1": {"total": 100, "problems": [{"attempts": 1, "points": 100},
                                                                          {"attempts": 0, "points": None}]},
                                         "2": {"total": 0, "problems": [{"attempts": 1, "points": 0},
                                                                        {"attempts": 1, "points": 0}]}})

    @patch("center.feedback_ai.student_activity", return_value=([], False, None))
    def test_lesson_prompt_has_notes_class_numbers_profile_and_centre_documents(self, *_):
        evidence = feedback_ai.collect_evidence(self.lesson, self.child)
        self.assertIn("Ghi chú điểm danh: Lê Minh An đến muộn 10 phút.", evidence["criteria"]["attendance"]["text"])
        self.assertEqual(evidence["criteria"]["class"]["text"],
                         "Cả lớp có mặt 1/2 em ở buổi này; trung bình mỗi em thử 75% số bài contest.")
        self.assertEqual(evidence["documents"][0]["heading"].split(" › ")[-1], "Vòng lặp while")
        prompt = feedback_ai.build_prompt(self.lesson, self.child, evidence)
        for text in ("Học sinh khối 7, lớp Python cơ bản.", "con đến muộn 10 phút",
                     "Tài liệu của trung tâm liên quan:", "[Giáo trình Python cơ bản › Các bài học › Vòng lặp while]"):
            self.assertIn(text, prompt)
        for secret in ("Lê Minh", "Trần Bình"):
            self.assertNotIn(secret, prompt)

    @patch("center.feedback_ai.student_activity", return_value=([], False, None))
    def test_period_prompt_names_missed_topics_and_brings_the_absence_advice(self, *_):
        evidence = feedback_ai.collect_period_evidence(self.child, date(2026, 12, 7), date(2026, 12, 13))
        attendance = evidence["criteria"]["attendance"]["text"]
        self.assertIn("Nội dung các buổi con vắng: Chuỗi", attendance)
        self.assertEqual(evidence["criteria"]["class"]["text"],
                         "Trong kỳ, cả lớp có mặt 50% số lượt điểm danh; con có mặt 50%.")
        headings = [item["heading"].split(" › ")[-1] for item in evidence["documents"]]
        self.assertIn("Vòng lặp while", headings)
        self.assertIn("Khi con vắng học", headings)  # weak attendance always brings the centre's advice
        prompt = feedback_ai.build_period_prompt(self.child, "week", evidence)
        self.assertIn("Học sinh khối 7, lớp Python cơ bản.", prompt)
        self.assertIn("Tài liệu của trung tâm liên quan:", prompt)
