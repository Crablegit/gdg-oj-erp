"""Bảng xếp hạng điểm tuần và tháng của từng lớp.

Điểm của học sinh trong một kỳ cộng từ sáu phần: bài làm được trên OJ (theo rating, mức nhận thức và số lần nộp
sai), thưởng làm bài tập về nhà sớm, chuyên cần, luyện đều, contest trên lớp và vượt mức. Kỳ đang chạy được
tính lại khi mở trang; khi kỳ đã hết, quản trị viên chốt kỳ để lưu thứ hạng và ghi nhận phần thưởng cho top 3.
"""
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from django.contrib import messages
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache

from .access import allow, classes_for, role, students_for
from .models import (Attendance, Enrollment, Leaderboard, LEADERBOARD_PERIODS, LessonContest, Person, PARENT, STUDENT,
                     TUTOR, period_bounds, period_label)
from .oj import OJError
from .practice import activity_pages

# --- Scoring rules: shown on the page, so keep the text in RULES in step with the numbers. ---
BASE = 10                     # a 1000-point problem at level A, solved at the first try
LEVEL_FACTOR = {"A": 1.0, "B": 1.1, "C": 1.2, "D": 1.3, "E": 1.4, "F": 1.5}
WRONG_PENALTY, WRONG_FLOOR = 0.1, 0.5
# Verdicts that count as a wrong submission. Compile errors (CE), internal errors (IE), aborted (AB) and
# short-circuited (SC) submissions are left out: they say nothing about the student's algorithm.
WRONG = {"WA", "TLE", "MLE", "OLE", "RTE", "IR"}
FAST_HOURS, FAST_BONUS, ON_TIME_BONUS, HOMEWORK_DAYS = 48, 0.5, 0.3, 7
ATTENDANCE_POINTS = 3
PRACTICE_DAY_POINTS, PRACTICE_DAYS_PER_WEEK = 2, 5
CONTEST_POINTS = 20
LEVEL_UP_POINTS = 5
CACHE_SECONDS = 120

PERIODS = dict(LEADERBOARD_PERIODS)
COMPONENTS = [("problems", "Bài làm được"), ("homework", "Thưởng BTVN"), ("attendance", "Chuyên cần"),
              ("practice", "Luyện đều"), ("contest", "Contest trên lớp"), ("level_up", "Vượt mức")]
RULES = [
    ("Bài làm được", "Mỗi bài chỉ tính lần làm đúng đầu tiên, và chỉ khi lần đó rơi vào kỳ này. Điểm = 10 × (rating của "
                     "bài ÷ 1000) × hệ số mức nhận thức (A 1,0 · B 1,1 · C 1,2 · D 1,3 · E 1,4 · F 1,5) × hệ số nộp sai."),
    ("Nộp sai", "Mỗi lần nộp sai trước khi làm đúng trừ 10% điểm bài, giữ lại ít nhất 50%. Lỗi biên dịch không tính là sai."),
    ("Thưởng BTVN", "Làm đúng bài về nhà trong 48 giờ sau buổi học được thêm 50% điểm bài; trước buổi học kế tiếp "
                    "được thêm 30%. Nộp trễ hơn vẫn có điểm bài nhưng không có thưởng."),
    ("Chuyên cần", "3 điểm cho mỗi buổi học của lớp có mặt trong kỳ."),
    ("Luyện đều", "2 điểm cho mỗi ngày có nộp bài trên OJ, tối đa 5 ngày mỗi tuần."),
    ("Contest trên lớp", "Mỗi contest trên lớp trong kỳ: 20 × điểm của con ÷ điểm cao nhất lớp."),
    ("Vượt mức", "5 điểm mỗi khi con làm đúng một bài có rating cao hơn mọi bài con từng làm đúng."),
]


def aware(day, moment):
    return timezone.make_aware(datetime.combine(day, moment))


def score_practice(events, problems, begin, finish, homework):
    """Score the OJ part of one period.

    `events` is the student's whole submission history as (pk, moment, problem, contest, solved, verdict); earlier
    submissions decide which problems were already solved and what the hardest one was. `problems` maps a problem
    to (rating, level). `homework` maps a problem to the (given, deadline) moments of each time it was assigned.
    """
    solved, wrong, best = set(), defaultdict(int), 0.0
    score = {"problems": 0.0, "homework": 0.0, "practice": 0.0, "level_up": 0.0,
             "solved": 0, "wrong": 0, "homework_fast": 0, "homework_on_time": 0, "days": 0, "level_ups": 0}
    days = defaultdict(set)
    for _, moment, problem, _, ok, verdict in sorted(events, key=lambda event: event[0]):
        inside = begin <= moment < finish
        if inside:
            days[moment.isocalendar()[:2]].add(moment.date())
        if problem in solved:
            continue
        if not ok:
            wrong[problem] += verdict in WRONG
            continue
        solved.add(problem)
        rating, level = problems.get(problem, (0.0, ""))
        if inside:
            value = (BASE * rating / 1000 * LEVEL_FACTOR.get(level, 1.0)
                     * max(WRONG_FLOOR, 1 - WRONG_PENALTY * wrong[problem]))
            score["problems"] += value
            score["solved"] += 1
            score["wrong"] += wrong[problem]
            given = [assignment for assignment in homework.get(problem, ()) if assignment[0] <= moment]
            if given:
                start, deadline = max(given)
                if moment <= start + timedelta(hours=FAST_HOURS):
                    score["homework"] += value * FAST_BONUS
                    score["homework_fast"] += 1
                elif moment <= deadline:
                    score["homework"] += value * ON_TIME_BONUS
                    score["homework_on_time"] += 1
            if best and rating > best:
                score["level_up"] += LEVEL_UP_POINTS
                score["level_ups"] += 1
        best = max(best, rating)
    score["days"] = sum(min(len(week), PRACTICE_DAYS_PER_WEEK) for week in days.values())
    score["practice"] = score["days"] * PRACTICE_DAY_POINTS
    return score


def rank_rows(rows):
    """Order by total and give tied students the same rank (1, 1, 3)."""
    rows.sort(key=lambda row: (-row["total"], row["student"].name, row["student"].pk))
    for index, row in enumerate(rows):
        same = index and rows[index - 1]["total"] == row["total"]
        row["rank"] = rows[index - 1]["rank"] if same else index + 1
    return rows


def _homework_windows(classroom):
    """For each homework contest of the class: when it was given (end of the lesson) and when it is due (start of
    the next lesson of the class, or a week later if there is none yet)."""
    starts = sorted(aware(day, begin) for day, begin in
                    classroom.lessons.filter(cancelled_at__isnull=True).values_list("date", "start"))
    windows = defaultdict(list)
    for contest, day, end in LessonContest.objects.filter(
            lesson__classroom=classroom, lesson__cancelled_at__isnull=True,
            category=LessonContest.Category.HOMEWORK).values_list("contest_id", "lesson__date", "lesson__end"):
        given = aware(day, end)
        deadline = next((start for start in starts if start > given), given + timedelta(days=HOMEWORK_DAYS))
        windows[contest].append((given, deadline))
    return windows


def _student_history(account, classroom, contest_ids):
    problems, events, members = {}, {}, {}
    for _, rows in activity_pages(account.profile_id, 0, (), None, details=problems):
        events.update((row[0], row) for row in rows)
    ids = sorted(contest_ids)
    for offset in range(0, len(ids), 100):
        for page, rows in activity_pages(account.profile_id, classroom.pk, ids[offset:offset + 100], None, details=problems):
            members.update(page)
            events.update((row[0], row) for row in rows)
    return list(events.values()), problems, members


def _contest_points(classroom, start, end):
    """Points per OJ profile from the class contests of lessons in the period, relative to the best in class."""
    points = defaultdict(float)
    for link in LessonContest.objects.filter(lesson__classroom=classroom, lesson__cancelled_at__isnull=True,
                                             lesson__date__range=(start, end), visible=True,
                                             category=LessonContest.Category.CLASSWORK):
        totals = {key: value["total"] for key, value in link.scores.items()
                  if isinstance(value, dict) and type(value.get("total")) in (int, float)}
        best = max(totals.values(), default=0)
        if best > 0:
            for key, total in totals.items():
                points[key] += CONTEST_POINTS * max(total, 0) / best
    return points


def compute(classroom, period, start):
    """Live scores of the class for the period that starts on `start`, as (student, total, breakdown) rows."""
    start, end = period_bounds(period, start)
    begin, finish = aware(start, time.min), aware(end + timedelta(days=1), time.min)
    enrolled = Enrollment.objects.filter(classroom=classroom, joined_on__lte=end).filter(
        Q(left_on__isnull=True) | Q(left_on__gte=start)).values("student")
    roster = list(Person.objects.filter(pk__in=enrolled).select_related("oj_account"))
    present = defaultdict(int)
    for student in Attendance.objects.filter(lesson__classroom=classroom, lesson__cancelled_at__isnull=True,
                                             lesson__date__range=(start, end),
                                             status=Attendance.PRESENT).values_list("student", flat=True):
        present[student] += 1
    contests = _contest_points(classroom, start, end)
    windows = _homework_windows(classroom)
    contest_ids = set(LessonContest.objects.filter(lesson__classroom=classroom).values_list("contest_id", flat=True))
    rows = []
    for student in roster:
        account = getattr(student, "oj_account", None)
        note = ""
        practice = score_practice((), {}, begin, finish, {})
        if not account:
            note = "Chưa ghép tài khoản OJ"
        else:
            try:
                events, problems, members = _student_history(account, classroom, contest_ids)
            except OJError:
                note = "Chưa đọc được bài làm từ OJ"
            else:
                homework = defaultdict(list)
                for contest, problem_ids in members.items():
                    for problem in problem_ids:
                        homework[problem] += windows.get(contest, [])
                practice = score_practice(events, problems, begin, finish, homework)
        breakdown = {**practice, "attendance": present[student.pk] * ATTENDANCE_POINTS, "lessons": present[student.pk],
                     "contest": contests[str(account.profile_id)] if account else 0.0, "note": note}
        for key, _ in COMPONENTS:
            breakdown[key] = round(breakdown[key], 1)
        total = round(sum(breakdown[key] for key, _ in COMPONENTS), 1)
        rows.append({"student": student, "total": total, "breakdown": breakdown})
    return rank_rows(rows)


def cached_compute(classroom, period, start):
    key = f"leaderboard:{classroom.pk}:{period}:{start.isoformat()}"
    saved = cache.get(key)
    if saved is not None:
        students = Person.objects.in_bulk([pk for pk, _, _ in saved])
        if len(students) == len(saved):
            return rank_rows([{"student": students[pk], "total": total, "breakdown": breakdown}
                              for pk, total, breakdown in saved])
    rows = compute(classroom, period, start)
    cache.set(key, [(row["student"].pk, row["total"], row["breakdown"]) for row in rows], CACHE_SECONDS)
    return rows


@never_cache
@allow("admin", TUTOR, PARENT, STUDENT)
def class_leaderboard(request, pk):
    classroom = get_object_or_404(classes_for(request.user), pk=pk)
    kind = role(request.user)
    period = request.GET.get("period", "week")
    if period not in PERIODS:
        raise Http404
    today = timezone.localdate()
    try:
        day = min(date.fromisoformat(request.GET["day"]), today) if request.GET.get("day") else today
    except ValueError:
        raise Http404
    start, end = period_bounds(period, day)
    board = Leaderboard.objects.filter(classroom=classroom, period=period, start=start).select_related("finalized_by").first()
    here = f"{request.path}?period={period}&day={start.isoformat()}"

    if request.method == "POST":
        if kind != "admin":
            raise PermissionDenied
        action = request.POST.get("action")
        if action == "finalize":
            if end >= today:
                messages.error(request, "Chỉ chốt được kỳ đã kết thúc.")
            elif board:
                messages.error(request, "Kỳ này đã được chốt.")
            else:
                rows = compute(classroom, period, start)
                with transaction.atomic():
                    board = Leaderboard.objects.create(classroom=classroom, period=period, start=start,
                                                       finalized_at=timezone.now(), finalized_by=request.user)
                    board.entries.bulk_create([board.entries.model(board=board, student=row["student"], rank=row["rank"],
                                                                   total=row["total"], breakdown=row["breakdown"])
                                               for row in rows])
                messages.success(request, "Đã chốt bảng xếp hạng.")
        elif action == "reward" and board:
            entry = get_object_or_404(board.entries, pk=request.POST.get("entry"), rank__lte=3)
            entry.rewarded_at = None if entry.rewarded_at else timezone.now()
            entry.save(update_fields=["rewarded_at"])
            messages.success(request, f"Đã cập nhật phần thưởng của {entry.student.name}.")
        elif action == "reopen" and board:
            board.delete()
            messages.success(request, "Đã mở lại kỳ. Bảng xếp hạng được tính lại từ dữ liệu hiện tại.")
        else:
            raise Http404
        return redirect(here)

    if board:
        rows = [{"student": entry.student, "total": entry.total, "breakdown": entry.breakdown, "rank": entry.rank,
                 "entry": entry} for entry in board.entries.select_related("student")]
    else:
        rows = cached_compute(classroom, period, start)
    mine = set(students_for(request.user).values_list("pk", flat=True)) if kind in (PARENT, STUDENT) else set()
    for row in rows:
        row["mine"] = row["student"].pk in mine
        row["parts"] = [row["breakdown"].get(key, 0) for key, _ in COMPONENTS]
    return render(request, "leaderboard.html", {
        "title": f"Bảng xếp hạng · {classroom.name}", "classroom": classroom, "rows": rows, "board": board,
        "period": period, "periods": PERIODS, "label": period_label(period, start), "start": start, "end": end,
        "today": today, "finished": end < today, "detailed": kind in ("admin", TUTOR),
        "components": [label for _, label in COMPONENTS], "rules": RULES,
        "previous": (start - timedelta(days=1)).isoformat(), "next": (end + timedelta(days=1)).isoformat() if end < today else "",
    })
