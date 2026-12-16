import io
import json
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import feedback_ai
from .models import (Attendance, Classroom, Lesson, LessonContest, LessonFeedback, OJAccount, PARENT, Person,
                     STUDENT, TUTOR)
from .oj import OJError

TODAY = date(2026, 12, 10)


def gemini_reply(draft):
    body = {"candidates": [{"content": {"parts": [{"text": json.dumps(draft, ensure_ascii=False)}]}}]}
    return io.BytesIO(json.dumps(body).encode())


DRAFT = {"achievement": "Con tự viết được vòng lặp.", "difficulty": "Con còn quên xét n = 0.",
         "next_step": "Con làm lại bài 2 trước buổi tới.", "note": "Con đi học đều."}


class EnvFileTests(SimpleTestCase):
    def test_reads_values_the_way_windows_editors_save_them(self):
        content = ('# chú thích\n\nGEMINI_API_KEY = "khoa-co-ngoac"\nexport GDG_GEMINI_MODEL=gemini-thu\n'
                   "TRONG=\n# GHI_CHU=bo-qua\nKHONG_CO_DAU_BANG\n")
        with TemporaryDirectory() as folder:
            for encoding in ("utf-8", "utf-8-sig", "utf-16"):
                path = Path(folder) / ".env"
                path.write_text(content, encoding=encoding)
                self.assertEqual(feedback_ai.read_env_file(path),
                                 {"GEMINI_API_KEY": "khoa-co-ngoac", "GDG_GEMINI_MODEL": "gemini-thu"}, encoding)
        self.assertEqual(feedback_ai.read_env_file(Path(folder) / "khong-co.env"), {})

    def test_environment_wins_and_file_changes_apply_without_restart(self):
        with TemporaryDirectory() as folder, override_settings(ENV_FILE=Path(folder) / ".env"):
            path = Path(folder) / ".env"
            with patch.dict("os.environ", {"GEMINI_API_KEY": ""}):
                self.assertEqual(feedback_ai.api_key(), "")
                path.write_text("GEMINI_API_KEY=khoa-trong-file\n", encoding="utf-8")
                self.assertEqual(feedback_ai.api_key(), "khoa-trong-file")
                path.write_text("GEMINI_API_KEY=khoa-moi\n", encoding="utf-8")
                self.assertEqual(feedback_ai.api_key(), "khoa-moi")
                self.assertEqual(feedback_ai.config("GDG_GEMINI_MODEL", feedback_ai.DEFAULT_MODEL),
                                 feedback_ai.DEFAULT_MODEL)
            with patch.dict("os.environ", {"GEMINI_API_KEY": "khoa-bien-moi-truong"}):
                self.assertEqual(feedback_ai.api_key(), "khoa-bien-moi-truong")


@patch("center.feedback_ai.timezone.localdate", return_value=TODAY)
@patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"})
@override_settings(ENV_FILE=Path("khong-ton-tai.env"))  # a developer's real .env must not leak into tests
class LessonFeedbackTests(TestCase):
    def setUp(self):
        self.tutor = Person.objects.create(kind=TUTOR, name="Cô Lan", user=User.objects.create_user("tutor"))
        self.parent = Person.objects.create(kind=PARENT, name="Mẹ", user=User.objects.create_user("parent"))
        self.child = Person.objects.create(kind=STUDENT, name="Nguyễn Văn An", phone="0901234567",
                                           email="an@example.com")
        self.child.parents.add(self.parent)
        OJAccount.objects.create(student=self.child, profile_id=17, username="an")
        room = Classroom.objects.create(name="Python 1", rate=0, tutor=self.tutor)
        for offset in range(1, 5):
            old = Lesson.objects.create(classroom=room, tutor=self.tutor, date=TODAY - timedelta(days=7 * offset),
                                        start="09:00", end="10:00", rate=0)
            Attendance.objects.create(lesson=old, student=self.child,
                                      status=Attendance.ABSENT if offset == 4 else Attendance.PRESENT)
        self.lesson = Lesson.objects.create(classroom=room, tutor=self.tutor, date=TODAY, start="09:00",
                                            end="10:00", rate=0, topic="Vòng lặp")
        self.mark = Attendance.objects.create(lesson=self.lesson, student=self.child, status=Attendance.PRESENT,
                                              note="An làm bài nhanh")
        LessonContest.objects.create(lesson=self.lesson, category="classwork", contest_id=7, key="c7", name="Buổi 5",
                                     visible=True, problems=["Bài 1", "Bài 2"], synced_at=timezone.now(),
                                     scores={"17": {"total": 100, "problems": [{"attempts": 1, "points": 100},
                                                                              {"attempts": 0, "points": None}]}})
        self.url = reverse("lesson_feedback", args=[self.lesson.pk, self.child.pk])
        self.client.force_login(self.tutor.user)
        # Two problems solved in the last four weeks, one in the four weeks before; four practice days in two weeks.
        self.activity = ([(TODAY - timedelta(days=d), p, True, {"homework"}) for d, p in [(1, 1), (3, 2), (40, 3)]]
                         + [(TODAY - timedelta(days=d), 4, False, {"independent"}) for d in (5, 9)],
                         False, (3, 4))

    def evidence(self):
        with patch("center.feedback_ai.student_activity", return_value=self.activity):
            return feedback_ai.collect_evidence(self.lesson, self.child, TODAY)["criteria"]

    def test_collects_six_criteria_from_student_data(self, _today):
        LessonFeedback.objects.create(lesson=Lesson.objects.get(date=TODAY - timedelta(days=7)), student=self.child,
                                      author=self.tutor.user, achievement="Biết dùng if.", difficulty="Chưa quen for.",
                                      next_step="Làm bài 3.", published_at=timezone.now())
        criteria = self.evidence()
        self.assertEqual(list(criteria), ["homework", "practice", "progress", "attendance", "contest", "history", "class"])
        self.assertEqual((criteria["homework"]["level"], criteria["homework"]["done"]), ("ok", 3))
        self.assertEqual((criteria["practice"]["level"], criteria["practice"]["days"]), ("ok", 4))
        self.assertEqual((criteria["progress"]["level"], criteria["progress"]["solved_recent"]), ("good", 2))
        self.assertEqual((criteria["attendance"]["present"], criteria["attendance"]["total"]), (4, 5))
        self.assertEqual(criteria["attendance"]["level"], "ok")
        self.mark.status = Attendance.ABSENT
        self.mark.save()
        self.assertEqual(self.evidence()["attendance"]["level"], "weak")
        self.assertEqual((criteria["contest"]["attempted"], criteria["contest"]["level"]), (1, "ok"))
        self.assertIn("đã thử 1/2 bài (chưa thử: Bài 2)", criteria["contest"]["text"])
        self.assertIn("Chưa quen for.", criteria["history"]["text"])

    def test_missing_oj_data_is_marked_not_invented(self, _today):
        with patch("center.feedback_ai.student_activity", side_effect=OJError("down")):
            evidence = feedback_ai.collect_evidence(self.lesson, self.child, TODAY)
        self.assertTrue(evidence["partial"])
        for key in ("homework", "practice", "progress"):
            self.assertEqual(evidence["criteria"][key]["level"], "none")
        self.assertIn("chưa đầy đủ", feedback_ai.build_prompt(self.lesson, self.child, evidence))

    def test_prompt_uses_rubric_and_hides_personal_details(self, _today):
        LessonFeedback.objects.create(lesson=Lesson.objects.get(date=TODAY - timedelta(days=7)), student=self.child,
                                      author=self.tutor.user, achievement="Nguyễn Văn An tiến bộ, An rất chăm.",
                                      difficulty="Gọi 0901234567 hoặc an@example.com", next_step="Làm bài an toàn.",
                                      published_at=timezone.now())
        with patch("center.feedback_ai.student_activity", return_value=self.activity):
            prompt = feedback_ai.build_prompt(self.lesson, self.child,
                                              feedback_ai.collect_evidence(self.lesson, self.child, TODAY))
        for secret in ("Nguyễn", "An ", "0901234567", "an@example.com"):
            self.assertNotIn(secret, prompt)
        self.assertIn("an toàn", prompt)
        self.assertIn("Hướng dẫn của trung tâm: Con luyện 2 đến 4 ngày", prompt)

    @patch("center.feedback_ai.urlopen")
    def test_tutor_generates_edits_and_publishes(self, urlopen, _today):
        urlopen.return_value = gemini_reply(DRAFT)
        with patch("center.feedback_ai.student_activity", return_value=self.activity):
            page = self.client.get(self.url)
            self.assertContains(page, "Tần suất luyện tập")
            response = self.client.post(self.url, {"action": "generate"})
        self.assertContains(response, "Con tự viết được vòng lặp.")
        self.assertFalse(LessonFeedback.objects.exists())
        request = urlopen.call_args[0][0]
        self.assertEqual(request.get_header("X-goog-api-key"), "test-key")
        self.assertIn(f"{feedback_ai.DEFAULT_MODEL}:generateContent", request.full_url)
        config = json.loads(request.data)["generationConfig"]
        self.assertEqual((config["maxOutputTokens"], config["thinkingConfig"]), (4096, {"thinkingLevel": "low"}))
        self.assertNotIn("Nguyễn Văn An", request.data.decode())

        parent_home = reverse("home")
        fields = {k: DRAFT[k] for k in ("achievement", "difficulty", "next_step")}
        with patch("center.feedback_ai.student_activity", return_value=self.activity):
            self.client.post(self.url, {**fields, "tutor_note": "Đã sửa.", "ai_used": "1", "action": "save"})
            record = LessonFeedback.objects.get()
            self.assertIsNone(record.published_at)
            self.assertTrue(record.ai_used)
            self.client.force_login(self.parent.user)
            self.assertNotContains(self.client.get(parent_home), "Con tự viết được vòng lặp.")
            self.client.force_login(self.tutor.user)
            self.assertContains(self.client.post(self.url, {**fields, "difficulty": "", "action": "publish"}),
                                "Hãy điền đủ ba dòng", status_code=400)
            self.client.post(self.url, {**fields, "tutor_note": "Đã sửa.", "action": "publish"})
        record.refresh_from_db()
        self.assertIsNotNone(record.published_at)
        self.assertEqual(record.evidence["criteria"]["practice"]["days"], 4)
        self.assertContains(self.client.get(reverse("rollcall", args=[self.lesson.pk])), "Đã gửi nhận xét")
        self.client.force_login(self.parent.user)
        home = self.client.get(parent_home)
        self.assertContains(home, "Sau buổi 10/12/2026 · Python 1")
        self.assertContains(home, "Con tự viết được vòng lặp.")

    @patch("center.feedback_ai.urlopen")
    def test_gemini_failures_keep_typed_text_and_save_nothing(self, urlopen, _today):
        typed = {"achievement": "Bản gia sư đang gõ", "action": "generate"}
        # The body Google sends for a mistyped key (seen with a real call on 11/12/2026).
        invalid_key = json.dumps({"error": {"code": 400, "message": "API key not valid. Please pass a valid API key.",
                                            "status": "INVALID_ARGUMENT",
                                            "details": [{"reason": "API_KEY_INVALID", "domain": "googleapis.com"}]}})
        unsupported = json.dumps({"error": {"code": 400, "status": "INVALID_ARGUMENT",
                                            "message": "Thinking level MINIMAL is not supported for this model."}})
        # The body Google sends once the free daily quota of a model is used up (seen 11/12/2026).
        quota = lambda quota_id: json.dumps({"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "details": [
            {"@type": "type.googleapis.com/google.rpc.QuotaFailure",
             "violations": [{"quotaId": quota_id, "quotaValue": "20"}]}]}})
        daily_quota = quota("GenerateRequestsPerDayPerProjectPerModel-FreeTier")
        minute_quota = quota("GenerateRequestsPerMinutePerProjectPerModel-FreeTier")
        cut_off = io.BytesIO(json.dumps({"candidates": [{"finishReason": "MAX_TOKENS",
                                                         "content": {"parts": [{"text": '{"achievement":"Con'}]}}]}).encode())
        cases = [HTTPError("u", 400, "x", {}, io.BytesIO(invalid_key.encode())), HTTPError("u", 404, "x", {}, None),
                 HTTPError("u", 403, "x", {}, None), HTTPError("u", 429, "x", {}, None),
                 HTTPError("u", 400, "x", {}, io.BytesIO(b"<html>")),
                 HTTPError("u", 400, "x", {}, io.BytesIO(unsupported.encode())), OSError("offline"),
                 TimeoutError("The read operation timed out"), URLError(TimeoutError("timed out")), cut_off,
                 gemini_reply({"achievement": "thiếu trường"}),
                 HTTPError("u", 429, "x", {}, io.BytesIO(daily_quota.encode())),
                 HTTPError("u", 429, "x", {}, io.BytesIO(minute_quota.encode()))]
        messages = ["Khóa Gemini không hợp lệ", f"Không tìm thấy mô hình {feedback_ai.DEFAULT_MODEL}", "chưa được phép",
                    "hết hạn mức", "Gemini từ chối yêu cầu",
                    "Google báo: Thinking level MINIMAL is not supported for this model.", "Chưa kết nối được Gemini",
                    "Gemini trả lời quá lâu", "Gemini trả lời quá lâu", "Gemini dừng trước khi viết xong",
                    "Gemini trả về nội dung không hợp lệ", "tối đa 20 lượt mỗi ngày", "quá dày trong một phút"]
        self.assertEqual(len(cases), len(messages))
        for failure, message in zip(cases, messages):
            if isinstance(failure, Exception):
                urlopen.side_effect, urlopen.return_value = failure, None
            else:
                urlopen.side_effect, urlopen.return_value = None, failure
            with patch("center.feedback_ai.student_activity", return_value=self.activity):
                response = self.client.post(self.url, typed)
            self.assertContains(response, message)
            self.assertContains(response, "Bản gia sư đang gõ")
        self.assertFalse(LessonFeedback.objects.exists())

    def test_missing_key_disables_generation_until_env_file_has_one(self, _today):
        with patch.dict("os.environ", {"GEMINI_API_KEY": ""}), \
                patch("center.feedback_ai.student_activity", return_value=self.activity), \
                TemporaryDirectory() as folder, override_settings(ENV_FILE=Path(folder) / ".env"):
            self.assertContains(self.client.get(self.url), "Chưa cấu hình khóa Gemini")
            self.assertContains(self.client.post(self.url, {"action": "generate"}), "Chưa cấu hình khóa Gemini")
            (Path(folder) / ".env").write_text("GEMINI_API_KEY=khoa-trong-file\n", encoding="utf-8")
            self.assertNotContains(self.client.get(self.url), "Chưa cấu hình khóa Gemini")

    def test_access_is_limited_to_assigned_staff_and_marked_lessons(self, _today):
        other = Person.objects.create(kind=TUTOR, name="Thầy Minh", user=User.objects.create_user("other"))
        with patch("center.feedback_ai.student_activity", return_value=self.activity):
            self.client.force_login(other.user)
            self.assertEqual(self.client.get(self.url).status_code, 404)
            self.client.force_login(self.parent.user)
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.client.force_login(self.tutor.user)
            self.mark.status = Attendance.PENDING
            self.mark.save()
            self.assertEqual(self.client.get(self.url).status_code, 403)
