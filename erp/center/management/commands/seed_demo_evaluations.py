"""Give every demo student their own evaluations so that parents see details about their child.

Creates, from each child's own numbers (attendance, OJ contests, homework, practice on the OJ):
- a published feedback after every lesson the child attended,
- a feedback for the current month and for last week,
- the topics taught in each class (from the OJ tags the class practised) and a tutor mark per topic.

Texts are written by fixed rules, not by Gemini, so that 30 children fit in one run. Existing feedback and
reviews are never overwritten. Created rows are listed in STATE/demo-evaluations.json; `--remove` deletes them.
"""
import json
from collections import Counter
from datetime import datetime, time, timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from center.feedback_ai import collect_evidence, collect_period_evidence
from center.learning import MARKS, POINTS, assess, attempts
from center.models import (STUDENT, Attendance, Classroom, LearningTopic, LessonFeedback, Person, StudentFeedback,
                           TopicReview, period_bounds)
from center.oj import OJError
from center.practice import student_activity

RECORD = "demo-evaluations.json"
# Topic target per class, by how advanced the class is.
TARGETS = {"Python cơ bản": 1000, "C++ nâng cao": 1200, "Thuật toán thi HSG": 1500}
TOPICS_PER_CLASS = 6
LEVEL_MARK = {"master": 100, "solid": 80, "growing": 50, "help": 0}


def cut(text, limit=240):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1].rsplit(" ", 1)[0] + "…"


def untried(lesson, student):
    """Names of this lesson's contest problems the child has not tried yet."""
    account = getattr(student, "oj_account", None)
    names = []
    for link in lesson.oj_contests.filter(visible=True) if account else []:
        row = link.scores.get(str(account.profile_id))
        cells = row["problems"] if isinstance(row, dict) else [{"attempts": 0}] * len(link.problems)
        names += [name for name, cell in zip(link.problems, cells) if cell["attempts"] == 0]
    return names


def period_untried(student, start, last):
    """Contest problems not tried yet, over the lessons of the period the child attended."""
    from center.models import Lesson
    names = []
    for lesson in Lesson.objects.filter(marks__student=student, marks__status=Attendance.PRESENT,
                                        cancelled_at__isnull=True, date__range=(start, last)).order_by("date"):
        names += [name for name in untried(lesson, student) if name not in names]
    return names


def write(criteria, untried_names=(), lesson=True):
    """Three short answers and a note from the criteria's levels and numbers. States only what the numbers show."""
    c = criteria
    good = [key for key in ("attendance", "contest", "homework", "practice", "progress") if c[key]["level"] == "good"]
    weak = [key for key in ("attendance", "contest", "homework", "practice", "progress") if c[key]["level"] == "weak"]
    when = "buổi này" if lesson else "trong kỳ"

    wins = []
    if "contest" in good:
        wins.append(f"Con đã thử đủ các bài contest {when}. {c['contest']['text']}")
    if "homework" in good:
        wins.append(c["homework"]["text"])
    if "progress" in good:
        wins.append(c["progress"]["text"])
    if "practice" in good:
        wins.append(c["practice"]["text"])
    if "attendance" in good:
        wins.append(c["attendance"]["text"])
    if not wins:
        ok = [key for key in ("contest", "homework", "practice", "attendance") if c[key]["level"] == "ok"]
        wins = [c[key]["text"] for key in ok[:2]] or [f"Chưa có số liệu cho thấy kết quả nổi bật {when}."]
    achievement = cut(" ".join(wins[:2]))

    issues = []
    if "contest" in weak:
        issues.append(f"Con chưa thử: {', '.join(untried_names[:4])}." if untried_names else c["contest"]["text"])
    if "homework" in weak:
        issues.append(c["homework"]["text"])
    if "practice" in weak:
        issues.append(c["practice"]["text"])
    if "attendance" in weak:
        issues.append(c["attendance"]["text"])
    if "progress" in weak:
        issues.append(c["progress"]["text"])
    difficulty = cut(" ".join(issues[:2]) if issues else f"Số liệu {when} chưa cho thấy điểm vướng rõ.")

    steps = []
    if untried_names:
        steps.append(f"làm lại {', '.join(untried_names[:3])} trên OJ")
    if "homework" in weak:
        steps.append("hoàn thành các bài về nhà còn thiếu")
    if "practice" in weak:
        steps.append("luyện ít nhất 3 ngày trong tuần, mỗi lần 1–2 bài")
    if "attendance" in weak:
        steps.append("xem lại nội dung buổi vắng và trao đổi với trung tâm để học bù")
    if not steps:
        steps.append("thử 1–2 bài khó hơn mức hiện tại và ghi lại chỗ còn lúng túng")
    next_step = cut(("Trước buổi tới, " if lesson else "Trong kỳ tới, ") + "; ".join(steps[:3]) + ".")

    levels = "; ".join(f"{c[key]['label']}: {c[key]['level_label']}"
                       for key in ("attendance", "contest", "homework", "practice", "progress"))
    note = f"Tóm tắt theo số liệu: {levels}."
    if c["class"]["level"] != "none":
        note += f" {c['class']['text']}"
    return {"achievement": achievement, "difficulty": difficulty, "next_step": next_step, "tutor_note": note}


class Command(BaseCommand):
    help = "Tạo đánh giá riêng cho từng học sinh demo (nhận xét sau buổi, theo kỳ và theo chủ đề)."

    def add_arguments(self, parser):
        parser.add_argument("--author", default="damn", help="Tài khoản ERP đứng tên các đánh giá.")
        parser.add_argument("--today", help="Ngày tính đến (YYYY-MM-DD), mặc định hôm nay.")
        parser.add_argument("--remove", action="store_true", help="Xóa các đánh giá do lệnh này tạo.")
        parser.add_argument("--dry-run", action="store_true", help="Chạy thử với vài học sinh rồi hoàn tác, in mẫu câu chữ.")
        parser.add_argument("--student", type=int, action="append", help="Chỉ chạy cho mã học sinh này.")

    def handle(self, *args, **options):
        record = settings.STATE / RECORD
        if options["remove"]:
            return self.remove(record)
        author = User.objects.filter(username=options["author"]).first()
        if not author:
            raise CommandError(f"Không có tài khoản {options['author']}.")
        today = datetime.strptime(options["today"], "%Y-%m-%d").date() if options["today"] else timezone.localdate()
        created = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else {}
        for key in ("lesson", "period", "topic", "review"):
            created.setdefault(key, [])

        def save():
            record.write_text(json.dumps(created, indent=1), encoding="utf-8")

        students = Person.objects.filter(kind=STUDENT, enrollments__isnull=False).distinct().order_by("pk")
        if options["student"]:
            students = students.filter(pk__in=options["student"])
        if options["dry_run"]:
            with transaction.atomic():
                record = settings.STATE / "demo-evaluations-dry-run.json"
                created = {key: [] for key in ("lesson", "period", "topic", "review")}
                for student in students:
                    self.lessons(student, author, today, created)
                    self.periods(student, author, today, created)
                for item in LessonFeedback.objects.filter(pk__in=created["lesson"])[:3]:
                    self.stdout.write(f"BUỔI {item.lesson.date} {item.student.name}\n  + {item.achievement}\n"
                                      f"  - {item.difficulty}\n  > {item.next_step}\n  * {item.tutor_note}")
                for item in StudentFeedback.objects.filter(pk__in=created["period"]):
                    self.stdout.write(f"{item.label} {item.student.name}\n  + {item.achievement}\n"
                                      f"  - {item.difficulty}\n  > {item.next_step}")
                for room in Classroom.objects.filter(enrollments__student__in=students).distinct():
                    self.topics(room, author, today, created)
                for review in TopicReview.objects.filter(pk__in=created["review"], student__in=students):
                    self.stdout.write(f"CHỦ ĐỀ {review.topic.code} {review.student.name}: {review.mark} ({review.automatic})")
                self.stdout.write(f"(chạy thử) {', '.join(f'{k}: {len(v)}' for k, v in created.items())}")
                transaction.set_rollback(True)
            return
        for student in students:
            self.lessons(student, author, today, created)
            self.periods(student, author, today, created)
            save()
            self.stdout.write(f"{student.pk} {student.name}: xong nhận xét buổi và theo kỳ")
        for room in Classroom.objects.order_by("pk"):
            self.topics(room, author, today, created)
            save()
        self.stdout.write(self.style.SUCCESS(
            f"Đã tạo {len(created['lesson'])} nhận xét sau buổi, {len(created['period'])} nhận xét theo kỳ, "
            f"{len(created['topic'])} chủ đề, {len(created['review'])} đánh giá chủ đề. Danh sách: {record}"))

    def lessons(self, student, author, today, created):
        marks = (Attendance.objects.filter(student=student, status=Attendance.PRESENT, lesson__date__lte=today,
                                           lesson__cancelled_at__isnull=True).select_related("lesson__classroom")
                 .order_by("lesson__date"))
        for mark in marks:
            lesson = mark.lesson
            if LessonFeedback.objects.filter(lesson=lesson, student=student).exists():
                continue
            evidence = collect_evidence(lesson, student, today=lesson.date)
            text = write(evidence["criteria"], untried(lesson, student))
            published = timezone.make_aware(datetime.combine(lesson.date, lesson.end) + timedelta(hours=2))
            item = LessonFeedback.objects.create(lesson=lesson, student=student, author=author,
                                                 evidence=evidence["criteria"], published_at=published, **text)
            created["lesson"].append(item.pk)

    def periods(self, student, author, today, created):
        week = today - timedelta(days=today.weekday() + 7)
        for period, start in (("month", today.replace(day=1)), ("week", week)):
            if StudentFeedback.objects.filter(student=student, period=period, start=start).exists():
                continue
            end = period_bounds(period, start)[1]
            evidence = collect_period_evidence(student, start, end, today)
            if all(evidence["criteria"][k]["level"] == "none"
                   for k in ("attendance", "contest", "homework", "practice", "progress")):
                continue
            names = period_untried(student, start, evidence["last"])
            item = StudentFeedback.objects.create(student=student, author=author, period=period, start=start,
                                                  **write(evidence["criteria"], names, lesson=False))
            created["period"].append(item.pk)

    def topics(self, room, author, today, created):
        students = [e.student for e in room.enrollments.filter(left_on__isnull=True).select_related("student")]
        groups = {}
        tags = Counter()
        for student in students:
            account = getattr(student, "oj_account", None)
            if not account:
                continue
            evidence = {}
            try:
                student_activity(student, account, today - timedelta(days=55), today, evidence)
            except OJError as error:
                self.stderr.write(f"{student.name}: {error}")
                continue
            groups[student.pk] = attempts(evidence, today)
            for item in {**groups[student.pk][1], **groups[student.pk][0]}.values():
                tags.update(tag for tag in item.get("tags", []) if item.get("points") in POINTS)
        target = TARGETS.get(room.name, 1200)
        topics = []
        for position, (code, _) in enumerate(tags.most_common(TOPICS_PER_CLASS), 1):
            topic, new = LearningTopic.objects.get_or_create(
                classroom=room, code=code,
                defaults={"position": position, "target": target, "taught": True, "published": True})
            if new:
                created["topic"].append(topic.pk)
            topics.append(topic)
        self.stdout.write(f"{room.name}: chủ đề {', '.join(t.code for t in topics) or '(chưa có dữ liệu OJ)'}")
        for student in students:
            if student.pk not in groups:
                continue
            items = {**groups[student.pk][1], **groups[student.pk][0]}.values()
            for topic in topics:
                if not topic.taught or TopicReview.objects.filter(topic=topic, student=student).exists():
                    continue
                auto = assess(topic, items, None, today)
                level = auto["auto"]
                mark = LEVEL_MARK.get(level)
                if mark is None:
                    tried = [i for i in items if topic.code in i.get("tags", [])]
                    if len(tried) < 2:
                        continue
                    share = sum(i["solved"] for i in tried) / len(tried)
                    mark = 80 if share >= 0.8 else 50 if share >= 0.4 else 0
                with transaction.atomic():
                    review = TopicReview(topic=topic, student=student, author=author, mark=mark,
                                         override="", reason="", automatic=level)
                    review.save()
                created["review"].append(review.pk)

    def remove(self, record):
        if not record.is_file():
            raise CommandError(f"Không có {record}.")
        created = json.loads(record.read_text(encoding="utf-8"))
        counts = [
            TopicReview.objects.filter(pk__in=created.get("review", [])).delete()[0],
            LearningTopic.objects.filter(pk__in=created.get("topic", [])).delete()[0],
            StudentFeedback.objects.filter(pk__in=created.get("period", [])).delete()[0],
            LessonFeedback.objects.filter(pk__in=created.get("lesson", [])).delete()[0],
        ]
        record.unlink()
        self.stdout.write(self.style.SUCCESS(f"Đã xóa {sum(counts)} dòng."))
