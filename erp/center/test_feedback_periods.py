import json
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import (Attendance, Classroom, Lesson, LessonFeedback, Person, StudentFeedback, PARENT, STUDENT, TUTOR,
                     period_bounds, period_label)

TODAY = date(2026, 12, 11)  # a Friday


class PeriodTests(SimpleTestCase):
    def test_bounds_and_labels(self):
        wednesday = date(2026, 12, 9)
        self.assertEqual(period_bounds("day", wednesday), (wednesday, wednesday))
        self.assertEqual(period_bounds("week", wednesday), (date(2026, 12, 7), date(2026, 12, 13)))
        self.assertEqual(period_bounds("week", date(2026, 12, 31)), (date(2026, 12, 28), date(2027, 1, 3)))
        self.assertEqual(period_bounds("month", date(2026, 2, 14)), (date(2026, 2, 1), date(2026, 2, 28)))
        self.assertEqual(period_label("day", wednesday), "Ngày 09/12/2026")
        self.assertEqual(period_label("week", date(2026, 12, 7)), "Tuần 07/12 – 13/12/2026")
        self.assertEqual(period_label("month", date(2026, 12, 1)), "Tháng 12/2026")


@patch("center.practice.timezone.localdate", return_value=TODAY)
class FeedbackPeriodPageTests(TestCase):
    def setUp(self):
        self.tutor = Person.objects.create(kind=TUTOR, name="Cô Hà", user=User.objects.create_user("tutor"))
        self.parent = Person.objects.create(kind=PARENT, name="Mẹ", user=User.objects.create_user("parent"))
        self.child = Person.objects.create(kind=STUDENT, name="An")
        self.child.parents.add(self.parent)
        Classroom.objects.create(name="Python", rate=0, tutor=self.tutor).students.add(self.child)
        self.edit = reverse("feedback_edit", args=[self.child.pk])
        self.lines = {"achievement": "Tự viết vòng lặp.", "difficulty": "Quên xét n = 0.", "next_step": "Làm lại bài 2."}
        self.client.force_login(self.tutor.user)

    def publish(self, **fields):
        return self.client.post(self.edit, {**self.lines, "action": "publish", **fields})

    def test_tutor_publishes_for_a_day_a_week_and_a_month(self, _today):
        self.assertContains(self.publish(period="day", date="2026-12-10"), "Đã công bố nhận xét ngày 10/12/2026")
        # Any day of the week stores the week from its Monday.
        self.assertContains(self.publish(period="week", date="2026-12-09"), "Đã công bố nhận xét tuần 07/12 – 13/12/2026")
        self.assertContains(self.publish(period="month", month="2026-11"), "Đã công bố nhận xét tháng 11/2026")
        stored = set(StudentFeedback.objects.values_list("period", "start"))
        self.assertEqual(stored, {("day", date(2026, 12, 10)), ("week", date(2026, 12, 7)), ("month", date(2026, 11, 1))})
        # Publishing the same week again from another of its days updates that week instead of adding a row.
        self.publish(period="week", date="2026-12-11", next_step="Làm thêm bài 3.")
        self.assertEqual(StudentFeedback.objects.get(period="week").next_step, "Làm thêm bài 3.")
        self.assertEqual(StudentFeedback.objects.count(), 3)
        page = self.client.get(self.edit, {"period": "week", "date": "2026-12-08"})
        self.assertContains(page, "Làm thêm bài 3.")
        self.assertContains(page, "thứ Hai 07/12 đến Chủ nhật 13/12/2026")
        self.assertContains(page, 'aria-current="page">Theo tuần')

    def test_old_month_links_still_work_and_bad_periods_are_rejected(self, _today):
        past = self.client.get(self.edit, {"month": "2026-11"})
        self.assertContains(past, "Công bố tháng 11/2026")
        self.assertContains(past, "?period=week&amp;date=2026-11-30")  # the tabs open on that month's last day
        self.assertContains(self.client.get(self.edit), "?period=week&amp;date=2026-12-11")  # current month: today
        for query in ({"period": "day", "date": "2026-12-12"}, {"period": "week", "date": "2026-12-14"},
                      {"period": "month", "month": "2027-01"}, {"period": "year"}, {"period": "day", "date": "hôm nay"}):
            response = self.client.get(self.edit, query)
            self.assertEqual(response.status_code, 400, query)
            self.assertContains(response, "Kỳ nhận xét chưa hợp lệ.", status_code=400)
        self.assertFalse(StudentFeedback.objects.exists())

    def test_parents_see_the_latest_period_and_the_report_lists_overlapping_ones(self, _today):
        author = self.tutor.user
        self.child.period_feedback.create(author=author, period="month", start=date(2026, 11, 1), tutor_note="Tháng trước.")
        self.child.period_feedback.create(author=author, period="week", start=date(2026, 12, 7), **self.lines)
        self.child.period_feedback.create(author=author, period="day", start=date(2026, 11, 20), tutor_note="Ngày cũ.")
        self.client.force_login(self.parent.user)
        with patch("center.practice.timezone.localtime", return_value=timezone.make_aware(datetime(2026, 12, 11, 12))):
            home = self.client.get(reverse("home"))
        self.assertContains(home, "Tuần 07/12 – 13/12/2026")
        self.assertContains(home, "Tự viết vòng lặp.")
        self.assertNotContains(home, "Tháng trước.")
        # "Tuần này" (07–11/12) overlaps the week only; "Toàn bộ" lists all three, newest first.
        report = reverse("practice_report", args=[self.child.pk])
        week = self.client.get(report).content.decode()
        self.assertIn("Cô Hà · Tuần 07/12 – 13/12/2026", week)
        self.assertNotIn("Ngày cũ.", week)
        everything = self.client.get(report, {"period": "all"}).content.decode()
        for text in ("Tuần 07/12 – 13/12/2026", "Ngày 20/11/2026", "Tháng 11/2026"):
            self.assertIn(text, everything)


def gemini_answer(draft):
    import io, json
    body = {"candidates": [{"content": {"parts": [{"text": json.dumps(draft, ensure_ascii=False)}]}}]}
    return io.BytesIO(json.dumps(body).encode())


@patch("center.practice.timezone.localdate", return_value=TODAY)
@patch("center.feedback_ai.timezone.localdate", return_value=TODAY)
@patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"})
@override_settings(ENV_FILE=Path("khong-ton-tai.env"))  # a developer's real .env must not leak into tests
class PeriodGeminiDraftTests(TestCase):
    DRAFT = {"achievement": "Trong tuần con học vòng lặp for.", "difficulty": "Con vắng một buổi.",
             "next_step": "Con làm lại bài buổi 09/12.", "note": "Con có mặt 1/2 buổi trong tuần."}

    def setUp(self):
        self.tutor = Person.objects.create(kind=TUTOR, name="Cô Hà", user=User.objects.create_user("tutor"))
        self.child = Person.objects.create(kind=STUDENT, name="Nguyễn Văn An", phone="0901234567", email="an@example.com")
        room = Classroom.objects.create(name="Python", rate=0, tutor=self.tutor)
        for day, status, topic in [(date(2026, 12, 4), Attendance.PRESENT, "Ngoài tuần"),
                                   (date(2026, 12, 7), Attendance.PRESENT, "Vòng lặp for"),
                                   (date(2026, 12, 9), Attendance.ABSENT, "Vòng lặp while")]:
            lesson = Lesson.objects.create(classroom=room, tutor=self.tutor, date=day, start="18:00", end="19:30",
                                           rate=0, topic=topic, roll_started=True)
            Attendance.objects.create(lesson=lesson, student=self.child, status=status)
        LessonFeedback.objects.create(lesson=Lesson.objects.get(date=date(2026, 12, 7)), student=self.child,
                                      author=self.tutor.user, achievement="Nguyễn Văn An tự viết vòng lặp.",
                                      difficulty="Quên xét n = 0.", next_step="Làm bài 2.", published_at=timezone.now())
        self.child.period_feedback.create(author=self.tutor.user, period="month", start=date(2026, 11, 1),
                                          tutor_note="Tháng 11 con đi học đều. Gọi 0901234567 nếu cần.")
        self.edit = reverse("feedback_edit", args=[self.child.pk])
        self.client.force_login(self.tutor.user)

    @patch("center.feedback_ai.urlopen")
    def test_drafts_from_the_week_and_keeps_the_tutor_note(self, urlopen, *_):
        urlopen.return_value = gemini_answer(self.DRAFT)
        response = self.client.post(self.edit, {"period": "week", "date": "2026-12-09", "action": "generate",
                                                "tutor_note": "Ghi chú riêng của gia sư"})
        for text in ("Trong tuần con học vòng lặp for.", "Con có mặt 1/2 buổi trong tuần.", "Ghi chú riêng của gia sư",
                     "Dữ liệu Gemini đã dùng", "Có mặt 1/2 buổi đã điểm danh (vắng không phép 1, vắng có phép 0)"):
            self.assertContains(response, text)
        self.assertFalse(StudentFeedback.objects.filter(period="week").exists())  # drafting never publishes

        body = json.loads(urlopen.call_args[0][0].data)
        prompt = body["contents"][0]["parts"][0]["text"]
        self.assertIn("tổng kết việc học của con", body["systemInstruction"]["parts"][0]["text"])
        for text in ("Kỳ nhận xét: Tuần 07/12 – 13/12/2026, số liệu từ 07/12 đến 11/12/2026.", "Vòng lặp for",
                     "Buổi 07/12: con tự viết vòng lặp.", "Tháng 11/2026 (kỳ trước): Tháng 11 con đi học đều.",
                     "- Tần suất luyện tập: không có dữ liệu, không nhắc tới."):
            self.assertIn(text, prompt)
        # The reason a criterion has no data is shown to the tutor only, never sent as something to act on.
        self.assertContains(response, "Con chưa ghép tài khoản OJ.")
        for secret in ("Nguyễn", "0901234567", "an@example.com", "Ngoài tuần", "ghép tài khoản"):
            self.assertNotIn(secret, prompt)

    def test_a_day_without_lessons_and_a_month_are_measured_on_their_own_dates(self, *_):
        from .feedback_ai import collect_period_evidence
        day = collect_period_evidence(self.child, date(2026, 12, 8), date(2026, 12, 8), TODAY)
        self.assertEqual(day["criteria"]["attendance"]["level"], "none")
        month = collect_period_evidence(self.child, date(2026, 12, 1), date(2026, 12, 31), TODAY)
        self.assertEqual((month["last"], month["criteria"]["attendance"]["present"]), (TODAY, 2))

    @patch("center.feedback_ai.urlopen")
    def test_errors_and_a_missing_key_keep_what_the_tutor_typed(self, urlopen, *_):
        urlopen.side_effect = HTTPError("u", 429, "x", {}, None)
        typed = {"period": "day", "date": "2026-12-07", "action": "generate", "achievement": "Bản đang gõ"}
        response = self.client.post(self.edit, typed)
        self.assertContains(response, "Đã hết hạn mức Gemini")
        self.assertContains(response, "Bản đang gõ")
        with patch.dict("os.environ", {"GEMINI_API_KEY": ""}):
            page = self.client.get(self.edit)
            self.assertContains(page, 'disabled title="Chưa cấu hình khóa Gemini"')
            self.assertContains(self.client.post(self.edit, typed), "Chưa cấu hình khóa Gemini")
        self.assertFalse(StudentFeedback.objects.filter(period="day").exists())

    @patch("center.feedback_ai.urlopen")
    def test_a_period_without_any_measured_data_is_not_sent_to_gemini(self, urlopen, *_):
        # 08/12 has no lesson and the child has no OJ account: only old feedback exists, so no draft is requested.
        response = self.client.post(self.edit, {"period": "day", "date": "2026-12-08", "action": "generate"})
        self.assertContains(response, "Kỳ này chưa có số liệu để Gemini dựa vào")
        urlopen.assert_not_called()
