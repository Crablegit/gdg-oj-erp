import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .exams import EXAMS, FeedbackError, draft_text, estimate, suggest_parts
from .models import (
    PARENT,
    STUDENT,
    TUTOR,
    Classroom,
    ExamBlueprint,
    ExamGoal,
    ExamReport,
    OJAccount,
    Person,
)


class ExamTests(TestCase):
    def setUp(self):
        self.t = Person.objects.create(name="Teacher", kind=TUTOR, user=User.objects.create_user("t"))
        self.admin = User.objects.create_superuser("root")
        self.room = Classroom.objects.create(name="Lớp thử", tutor=self.t, rate=0)
        self.s = Person.objects.create(name="Bí mật", kind=STUDENT, user=User.objects.create_user("s"))
        self.p = Person.objects.create(name="Parent", kind=PARENT, user=User.objects.create_user("p"))
        self.s.parents.add(self.p)
        self.room.enrollments.create(student=self.s, joined_on=timezone.localdate())
        self.url = reverse("exam_targets", args=[self.room.pk, self.s.pk])
        self.lib = reverse("exam_library")
        self.report = reverse("practice_report", args=[self.s.pk])
        self.client.force_login(self.t.user)
        self.parts = [
            {"name": "Bài 1", "tags": ["A01"], "points": 6, "difficulty": 1000},
            {"name": "Bài 2", "tags": ["B01"], "points": 3, "difficulty": 1200},
            {"name": "Bài 3", "tags": [], "points": 1, "difficulty": 1500},
        ]
        self.data = {
            "action": "save",
            "exam": EXAMS[0],
            "province": "Hà Nội",
            "title": "Trường mẫu",
            "year": "2026",
            "route": "Thi Tin",
            "source": "https://example.org/1",
            "total": "10",
            "weight": "2",
            "cutoff": "35",
            "benchmark": "https://example.org/2",
            "rules": "Mốc mẫu 2026",
            "confirm": "on",
            "parts": json.dumps(self.parts),
        }

    def create(self):
        self.assertEqual(self.client.post(self.url, self.data).status_code, 302)
        self.v = ExamBlueprint.objects.latest("pk")
        self.client.post(self.url, {"action": "assign", "version": self.v.pk})
        self.g = ExamGoal.objects.latest("pk")

    def test_library_and_permissions(self):
        self.assertContains(
            self.client.get(self.url, {"province": "Hà Nội", "record": "D0001"}), "Phân bổ điểm"
        )
        self.assertEqual(self.client.get(self.lib).status_code, 403)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(self.lib), "Kho đề mục tiêu")
        self.client.post(self.lib, self.data)
        v = ExamBlueprint.objects.get()
        self.assertIsNone(v.classroom)
        self.client.force_login(self.p.user)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        self.client.force_login(self.s.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_login(self.t.user)
        self.assertEqual(self.client.post(self.url, {"action": "retire", "version": v.pk}).status_code, 403)
        t2 = Person.objects.create(name="T2", kind=TUTOR, user=User.objects.create_user("t2"))
        self.client.force_login(t2.user)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.client.force_login(self.admin)
        self.client.post(self.lib, {"action": "retire", "version": v.pk})
        self.assertFalse(ExamBlueprint.objects.get().active)

    def test_reject_invalid_spec(self):
        for change in [
            {"total": 9},
            {"confirm": ""},
            {"source": "javascript:bad"},
            {"benchmark": ""},
            {"exam": EXAMS[1]},
            {"parts": "null"},
            {"parts": '[{"tags":["Z01"]}]'},
        ]:
            self.assertEqual(self.client.post(self.url, {**self.data, **change}).status_code, 200)
        self.assertFalse(ExamBlueprint.objects.exists())

    def test_review_and_months(self):
        self.create()
        self.client.post(self.url, {"action": "assign", "version": self.v.pk})
        self.assertEqual(ExamGoal.objects.count(), 1)
        self.client.post(self.url, {"action": "ai", "goal": self.g.pk})
        r = ExamReport.objects.get()
        self.assertIsNone(r.evidence["ready"])
        self.assertContains(self.client.get(self.url), "Chưa liên kết")
        self.client.force_login(self.p.user)
        self.assertNotContains(self.client.get(self.report), "Trường mẫu")
        self.client.force_login(self.t.user)
        post = {"action": "publish", "goal": self.g.pk, "report": r.pk, "feedback": "Đã xem"}
        self.client.post(self.url, post)
        self.assertFalse(ExamReport.objects.get().current)
        self.client.post(self.url, dict(post, approve="on"))
        self.assertEqual(self.client.post(self.url, dict(post, approve="on")).status_code, 404)
        self.client.post(self.url, {"action": "draft", "goal": self.g.pk})
        self.client.post(
            self.url, dict(post, approve="on", feedback="Mới nhất", report=ExamReport.objects.latest("pk").pk)
        )
        self.assertEqual(ExamReport.objects.filter(current=True).count(), 1)
        self.client.force_login(self.p.user)
        self.assertContains(self.client.get(self.report), "Mới nhất")
        self.client.force_login(self.t.user)
        self.client.post(self.url, {"action": "archive", "goal": self.g.pk})
        self.client.force_login(self.p.user)
        self.assertNotContains(self.client.get(self.report), "Trường mẫu")

    @patch("center.exams.ask_gemini")
    @patch("center.practice.read_object")
    def test_real_oj_contract(self, read, ask):
        self.create()
        OJAccount.objects.create(student=self.s, username="private-user", profile_id=16)
        read.return_value = {
            "profile": 16,
            "members": {},
            "more": False,
            "rows": [[i + 1, timezone.now().isoformat(), i, None, i < 6] for i in range(12)],
            "learning": {
                str(i): {"points": 1200, "tags": ["A01" if i < 6 else "B01"], "help": "solo"}
                for i in range(12)
            },
        }
        self.assertIsNone(estimate(self.g)["gap"])
        ask.return_value = {"current": "Vững", "limits": "Cần luyện", "plan": "Ôn lại"}
        self.client.post(self.url, {"action": "ai", "goal": self.g.pk, "other": "19"})
        report = ExamReport.objects.get()
        self.assertTrue(report.ai_used)
        e = report.evidence
        self.assertEqual(
            (e["ready"], e["gap"], e["combined"], e["unknown"], e["coverage"]), (6, 4, 31, 1, 33)
        )
        self.assertEqual([p["status"] for p in e["parts"]], ["ready", "practice", "unknown"])
        for word in ["private-user", "Bí mật", "Trường mẫu", "Bài 1"]:
            self.assertNotIn(word, ask.call_args.args[0])
        ask.return_value["current"] = "Con chắc chắn đỗ 99%"
        with self.assertRaises(FeedbackError):
            draft_text(e)
        ask.side_effect = FeedbackError("Mất kết nối")
        self.client.post(self.url, {"action": "ai", "goal": self.g.pk})
        self.assertFalse(ExamReport.objects.latest("pk").ai_used)
        self.assertContains(self.client.get(self.url), "Mất kết nối")

    @patch("center.exams.ask_gemini")
    def test_extract_and_hsg(self, ask):
        ask.return_value = {"parts": [{"name": "A", "tags": ["A01", "Q88"], "difficulty": 1170, "points": 5}]}
        row = suggest_parts("Đề")[0]
        self.assertEqual((row["tags"], row["difficulty"]), (["A01"], ""))
        for exam in EXAMS[1:]:
            self.data.update(exam=exam, weight=1, cutoff=8)
            self.create()
            self.client.post(self.url, {"action": "draft", "goal": self.g.pk, "other": 10})
            self.assertIsNone(ExamGoal.objects.get(pk=self.g.pk).other)
            self.assertEqual(ExamReport.objects.latest("pk").evidence["required"], 8)
        self.client.post(self.url, {"action": "primary", "goal": self.g.pk})
        self.assertEqual(ExamGoal.objects.get(primary=True), self.g)

    @patch("center.exam_views.ask_gemini")
    def test_public_search_only(self, ask):
        ask.return_value = {
            "summary": "Nguồn chưa duyệt",
            "sources": {"https://example.org": "Ví dụ"},
            "suggestions": "<p>Gợi ý</p>",
        }
        data = {"action": "search", "kind": EXAMS[0], "place": "Hà Nội", "school": "T02", "year": 2026}
        self.assertContains(self.client.post(self.url, data), "Nguồn chưa duyệt")
        self.assertNotIn(self.s.name, ask.call_args.args[0])
        self.assertTrue(ask.call_args.kwargs["search"])
        self.assertEqual(self.client.post(self.url, dict(data, place="Bí mật")).status_code, 404)
        self.assertFalse(ExamBlueprint.objects.exists())
        self.client.force_login(self.p.user)
        self.assertEqual(self.client.post(self.url, data).status_code, 403)

    @patch("center.exams.evidence_for")
    def test_monthly_and_partial_permission(self, read):
        read.return_value = ([], "Thiếu quyền đọc")
        self.create()
        self.client.post(self.url, {"action": "draft", "goal": self.g.pk})
        report = self.g.reports.get()
        self.assertEqual(report.evidence["unknown"], 10)
        self.assertIsNone(report.evidence["combined"])
        previous = timezone.localdate().replace(day=1) - timedelta(days=1)
        report.evidence["as_of"] = previous.isoformat()
        report.save()
        data = {
            "action": "publish",
            "goal": self.g.pk,
            "report": report.pk,
            "approve": "yes",
            "feedback": "Ghi nhận",
        }
        self.client.post(self.url, data)
        self.client.post(self.url, {"action": "draft", "goal": self.g.pk})
        self.client.post(self.url, dict(data, report=self.g.reports.latest("pk").pk))
        self.assertEqual(self.g.reports.filter(current=True).count(), 2)
        self.client.force_login(self.p.user)
        self.assertContains(self.client.get(self.report), previous.strftime("%m/%Y"))

    def test_math_route(self):
        self.client.post(self.url, dict(self.data, route="Thi Toán"))
        self.client.post(self.url, dict(self.data, province="Lai Châu"))
        self.assertFalse(ExamBlueprint.objects.exists())

    @patch("center.exams.ask_gemini")
    def test_draft_rejects_false_data_gap(self, ask):
        self.create()
        snapshot = estimate(self.g)
        snapshot.update(ready=5, unknown=0)
        ask.return_value = {"current": "Tốt", "limits": "Con thiếu dữ liệu", "plan": "Luyện bài"}
        with self.assertRaises(FeedbackError):
            draft_text(snapshot)

    @patch("center.feedback_ai.api_key", return_value="fake")
    @patch("center.feedback_ai.urlopen")
    def test_search_sources_must_come_from_metadata(self, send, _):
        from io import BytesIO

        from .feedback_ai import ask_gemini

        result = {
            "content": {"parts": [{"text": "Tóm tắt"}]},
            "groundingMetadata": {
                "groundingChunks": [
                    {"web": {"uri": "https://example.org", "title": "Nguồn"}},
                    {"web": {"uri": "javascript:bad"}},
                ]
            },
        }
        send.return_value = BytesIO(json.dumps({"candidates": [result]}).encode())
        web = ask_gemini("Tìm đề", search=True)
        self.assertEqual(web["sources"], {"https://example.org": "Nguồn"})
        self.assertEqual(json.loads(send.call_args.args[0].data)["tools"], [{"google_search": {}}])
        result.pop("groundingMetadata")
        send.return_value = BytesIO(json.dumps({"candidates": [result]}).encode())
        with self.assertRaises(FeedbackError):
            ask_gemini("Tìm đề", search=True)
