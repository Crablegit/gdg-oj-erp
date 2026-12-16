from datetime import date, datetime
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Attendance, BillingMonth, BillingAdjustment, Classroom, Lesson, LessonContest, OJAccount, PARENT, Payment, Person, STUDENT, TUTOR
from .oj import OJError


class PracticeReportTests(TestCase):
    @patch("center.practice.read_object")
    def test_parent_home_prioritizes_latest_written_feedback_and_recent_lessons(self, read):
        now = timezone.make_aware(datetime(2026, 12, 10, 12))
        author = User.objects.create_user("reviewer")
        self.child.period_feedback.create(author=author, start=date(2026, 11, 1),
                                           achievement="Tự viết vòng lặp.", next_step="Làm thêm một bài.")
        self.child.period_feedback.create(author=author, start=date(2026, 12, 1), ai_note="Tóm tắt máy")
        room = self.lesson.classroom
        self.child.enrollments.create(classroom=room, joined_on=date(2026, 12, 1))
        self.child.marks.filter(lesson=self.lesson).update(status=Attendance.PRESENT)
        for day, status, cancelled in [
            (date(2026, 11, 26), Attendance.ABSENT, False),
            (date(2026, 11, 27), Attendance.EXCUSED, False),
            (date(2026, 12, 8), Attendance.ABSENT, True),
            (date(2026, 12, 9), Attendance.PENDING, False),
            (date(2026, 12, 11), Attendance.PENDING, False),
        ]:
            lesson = Lesson.objects.create(classroom=room, tutor=room.tutor, date=day,
                                           start="09:00", end="10:00", rate=0,
                                           cancelled_at=now if cancelled else None)
            self.child.marks.create(lesson=lesson, status=status)
        with patch("center.practice.timezone.localtime", return_value=now):
            response = self.client.get(reverse("home"))
        self.assertContains(response, "Theo dõi con")
        self.assertContains(response, "Tháng 11/2026")
        self.assertContains(response, "Làm thêm một bài.")
        self.assertContains(response, f"{self.url}#practice-title")
        self.assertNotContains(response, "Tóm tắt máy")
        self.assertEqual(response.context["totals"], {"present": 1, "absent": 1, "pending": 1})
        self.assertEqual(response.context["next_lesson"].date, date(2026, 12, 11))
        self.assertEqual(len(response.context["recent_marks"]), 3)
        self.assertIn("no-store", response.headers["Cache-Control"])
        read.assert_not_called()

    def test_parent_home_switches_only_between_linked_children(self):
        sibling = Person.objects.create(kind=STUDENT, name="Bình")
        sibling.parents.add(self.parent)
        stranger = Person.objects.create(kind=STUDENT, name="Chi")
        home = reverse("home")
        self.assertEqual(self.client.get(home).context["student"], self.child)
        response = self.client.get(home, {"student": sibling.pk})
        self.assertEqual(response.context["student"], sibling)
        self.assertContains(response, "Gia sư chưa đăng nhận xét cho con.")
        self.assertNotContains(response, stranger.name)
        self.assertEqual(self.client.get(home, {"student": stranger.pk}).status_code, 404)
        self.assertEqual(self.client.get(home, {"student": "khong-hop-le"}).status_code, 404)
        unlinked = User.objects.create_user("unlinked")
        Person.objects.create(kind=PARENT, name="Chưa liên kết", user=unlinked)
        self.client.force_login(unlinked)
        self.assertContains(self.client.get(home), "Chưa có hồ sơ học sinh")

    def test_tutor_publishes_three_lines_above_practice_and_preserves_existing_notes(self):
        self.account.delete()
        tutor = self.lesson.tutor
        tutor.user = User.objects.create_user("assigned")
        tutor.save()
        month = timezone.localdate().replace(day=1)
        record = self.child.period_feedback.create(author=tutor.user, start=month, tutor_note="Ghi chú cũ")
        edit = reverse("feedback_edit", args=[self.child.pk])
        self.assertContains(self.client.get(self.url), "Ghi chú cũ")
        self.assertEqual(self.client.post(edit, {"action": "publish"}).status_code, 403)
        self.client.force_login(tutor.user)
        fields = {"achievement": "Tự viết vòng lặp.", "difficulty": "Đôi lúc bỏ sót số cuối.",
                  "next_step": "Thử lại bài với n = 3.", "action": "publish", "month": month.strftime("%Y-%m")}
        self.assertContains(self.client.post(edit, {**fields, "difficulty": ""}), "Hãy điền đủ ba dòng")
        record.refresh_from_db()
        self.assertEqual(record.achievement, "")
        self.assertContains(self.client.post(edit, fields), "Đã công bố nhận xét")
        self.assertContains(self.client.get(edit), fields["next_step"])
        self.client.force_login(self.parent.user)
        html = self.client.get(self.url).content.decode()
        sections = ["<h1>An</h1>", fields["achievement"], fields["difficulty"], fields["next_step"],
                    "Ghi chú cũ", "Chi tiết luyện bài"]
        self.assertEqual(sorted(sections, key=html.index), sections)

    @patch("center.practice.timezone.localdate", return_value=date(2026, 12, 10))
    @patch("center.practice.read_object")
    def test_homework_progress_includes_unattempted_and_hides_incomplete_counts(self, read, today):
        def feed(path, room=None):
            page = self.feed(path, room)
            if room:
                page["members"]["8"] = [2, 3, 10, 10]
            return page
        read.side_effect = feed
        self.assertEqual(self.client.get(self.url).context["homework_progress"], (2, 3))
        read.side_effect = None
        read.return_value = {"profile": 17, "members": {}, "more": False, "rows": []}
        self.assertIsNone(self.client.get(self.url).context["homework_progress"])

    def test_report_shows_gemini_note_as_tutor_note_without_ai_label(self):
        self.account.delete()
        author = User.objects.create_user("note-author")
        self.child.period_feedback.create(author=author, start=date(2026, 12, 1), achievement="Tự viết vòng lặp.",
                                          tutor_note="Ghi chú gia sư", ai_note="Con tiến bộ rõ về số bài đúng.")
        response = self.client.get(self.url, {"period": "month", "month": "2026-12"})
        self.assertContains(response, "Con tiến bộ rõ về số bài đúng.")
        self.assertContains(response, "Nhận xét thêm")
        self.assertNotContains(response, "Nhận xét của AI")

    def test_report_shows_current_tutor_after_reassignment(self):
        self.account.delete()
        room = self.lesson.classroom
        self.child.enrollments.create(classroom=room, joined_on=date(2026, 12, 7))
        new_tutor = Person.objects.create(kind=TUTOR, name="New tutor")
        room.tutor = new_tutor
        room.save(update_fields=["tutor"])
        for month in ["2026-12", "2027-01"]:
            response = self.client.get(self.url, {"attendance_month": month})
            self.assertEqual(list(response.context["tutors"]), [new_tutor])
            self.assertEqual(response.context["tutors"][0].report_classes, [room.name])

    def test_parent_can_view_assigned_tutor_avatar_only(self):
        tutor = self.lesson.tutor
        tutor.avatar = b"test-avatar"
        tutor.save(update_fields=["avatar"])
        self.assertEqual(self.client.get(reverse("tutor_avatar", args=[tutor.pk])).status_code, 200)
        other = Person.objects.create(kind=TUTOR, name="Unrelated", avatar=b"other-avatar")
        self.assertEqual(self.client.get(reverse("tutor_avatar", args=[other.pk])).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("tutor_avatar", args=[tutor.pk])).status_code, 302)

    @patch("center.practice.timezone.localdate", return_value=date(2026, 12, 10))
    def test_parent_report_fees_refunds_and_tutor_scope(self, today):
        self.account.delete()
        self.lesson.rate = 150000
        self.lesson.save()
        self.child.marks.update(status="present")
        self.child.enrollments.create(classroom=self.lesson.classroom, joined_on=date(2026, 12, 7))
        other = Person.objects.create(kind=STUDENT, name="Other child")
        other.parents.add(self.parent)
        Attendance.objects.create(student=other, lesson=self.lesson, status="present", rate=900000)
        collector = User.objects.create_superuser("collector")
        for kind, amount in [(Payment.COLLECTION, 100000), (Payment.REFUND, 20000)]:
            Payment.objects.create(student=self.child, classroom=self.lesson.classroom, month=date(2026,12,1),
                                   amount=amount, kind=kind, date=date(2026,12,10),
                                   reference=uuid4(), collector=collector)
        outsider = Person.objects.create(kind=TUTOR, name="Unrelated tutor")
        response = self.client.get(self.url)
        fees = response.context["fees"]
        self.assertEqual((fees["total"], fees["paid"], fees["due"]), (0, 0, 0))
        self.assertEqual((fees["pending"][0]["total"], fees["pending"][0]["paid"]), (150000, 80000))
        self.assertEqual(list(response.context["tutors"]), [self.lesson.tutor])
        self.assertNotContains(response, outsider.name)
        self.assertContains(response, "150.000 đ")
        self.assertContains(response, "Tạm tính · Chưa chốt")
        period = BillingMonth.objects.create(month=date(2026, 11, 1), closed_by=collector)
        old = Lesson.objects.create(classroom=self.lesson.classroom, tutor=self.lesson.tutor,
                                    date=date(2026, 11, 2), start="09:00", end="10:00", rate=200000)
        Attendance.objects.create(student=self.child, lesson=old, status="present")
        BillingAdjustment.objects.create(student=self.child, classroom=self.lesson.classroom, period=period,
                                         amount=-50000, reason="discount", reference=uuid4(), created_by=collector)
        other_room = Classroom.objects.create(name="Second class", tutor=self.lesson.tutor, rate=0)
        Payment.objects.create(student=self.child, classroom=other_room, month=period.month,
                               amount=50000, date=date(2026,11,10), reference=uuid4(), collector=collector)
        fees = self.client.get(self.url, {"attendance_month": "2027-01"}).context["fees"]
        self.assertEqual((fees["total"], fees["paid"], fees["due"], fees["credit"]), (150000, 50000, 150000, 50000))
        self.assertEqual(len(fees["closed"]), 2)
        self.assertEqual(fees["pending"][0]["due"], 70000)

    def setUp(self):
        self.parent = Person.objects.create(kind=PARENT, name="Mẹ", user=User.objects.create_user("parent"))
        self.child = Person.objects.create(kind=STUDENT, name="An")
        self.child.parents.add(self.parent)
        self.account = OJAccount.objects.create(student=self.child, profile_id=17, username="an")
        tutor = Person.objects.create(kind=TUTOR, name="Gia sư")
        room = Classroom.objects.create(name="A", rate=0, tutor=tutor)
        self.lesson = Lesson.objects.create(classroom=room, tutor=tutor, date=date(2026, 12, 7),
                                           start="09:00", end="10:00", rate=0)
        Attendance.objects.create(lesson=self.lesson, student=self.child)
        for pk, category in [(7, "classwork"), (8, "homework"), (9, "other")]:
            LessonContest.objects.create(lesson=self.lesson, category=category, contest_id=pk, key=str(pk),
                                         synced_at=timezone.now())
        self.url = reverse("practice_report", args=[self.child.pk])
        self.client.force_login(self.parent.user)

    @staticmethod
    def feed(path, room=None):
        rows = [[1, "2026-12-07T02:30:00+00:00", 1, None, True],
                [2, "2026-12-07T12:01:00+00:00", 2, 8, False],
                [3, "2026-12-07T12:08:00+00:00", 2, 8, True],
                [4, "2026-12-07T18:00:00+00:00", 3, None, False],
                [5, "2026-12-09T12:00:00+00:00", 3, None, True],
                [6, "2026-12-09T13:00:00+00:00", 4, None, True],
                [7, "2026-12-09T14:00:00+00:00", 5, 9, False]]
        return {"profile": 17, "members": {"7": [4], "8": [2], "9": [5]} if room else {},
                "more": False, "rows": [rows[1], rows[2], rows[-1]] if room else rows}

    @patch("center.practice.timezone.localdate", return_value=date(2026, 12, 10))
    def test_monthly_attendance_uses_child_roster_and_keeps_calendar_in_sync(self, today):
        self.account.delete()
        self.child.marks.update(status=Attendance.PRESENT)
        for day, status, cancelled in [(8, "excused", False), (9, "", False), (14, "", False), (15, "", True)]:
            lesson = Lesson.objects.create(classroom=self.lesson.classroom, tutor=self.lesson.tutor,
                                           date=date(2026, 12, day), start="09:00", end="10:00", rate=0,
                                           cancelled_at=timezone.now() if cancelled else None)
            Attendance.objects.create(lesson=lesson, student=self.child, status=status)
        other = Person.objects.create(kind=STUDENT, name="Bạn cùng lớp")
        Attendance.objects.create(student=other, lesson=self.lesson, status="absent")
        response = self.client.get(self.url)
        data = response.context["attendance"]
        self.assertEqual((data["scheduled"], data["present"], data["absent"]), (4, 1, 1))
        self.assertEqual([s["label"] for s in data["sessions"]],
                         ["Có mặt", "Vắng có phép", "Chưa điểm danh", "Sắp học", "Đã hủy"])
        self.assertEqual(sum(len(items) for week in data["weeks"] for _, items in week), 5)
        self.assertContains(response, "Lịch học tháng 12/2026")
        other_month = self.client.get(self.url, {"attendance_month": "2027-01"})
        self.assertContains(other_month, "Con chưa có buổi học nào trong tháng này")
        self.assertContains(other_month, "Lịch học tháng 01/2027")

    @patch("center.practice.timezone.localdate", return_value=date(2026, 12, 10))
    @patch("center.practice.read_object")
    def test_filters_retries_local_dates_and_periods(self, read, today):
        read.side_effect = self.feed
        for query, expected in [({}, 2), ({"filters": 1}, 1), ({"filters": 1, "classwork": 1}, 3),
                                ({"filters": 1, "classwork": 1, "homework": 1}, 4)]:
            report = self.client.get(self.url, query).context
            self.assertEqual((report["solved"], report["total"]), (expected, expected))
        weekly = self.client.get(self.url).context
        self.assertEqual([(b["solved"], b["total"]) for b in weekly["bars"]][:3], [(1, 1), (0, 1), (1, 1)])
        self.assertTrue(weekly["bars"][-1]["future"])
        for period in ["month", "all"]:
            report = self.client.get(self.url, {"period": period}).context
            self.assertEqual((report["days"], report["total"]), (3, 2))
            self.assertEqual(report["bars"][-1]["total"], 2)

    @patch("center.practice.read_object")
    def test_access_empty_error_and_unlinked(self, read):
        other = Person.objects.create(kind=STUDENT, name="Bình")
        self.assertEqual(self.client.get(reverse("practice_report", args=[other.pk])).status_code, 404)
        read.assert_not_called()
        read.side_effect = OJError()
        self.assertContains(self.client.get(self.url), "Chưa tải được")
        read.side_effect = None
        read.return_value = {"profile": 17, "members": {}, "more": False, "rows": []}
        self.assertContains(self.client.get(self.url), "Chưa ghi nhận bài luyện")
        self.account.delete()
        self.assertContains(self.client.get(self.url), "chưa liên kết")

    @patch("center.practice.timezone.localdate", return_value=date(2026, 12, 10))
    @patch("center.practice.read_object", side_effect=feed)
    def test_custom_dates_and_enrollment(self, read, today):
        room = self.lesson.classroom
        self.child.enrollments.create(classroom=room, joined_on=date(2026, 12, 7))
        self.child.enrollments.create(classroom=room, joined_on=date(2026, 11, 1), left_on=date(2026, 11, 2))
        query = {"period": "custom", "from": "2026-12-08", "to": "2026-12-08"}
        response = self.client.get(self.url, query)
        self.assertContains(response, "6 ngày")
        ctx = response.context
        self.assertEqual((ctx["days"], ctx["solved"], ctx["total"], len(ctx["bars"])), (1, 0, 1, 1))
        for start in ["2026-11-11", "2026-08-15"]:
            ctx = self.client.get(self.url, {**query, "from": start}).context
            self.assertEqual(sum(bar["total"] for bar in ctx["bars"]), 2)
        read.reset_mock()
        for end in ["2026-12-07", "", "2026-12-11"]:
            self.assertContains(self.client.get(self.url, {**query, "to": end}), "Hãy chọn đủ hai ngày")
        read.assert_not_called()

    @patch("center.practice.read_object")
    def test_pages_and_invalid_cursor(self, read):
        from .practice import activity_pages
        first = dict(self.feed(""), more=True)
        second = dict(first, rows=[], more=False)
        read.side_effect = [first, second]
        pages = list(activity_pages(17, 0, (), None))
        self.assertEqual(len(pages), 2)
        self.assertIn("after=7", read.call_args.args[0])
        read.side_effect = [first, first]
        with self.assertRaises(OJError):
            list(activity_pages(17, 0, (), None))
