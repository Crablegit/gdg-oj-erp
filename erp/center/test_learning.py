from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .learning import TAGS, attempts, assess, candidates, select
from .models import Classroom, Person, LearningTopic, TopicReview, OJAccount, TUTOR, STUDENT, PARENT


class LearningTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.teacher = Person.objects.create(name="Gia sư", kind=TUTOR, user=User.objects.create_user("tutor"))
        self.room = Classroom.objects.create(name="Lớp", tutor=self.teacher, rate=0)
        self.student = Person.objects.create(name="An", kind=STUDENT)
        self.parent = Person.objects.create(name="Mẹ", kind=PARENT, user=User.objects.create_user("me"))
        self.student.parents.add(self.parent)
        self.room.enrollments.create(student=self.student, joined_on=self.today)
        self.url = reverse("curriculum", args=[self.room.pk])
        self.report = reverse("practice_report", args=[self.student.pk])
        self.client.force_login(self.teacher.user)
        self.topic = LearningTopic.objects.create(classroom=self.room, code="A01", taught=True)
        self.rows = [dict(pk=i, tags=["A01"], points=1500, solved=True, wrong=0, help="solo",
                          day=self.today-timedelta(days=i)) for i in range(6)]

    def test_publication_access_and_audit(self):
        self.assertEqual(len(TAGS), 44)
        self.assertContains(self.client.get(self.url), "Chương trình của lớp")
        self.assertContains(self.client.get(self.url, {"student": self.student.pk}), "Lưu đánh giá")
        form = dict(student=self.student.pk, code="A01", mark="80", override="solid")
        self.assertContains(self.client.post(self.url, form), "hãy nhập lý do")
        self.assertFalse(TopicReview.objects.exists())
        self.assertEqual(self.client.post(self.url, dict(form, reason="Đã tự làm lại")).status_code, 302)
        self.client.force_login(self.parent.user)
        self.assertEqual(self.client.post(self.url, form).status_code, 403)
        self.assertNotContains(self.client.get(self.report), "Đã tự làm lại")
        self.client.force_login(self.teacher.user)
        self.client.post(self.url, dict(code="A01", target="1500", position="2", taught="on", published="on"))
        self.client.force_login(self.parent.user)
        response = self.client.get(self.report)
        self.assertContains(response, "Đã tự làm lại")
        self.assertNotContains(response, "Con luyện bài thế nào?")
        self.assertContains(response, "Đã vững")
        self.client.force_login(self.teacher.user)
        self.client.post(self.url, dict(form, override=""))
        self.assertEqual(TopicReview.objects.count(), 2)
        self.assertContains(self.client.get(self.url, {"student": self.student.pk}), "Đã tự làm lại")
        other = Person.objects.create(name="Khác", kind=TUTOR, user=User.objects.create_user("other"))
        self.assertEqual(self.client.post(self.url, dict(form, student=other.pk)).status_code, 404)
        self.client.force_login(other.user)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_thresholds_and_support(self):
        def result(rows):
            return assess(self.topic, rows, None, self.today)["auto"]
        self.assertEqual(result(self.rows[:4]), "unknown")
        self.assertEqual(result(self.rows), "master")
        self.assertEqual(result([dict(i, points=800) for i in self.rows]), "growing")
        self.assertNotEqual(result([dict(i, help="solution") for i in self.rows]), "master")
        self.topic.target = 1500
        self.assertEqual(result(self.rows), "solid")
        self.topic.taught = False
        self.assertEqual(result(self.rows), "new")

    @patch("center.practice.read_object")
    def test_live_report_and_rejudge(self, read):
        self.topic.published = True
        self.topic.save()
        OJAccount.objects.create(student=self.student, username="demo", profile_id=20)
        self.client.force_login(self.parent.user)
        rows = [[i+1, timezone.now().isoformat(), i, None, True] for i in range(6)]
        read.return_value = dict(profile=20, more=False, rows=rows, members={},
            learning={str(i):dict(points=1500, tags=["A01"], help="solo") for i in range(6)})
        with patch("center.feedback_ai.api_key", return_value=""):
            self.assertContains(self.client.get(self.report), "Thành thạo")
            for row in rows:
                row[-1] = False
            self.assertContains(self.client.get(self.report), "Cần hỗ trợ")

    def test_switch_requires_mature_evidence(self):
        stamp = (timezone.now()-timedelta(days=9)).isoformat()
        meta = {str(i):dict(points=1500, opened=stamp, switched=stamp, destination=10, seconds=140,
                            returned=i>=3) for i in range(5)}
        meta["10"] = dict(points=800)
        self.assertIn("switch", candidates(({}, {}), meta, self.today, 1200))
        meta["0"]["returned"] = True
        self.assertNotIn("switch", candidates(({}, {}), meta, self.today, 1200))
        meta["0"].update(returned=False, switched=timezone.now().isoformat())
        self.assertNotIn("switch", candidates(({}, {}), meta, self.today, 1200))

    def test_comparison_same_difficulty_only(self):
        now = timezone.localtime()
        events = {i:(i, now-timedelta(days=i), i, None, True) for i in range(6)}
        events.update({i+10:(i+10, now-timedelta(days=30), i+10, None, False) for i in range(6)})
        meta = {str(i):{"points": 1200} for i in events}
        groups = attempts(dict(events=events, meta=meta), self.today)
        self.assertIn("progress", candidates(groups, meta, self.today, 1200))
        for r in groups[1].values():
            r["points"] = 1500
        self.assertNotIn("progress", candidates(groups, meta, self.today, 1200))

    @patch("center.feedback_ai.api_key", return_value="mock")
    @patch("center.feedback_ai.ask_gemini")
    def test_agent_cannot_invent_text_and_cache_is_stable(self, ask, key):
        choices = {k:[k, "số liệu"] for k in ["switch", "persist", "more", "good"]}
        ask.return_value = ["made-up", "good", "more"]
        expected = list(choices.values())[:3]
        self.assertEqual(select(choices), expected)
        self.assertEqual(select(choices), expected)
        ask.assert_called_once()
        choices["more"][1] = "mới"
        ask.return_value = ["good", "more", "switch"]
        self.assertEqual(select(choices)[0], choices["good"])

    def test_time_is_optional_and_only_counts_valid_measurements(self):
        rows = [dict(r, seconds=7200, timed=False) for r in self.rows]
        score = lambda: assess(self.topic, rows, None, self.today)["score"]
        self.assertEqual(score(), 100)
        for row in rows[:2]:
            row["timed"] = True
        self.assertEqual(score(), 100)
        rows[2]["timed"] = True
        self.assertLess(score(), 100)
        rows[2]["help"] = ""
        self.assertEqual(score(), 100)

    def test_same_problem_counts_once_and_recent_result_takes_priority(self):
        now = timezone.localtime()
        data = dict(meta={"1":dict(points=1500, tags=["A01"])}, events={
            1:(1, now-timedelta(days=32), 1, None, True),
            2:(2, now-timedelta(days=3), 1, None, False),
            3:(3, now, 1, None, False)})
        recent, prior = attempts(data, self.today)
        result = assess(self.topic, {**prior, **recent}.values(), None, self.today)
        self.assertEqual((result["count"], result["solved"]), (1, 0))
        self.assertEqual(recent[1]["wrong"], 2)

    def test_grouped_curriculum_covers_catalog_and_hides_drafts(self):
        from .learning import TOPIC_GROUPS
        codes = [code for group in TOPIC_GROUPS.values() for code in group.split()]
        self.assertCountEqual(codes, list(TAGS))
        self.client.force_login(self.parent.user)
        self.topic.published = True
        self.topic.save()
        page = self.client.get(self.report)
        self.assertContains(page, 'class="topic-group" open')
        self.assertNotContains(page, "Số học")
        LearningTopic.objects.bulk_create([
            LearningTopic(classroom=self.room, code=code, published=True,
                          position=0 if code == "B05" else 2) for code in codes if code != "A01"
        ])
        page = self.client.get(self.report)
        self.assertContains(page, 'class="topic-group"', count=8)
        self.assertContains(page, 'class="topic-item"', count=44)
        self.assertNotContains(page, 'class="topic-group" open')
        first = page.context["mastery"][0]["columns"][0][0]
        self.assertEqual(first["name"], "Số học")
        self.assertEqual(first["items"][0]["title"], "Sàng Eratosthenes")
