from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from .leaderboard import rank_rows, score_practice
from .models import (Attendance, Classroom, Enrollment, Leaderboard, Lesson, LessonContest, OJAccount, PARENT, Person,
                     STUDENT, TUTOR)


def at(day, hour, minute=0):
    return timezone.make_aware(datetime(2026, 12, day, hour, minute))


BEGIN, FINISH = at(7, 0), at(14, 0)  # the week of Monday 7/12/2026


class ScoringTests(SimpleTestCase):
    problems = {1: (800.0, "A"), 2: (2000.0, "F"), 3: (1000.0, "C")}

    def test_first_solve_in_period_with_rating_level_wrong_answers_homework_and_level_up(self):
        events = [
            (1, at(1, 9), 1, None, True, "AC"),     # solved before the week: not counted, but sets the bar at 800
            (2, at(8, 9), 3, None, False, "WA"),
            (3, at(8, 9, 5), 3, None, False, "CE"),  # compile errors are not wrong answers
            (4, at(8, 9, 10), 3, None, True, "AC"),
            *[(5 + n, at(9, 8, n), 2, None, False, "TLE") for n in range(6)],
            (11, at(9, 12), 2, None, True, "AC"),
            (12, at(9, 13), 1, None, True, "AC"),    # solved again: ignored
            (13, at(9, 14), 3, None, False, "WA"),   # wrong after the first AC: ignored
        ]
        homework = {3: [(at(7, 10), at(14, 9))], 2: [(at(7, 10), at(14, 9))]}
        score = score_practice(events, self.problems, BEGIN, FINISH, homework)
        # Problem 3: 10 × 1.0 × 1.2 × (1 − 0.1) = 10.8; problem 2: 10 × 2.0 × 1.5 × max(0.5, 0.4) = 15.
        self.assertAlmostEqual(score["problems"], 25.8)
        self.assertEqual((score["solved"], score["wrong"]), (2, 7))
        # Problem 3 within 48 hours (+50%), problem 2 after 48 hours but before the next lesson (+30%).
        self.assertAlmostEqual(score["homework"], 10.8 * 0.5 + 15 * 0.3)
        self.assertEqual((score["homework_fast"], score["homework_on_time"]), (1, 1))
        self.assertEqual((score["level_up"], score["level_ups"]), (10, 2))
        self.assertEqual((score["days"], score["practice"]), (2, 4))

    def test_late_homework_and_solves_before_the_assignment_get_no_bonus(self):
        events = [(1, at(8, 9), 1, None, True, "AC"), (2, at(13, 20), 3, None, True, "AC")]
        homework = {1: [(at(8, 10), at(10, 9))], 3: [(at(7, 10), at(10, 9))]}
        score = score_practice(events, self.problems, BEGIN, FINISH, homework)
        self.assertEqual(score["homework"], 0)
        self.assertEqual((score["homework_fast"], score["homework_on_time"]), (0, 0))
        self.assertEqual(score["level_ups"], 1)  # the first solve ever is not a level-up; 1000 > 800 is

    def test_practice_days_are_capped_per_week(self):
        events = [(n, at(7 + n, 9), 9, None, False, "WA") for n in range(7)]
        score = score_practice(events, self.problems, BEGIN, FINISH, {})
        self.assertEqual((score["days"], score["practice"]), (5, 10))
        self.assertEqual(score["problems"], 0)

    def test_ties_share_a_rank(self):
        rows = [{"student": SimpleNamespace(name=name, pk=pk), "total": total}
                for pk, name, total in [(1, "An", 10), (2, "Bình", 30), (3, "Chi", 30), (4, "Dũng", 5)]]
        self.assertEqual([(row["student"].name, row["rank"]) for row in rank_rows(rows)],
                         [("Bình", 1), ("Chi", 1), ("An", 3), ("Dũng", 4)])


def feed(path, classroom=None):
    """The OJ activity API for profile 17, with the leaderboard's detail fields."""
    assert "detail=1" in path
    if "/classes/0/" in path:
        rows = [[1, "2026-12-08T02:00:00+00:00", 3, None, False], [2, "2026-12-08T02:10:00+00:00", 3, None, True]]
        return {"profile": 17, "members": {}, "more": False, "rows": rows, "results": ["WA", "AC"],
                "problems": {"3": [1000, "C"]}}
    rows = [[3, "2026-12-08T03:00:00+00:00", 2, 8, True]]
    return {"profile": 17, "members": {"8": [2]}, "more": False, "rows": rows, "results": ["AC"],
            "problems": {"2": [800, "A"]}}


class LeaderboardViewTests(TestCase):
    def setUp(self):
        cache.clear()
        tutor = Person.objects.create(kind=TUTOR, name="Gia sư", user=User.objects.create_user("tutor"))
        self.room = Classroom.objects.create(name="Python 1", rate=0, tutor=tutor)
        self.an = Person.objects.create(kind=STUDENT, name="An")
        self.binh = Person.objects.create(kind=STUDENT, name="Bình")
        for student in (self.an, self.binh):
            Enrollment.objects.create(classroom=self.room, student=student, joined_on=date(2026, 12, 1))
        OJAccount.objects.create(student=self.an, profile_id=17, username="an")
        self.parent = Person.objects.create(kind=PARENT, name="Mẹ An", user=User.objects.create_user("parent"))
        self.an.parents.add(self.parent)
        lesson = Lesson.objects.create(classroom=self.room, tutor=tutor, date=date(2026, 12, 7),
                                       start="09:00", end="10:00", rate=0)
        Attendance.objects.create(lesson=lesson, student=self.an, status=Attendance.PRESENT)
        Attendance.objects.create(lesson=lesson, student=self.binh, status=Attendance.ABSENT)
        LessonContest.objects.create(lesson=lesson, category="homework", contest_id=8, key="btvn", visible=True,
                                     synced_at=timezone.now())
        LessonContest.objects.create(lesson=lesson, category="classwork", contest_id=7, key="lop", visible=True,
                                     scores={"17": {"total": 50, "problems": []}}, synced_at=timezone.now())
        self.admin = User.objects.create_superuser("admin")
        self.url = reverse("class_leaderboard", args=[self.room.pk])
        self.week = {"period": "week", "day": "2026-12-09"}

    @patch("center.leaderboard.timezone.localdate", return_value=date(2026, 12, 10))
    @patch("center.practice.read_object", side_effect=feed)
    def test_tutor_sees_breakdown_and_class_ranking(self, read, today):
        self.client.force_login(User.objects.get(username="tutor"))
        response = self.client.get(self.url, self.week)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["detailed"])
        top, second = response.context["rows"]
        self.assertEqual((top["student"], top["rank"]), (self.an, 1))
        b = top["breakdown"]
        # Problem 3: 10 × 1.0 × 1.2 × 0.9 = 10.8. Homework problem 2 at 10:00 on 8/12, within 48 hours: 8 + 4.
        self.assertEqual((b["problems"], b["homework"], b["solved"], b["wrong"]), (18.8, 4.0, 2, 1))
        # One lesson present, one practice day, the class contest best score, 1000 > 800 is not a level-up
        # because problem 3 was solved first.
        self.assertEqual((b["attendance"], b["practice"], b["contest"], b["level_up"]), (3, 2, 20.0, 0))
        self.assertEqual(top["total"], 47.8)
        self.assertEqual((second["student"], second["total"], second["breakdown"]["note"]),
                         (self.binh, 0, "Chưa ghép tài khoản OJ"))
        self.assertContains(response, "Tạm tính")
        # A second visit within two minutes uses the cache.
        calls = read.call_count
        self.client.get(self.url, self.week)
        self.assertEqual(read.call_count, calls)

    @patch("center.leaderboard.timezone.localdate", return_value=date(2026, 12, 10))
    @patch("center.practice.read_object", side_effect=feed)
    def test_parent_sees_class_ranking_without_details_and_cannot_change_it(self, read, today):
        self.client.force_login(self.parent.user)
        response = self.client.get(self.url, self.week)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["detailed"])
        self.assertEqual([row["mine"] for row in response.context["rows"]], [True, False])
        self.assertContains(response, "Bình")
        self.assertEqual(self.client.post(self.url + "?period=week&day=2026-12-09", {"action": "finalize"}).status_code, 403)

    def test_outsiders_and_bad_parameters_get_not_found(self):
        stranger = Person.objects.create(kind=PARENT, name="Người lạ", user=User.objects.create_user("stranger"))
        self.client.force_login(stranger.user)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.url, {"period": "year"}).status_code, 404)
        self.assertEqual(self.client.get(self.url, {"day": "13/12/2026"}).status_code, 404)

    @patch("center.practice.read_object", side_effect=feed)
    def test_admin_finalizes_a_finished_period_rewards_top_three_and_reopens(self, read):
        self.client.force_login(self.admin)
        post = self.url + "?period=week&day=2026-12-09"
        with patch("center.leaderboard.timezone.localdate", return_value=date(2026, 12, 10)):
            self.client.post(post, {"action": "finalize"})
        self.assertFalse(Leaderboard.objects.exists())  # the week is not over yet

        with patch("center.leaderboard.timezone.localdate", return_value=date(2026, 12, 15)):
            response = self.client.post(post, {"action": "finalize"})
            self.assertRedirects(response, self.url + "?period=week&day=2026-12-07", fetch_redirect_response=False)
            board = Leaderboard.objects.get()
            self.assertEqual(board.start, date(2026, 12, 7))
            self.assertEqual([(e.student, e.rank, e.total) for e in board.entries.all()],
                             [(self.an, 1, 47.8), (self.binh, 2, 0)])
            read.reset_mock()
            response = self.client.get(self.url, self.week)
            read.assert_not_called()  # a finalized board is read from the database
            self.assertContains(response, "Đã chốt")

            entry = board.entries.get(student=self.an)
            self.client.post(post, {"action": "reward", "entry": entry.pk})
            entry.refresh_from_db()
            self.assertIsNotNone(entry.rewarded_at)
            self.client.post(post, {"action": "reward", "entry": entry.pk})
            entry.refresh_from_db()
            self.assertIsNone(entry.rewarded_at)

            self.client.post(post, {"action": "reopen"})
            self.assertFalse(Leaderboard.objects.exists())

    @patch("center.leaderboard.timezone.localdate", return_value=date(2026, 12, 10))
    @patch("center.practice.read_object")
    def test_invalid_detail_fields_mark_the_student_instead_of_failing(self, read, today):
        def broken(path, classroom=None):
            data = feed(path, classroom)
            data["results"] = data["results"][:-1]
            return data
        read.side_effect = broken
        self.client.force_login(self.admin)
        top = self.client.get(self.url, self.week).context["rows"]
        an = next(row for row in top if row["student"] == self.an)
        self.assertEqual(an["breakdown"]["note"], "Chưa đọc được bài làm từ OJ")
        self.assertEqual(an["total"], 3 + 20.0)  # attendance and class contest still count
