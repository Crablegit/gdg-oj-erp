"""Gợi ý nhận xét sau buổi học: truy xuất dữ liệu học sinh + bộ tiêu chí (RAG), rồi nhờ Gemini viết bản nháp."""
import json
import os
import re
from datetime import timedelta
from functools import lru_cache
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from config.envfile import read_env_file
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from .access import allow, lessons_for, marks_for
from . import knowledge
from .models import Attendance, Lesson, LessonFeedback, TUTOR, period_label
from .oj import OJError
from .practice import chart, student_activity

RUBRIC = Path(__file__).with_name("feedback_rubric.md")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
# Measured on 11/12/2026: gemini-3.5-flash answered in about 2 seconds; gemini-3.8-flash took over 75 seconds
# for the same request, and gemini-2.5-flash is no longer offered to new keys.
DEFAULT_MODEL = "gemini-3.5-flash"
TIMEOUT = 30
CRITERIA = {
    "homework": "Hoàn thành bài tập về nhà",
    "practice": "Tần suất luyện tập",
    "progress": "Tiến bộ theo thời gian",
    "attendance": "Điểm danh",
    "contest": "Điểm contest OJ",
    "history": "Nhận xét cũ của gia sư",
    "class": "So với cả lớp",
}
# Criteria about the child's own work; when all of them are empty there is nothing to write about.
OWN_CRITERIA = ("attendance", "contest", "homework", "practice", "progress")
LEVELS = {"good": "Tốt", "ok": "Đạt", "weak": "Cần cố gắng", "has": "Có", "none": "Chưa có dữ liệu"}
ALL_WORK = {"classwork", "homework", "independent"}
LINES = ("achievement", "difficulty", "next_step")


class FeedbackError(Exception):
    pass


def _ratio_level(value, good, ok):
    return "good" if value >= good else "ok" if value >= ok else "weak"


def _attendance(lesson, student):
    mark = Attendance.objects.filter(lesson=lesson, student=student).first()
    recent = list(Attendance.objects.filter(
        student=student, lesson__cancelled_at__isnull=True, lesson__date__lte=lesson.date,
    ).exclude(status=Attendance.PENDING).order_by("-lesson__date", "-lesson__start")[:8]
        .values_list("status", flat=True))
    if not recent:
        return {"level": "none", "text": "Chưa có buổi nào được điểm danh."}
    present = sum(status == Attendance.PRESENT for status in recent)
    rate = present / len(recent)
    current = mark.get_status_display() if mark else "Không có trong danh sách"
    level = _ratio_level(rate, 0.9, 0.7)
    if mark and mark.status != Attendance.PRESENT:
        level = "weak"
    note = f" Ghi chú điểm danh: {mark.note}." if mark and mark.note else ""
    return {"level": level, "text": f"Buổi này: {current}. Có mặt {present}/{len(recent)} buổi gần nhất.{note}",
            "present": present, "total": len(recent)}


def _attempted_share(rows, problems):
    """Share of the contest's problems each participant tried, for the rows that are real results."""
    return [sum(cell["attempts"] > 0 for cell in row["problems"]) / len(problems)
            for row in rows if isinstance(row, dict) and problems]


def _class_lesson(lesson, student):
    """Class-wide numbers for this lesson (no other child is named)."""
    marks = list(Attendance.objects.filter(lesson=lesson).exclude(status=Attendance.PENDING)
                 .values_list("status", flat=True))
    if len(marks) < 2:
        return {"level": "none", "text": "Lớp chưa đủ học sinh để so sánh."}
    text = f"Cả lớp có mặt {sum(status == Attendance.PRESENT for status in marks)}/{len(marks)} em ở buổi này"
    shares = [share for link in lesson.oj_contests.filter(visible=True)
              for share in _attempted_share(link.scores.values(), link.problems)]
    if shares:
        text += f"; trung bình mỗi em thử {sum(shares) / len(shares):.0%} số bài contest"
    return {"level": "has", "text": text + "."}


def _contest(lesson, student):
    account = getattr(student, "oj_account", None)
    links = list(lesson.oj_contests.filter(visible=True).order_by("category", "pk"))
    if not account or not links:
        return {"level": "none", "text": "Chưa có bảng điểm contest của buổi này."}
    parts, attempted, problems = [], 0, 0
    for link in links:
        row = link.scores.get(str(account.profile_id))
        label = f"{link.get_category_display()} – {link.name}"
        problems += len(link.problems)
        if not isinstance(row, dict):
            parts.append(f"{label}: chưa tham gia")
            continue
        tried = sum(cell["attempts"] > 0 for cell in row["problems"])
        attempted += tried
        total = "bị loại" if row["total"] == "dq" else f"{row['total']:g} điểm"
        untried = [name for name, cell in zip(link.problems, row["problems"]) if cell["attempts"] == 0]
        parts.append(f"{label}: {total}, đã thử {tried}/{len(link.problems)} bài"
                     + (f" (chưa thử: {', '.join(untried)})" if untried else ""))
    level = "none" if not problems else _ratio_level(attempted / problems, 1, 0.5)
    return {"level": level, "text": "; ".join(parts) + ".", "attempted": attempted, "problems": problems}


def _oj_criteria(student, today):
    account = getattr(student, "oj_account", None)
    if not account:
        missing = {"level": "none", "text": "Con chưa ghép tài khoản OJ."}
        return {key: dict(missing) for key in ("homework", "practice", "progress")}, False
    try:
        rows, partial, homework = student_activity(student, account, today - timedelta(days=55), today)
    except OJError:
        missing = {"level": "none", "text": "Chưa đọc được lịch sử luyện bài từ OJ."}
        return {key: dict(missing) for key in ("homework", "practice", "progress")}, True

    result = {}
    if homework and homework[1]:
        done, given = homework
        result["homework"] = {"level": _ratio_level(done / given, 0.8, 0.5),
                              "text": f"Làm đúng {done}/{given} bài về nhà được giao trong 8 tuần.",
                              "done": done, "given": given}
    else:
        result["homework"] = {"level": "none", "text": "Chưa có bài về nhà để tính."}

    def window(first_day, last_day):
        # chart() does not filter rows by date itself, so keep only the rows inside the window.
        inside = [row for row in rows if first_day <= row[0] <= last_day]
        return chart(inside, "custom", first_day, last_day, ALL_WORK)

    days = window(today - timedelta(days=13), today)["days"]
    result["practice"] = {"level": _ratio_level(days, 5, 2), "text": f"Luyện bài {days}/14 ngày gần nhất.",
                          "days": days}

    now = window(today - timedelta(days=27), today)
    before = window(today - timedelta(days=55), today - timedelta(days=28))
    if not now["total"] and not before["total"]:
        result["progress"] = {"level": "none", "text": "Chưa có bài luyện trong 8 tuần để so sánh."}
    else:
        level = "good" if now["solved"] > before["solved"] else "ok" if now["solved"] == before["solved"] else "weak"
        result["progress"] = {"level": level, "solved_recent": now["solved"], "solved_before": before["solved"],
                              "text": f"Làm đúng {now['solved']} bài trong 4 tuần gần nhất, "
                                      f"so với {before['solved']} bài ở 4 tuần trước đó."}
    return result, partial


def _history(lesson, student):
    notes = []
    for item in LessonFeedback.objects.filter(student=student, published_at__isnull=False).exclude(
            lesson=lesson).select_related("lesson")[:3]:
        lines = " ".join(filter(None, [item.achievement, item.difficulty, item.next_step, item.tutor_note]))
        notes.append(f"Buổi {item.lesson.date:%d/%m}: {lines}")
    # The latest day, week or month feedback that has text, up to the lesson date.
    latest = student.period_feedback.filter(start__lte=lesson.date).exclude(achievement="", tutor_note="").order_by(
        "-start", "-pk").first()
    if latest:
        lines = " ".join(filter(None, [latest.achievement, latest.difficulty, latest.next_step, latest.tutor_note]))
        notes.append(f"{latest.label}: {lines}")
    if not notes:
        return {"level": "none", "text": "Chưa có nhận xét cũ."}
    return {"level": "has", "text": " | ".join(notes)[:1500]}


def collect_evidence(lesson, student, today=None):
    """Truy xuất số liệu của sáu tiêu chí cho một học sinh sau một buổi học."""
    today = today or timezone.localdate()
    oj, partial = _oj_criteria(student, today)
    evidence = {
        "homework": oj["homework"], "practice": oj["practice"], "progress": oj["progress"],
        "attendance": _attendance(lesson, student), "contest": _contest(lesson, student),
        "history": _history(lesson, student), "class": _class_lesson(lesson, student),
    }
    for key, item in evidence.items():
        item["label"] = CRITERIA[key]
        item["level_label"] = LEVELS[item["level"]]
    profile = _profile(student, [lesson.classroom.name])
    return {"criteria": evidence, "partial": partial, "profile": profile,
            "documents": _documents([lesson.topic, lesson.classroom.name], evidence)}


def _profile(student, class_names):
    parts = [f"khối {student.grade}" if student.grade else "", "lớp " + ", ".join(class_names) if class_names else ""]
    return "Học sinh " + ", ".join(part for part in parts if part) + "." if any(parts) else ""


# The centre's advice to look up when a criterion is weak (or, for progress, good).
WEAK_QUERY = {"attendance": "khi con vắng học", "homework": "khi con chưa làm bài về nhà",
              "practice": "khi con chưa làm bài về nhà", "progress": "việc cần làm tiếp"}


def _documents(terms, criteria):
    """Retrieve the centre's documents: up to two for the lesson topics and class, then one piece of advice
    for each weak spot. Kept apart so that topic chunks cannot crowd out the advice (seen 11/12/2026)."""
    history = criteria["history"]["text"] if criteria["history"]["level"] != "none" else ""
    found = knowledge.search(" ".join(term for term in [*terms, history] if term), limit=2)
    advice = [WEAK_QUERY[key] for key, item in criteria.items() if key in WEAK_QUERY and item["level"] == "weak"]
    if criteria.get("progress", {}).get("level") == "good":
        advice.append("khi con tiến bộ")
    for query in dict.fromkeys(advice):
        found += [item for item in knowledge.search(query, limit=1) if item not in found]
    return found[:4]


# --- Feedback for a day, a week or a month (the "Nhận xét học tập" page) ---------------------------------------

PERIOD_CRITERIA = {
    "attendance": "Điểm danh trong kỳ",
    "contest": "Điểm contest OJ trong kỳ",
    "homework": "Hoàn thành bài tập về nhà",
    "practice": "Tần suất luyện tập",
    "progress": "Tiến bộ so với kỳ trước",
    "history": "Nhận xét của gia sư",
    "class": "So với cả lớp",
}


def _period_attendance(student, start, last):
    marks = list(Attendance.objects.filter(student=student, lesson__cancelled_at__isnull=True,
                                           lesson__date__range=(start, last))
                 .select_related("lesson").order_by("lesson__date", "lesson__start"))
    if not marks:
        return {"level": "none", "text": "Không có buổi học nào trong kỳ."}
    marked = [mark for mark in marks if mark.status != Attendance.PENDING]
    if not marked:
        return {"level": "none", "text": "Các buổi trong kỳ chưa được điểm danh."}
    present = [mark for mark in marked if mark.status == Attendance.PRESENT]
    absent = sum(mark.status == Attendance.ABSENT for mark in marked)
    excused = sum(mark.status == Attendance.EXCUSED for mark in marked)
    text = f"Có mặt {len(present)}/{len(marked)} buổi đã điểm danh"
    if absent or excused:
        text += f" (vắng không phép {absent}, vắng có phép {excused})"
    topics = list(dict.fromkeys(mark.lesson.topic for mark in present if mark.lesson.topic))
    if topics:
        text += ". Nội dung các buổi con có mặt: " + ", ".join(topics)
    missed = list(dict.fromkeys(mark.lesson.topic for mark in marked if mark.status != Attendance.PRESENT
                                and mark.lesson.topic))
    if missed:
        text += ". Nội dung các buổi con vắng: " + ", ".join(missed)
    notes = [f"{mark.lesson.date:%d/%m}: {mark.note}" for mark in marked if mark.note]
    if notes:
        text += ". Ghi chú điểm danh: " + "; ".join(notes)
    return {"level": _ratio_level(len(present) / len(marked), 0.9, 0.7), "text": text + ".",
            "present": len(present), "total": len(marked), "topics": topics + missed}


def _class_period(student, start, last):
    """Class-wide attendance in the period for the lessons this child was on the roll of (no names)."""
    marks = Attendance.objects.filter(
        lesson__in=Lesson.objects.filter(marks__student=student, cancelled_at__isnull=True,
                                         date__range=(start, last)),
    ).exclude(status=Attendance.PENDING)
    others = marks.exclude(student=student)
    if not others.exists():
        return {"level": "none", "text": "Lớp chưa đủ học sinh để so sánh."}
    rate = lambda rows: rows.filter(status=Attendance.PRESENT).count() / rows.count() if rows.count() else 0
    return {"level": "has", "text": f"Trong kỳ, cả lớp có mặt {rate(marks):.0%} số lượt điểm danh; "
                                    f"con có mặt {rate(marks.filter(student=student)):.0%}."}


def _period_contests(student, start, last):
    lessons = Lesson.objects.filter(marks__student=student, cancelled_at__isnull=True, date__range=(start, last),
                                    oj_contests__visible=True).distinct().order_by("date", "start")
    parts, attempted, problems = [], 0, 0
    for lesson in lessons:
        item = _contest(lesson, student)
        if item["level"] != "none":
            parts.append(f"Buổi {lesson.date:%d/%m}: {item['text'].rstrip('.')}")
            attempted += item["attempted"]
            problems += item["problems"]
    if not problems:
        return {"level": "none", "text": "Chưa có bảng điểm contest trong kỳ."}
    return {"level": _ratio_level(attempted / problems, 1, 0.5), "text": "; ".join(parts) + ".",
            "attempted": attempted, "problems": problems}


def _period_oj(student, start, last):
    account = getattr(student, "oj_account", None)
    if not account:
        missing = {"level": "none", "text": "Con chưa ghép tài khoản OJ."}
        return {key: dict(missing) for key in ("homework", "practice", "progress")}, False
    span = (last - start).days + 1
    before_start, before_end = start - timedelta(days=span), start - timedelta(days=1)
    try:
        rows, partial, homework = student_activity(student, account, start, last)
        before_rows, before_partial, _ = student_activity(student, account, before_start, before_end)
    except OJError:
        missing = {"level": "none", "text": "Chưa đọc được lịch sử luyện bài từ OJ."}
        return {key: dict(missing) for key in ("homework", "practice", "progress")}, True
    result = {}
    if homework and homework[1]:
        done, given = homework
        result["homework"] = {"level": _ratio_level(done / given, 0.8, 0.5), "done": done, "given": given,
                              "text": f"Làm đúng {done}/{given} bài về nhà được giao trong kỳ."}
    else:
        result["homework"] = {"level": "none", "text": "Không có bài về nhà được giao trong kỳ."}
    now = chart(rows, "custom", start, last, ALL_WORK)
    before = chart(before_rows, "custom", before_start, before_end, ALL_WORK)
    # Same pace as the lesson rubric: 5 of 14 days is good, 2 of 14 is enough.
    result["practice"] = {"level": _ratio_level(now["days"] / span, 5 / 14, 2 / 14), "days": now["days"],
                          "text": f"Luyện bài {now['days']}/{span} ngày trong kỳ."}
    if not now["total"] and not before["total"]:
        result["progress"] = {"level": "none", "text": "Chưa có bài luyện để so sánh."}
    else:
        level = "good" if now["solved"] > before["solved"] else "ok" if now["solved"] == before["solved"] else "weak"
        result["progress"] = {"level": level, "solved_recent": now["solved"], "solved_before": before["solved"],
                              "text": f"Làm đúng {now['solved']} bài trong kỳ, so với {before['solved']} bài "
                                      f"ở {span} ngày liền trước."}
    return result, partial or before_partial


def _period_history(student, start, last):
    notes = []
    for item in LessonFeedback.objects.filter(student=student, published_at__isnull=False,
                                              lesson__date__range=(start, last)).select_related("lesson")[:5]:
        lines = " ".join(filter(None, [item.achievement, item.difficulty, item.next_step, item.tutor_note]))
        notes.append(f"Buổi {item.lesson.date:%d/%m}: {lines}")
    previous = student.period_feedback.filter(start__lt=start).exclude(achievement="", tutor_note="").order_by(
        "-start", "-pk").first()
    if previous:
        lines = " ".join(filter(None, [previous.achievement, previous.difficulty, previous.next_step,
                                       previous.tutor_note]))
        notes.append(f"{previous.label} (kỳ trước): {lines}")
    if not notes:
        return {"level": "none", "text": "Chưa có nhận xét sau buổi học trong kỳ hay nhận xét kỳ trước."}
    return {"level": "has", "text": " | ".join(notes)[:1500]}


def collect_period_evidence(student, start, end, today=None):
    """Truy xuất số liệu của một học sinh trong một ngày, một tuần hoặc một tháng (tính đến hôm nay)."""
    last = min(end, today or timezone.localdate())
    oj, partial = _period_oj(student, start, last)
    criteria = {
        "attendance": _period_attendance(student, start, last), "contest": _period_contests(student, start, last),
        "homework": oj["homework"], "practice": oj["practice"], "progress": oj["progress"],
        "history": _period_history(student, start, last), "class": _class_period(student, start, last),
    }
    for key, item in criteria.items():
        item["label"] = PERIOD_CRITERIA[key]
        item["level_label"] = LEVELS[item["level"]]
    classes = list(dict.fromkeys(Lesson.objects.filter(
        marks__student=student, cancelled_at__isnull=True, date__range=(start, last),
    ).order_by("date").values_list("classroom__name", flat=True)))
    return {"criteria": criteria, "partial": partial, "start": start, "last": last,
            "profile": _profile(student, classes),
            "documents": _documents(criteria["attendance"].get("topics", []) + classes, criteria)}


def build_period_prompt(student, period, evidence):
    start, last = evidence["start"], evidence["last"]
    lines = [f"Kỳ nhận xét: {period_label(period, start)}, số liệu từ {start:%d/%m} đến {last:%d/%m/%Y}."]
    if evidence.get("profile"):
        lines.append(evidence["profile"])
    # Without data, only say so: the reason ("not linked to OJ") is for the tutor, not advice for parents.
    lines += [f"- {item['label']}: không có dữ liệu, không nhắc tới." if item["level"] == "none" else
              f"- {item['label']} [{item['level_label']}]: {item['text']}" for item in evidence["criteria"].values()]
    lines += _document_lines(evidence)
    if evidence["partial"]:
        lines.append("Lưu ý: dữ liệu OJ chưa đầy đủ, hãy viết thận trọng.")
    return _anonymize("\n".join(lines), student)


def draft_period(student, period, start, end):
    """Gemini draft for a day, week or month. Returns (draft, evidence); raises FeedbackError."""
    evidence = collect_period_evidence(student, start, end)
    # With nothing measured in the period, a draft can only be filler (seen 11/12/2026: "con đã nỗ lực ...").
    if all(evidence["criteria"][key]["level"] == "none" for key in OWN_CRITERIA):
        raise FeedbackError("Kỳ này chưa có số liệu để Gemini dựa vào: các buổi trong kỳ chưa được điểm danh và "
                            "chưa có kết quả luyện bài. Hãy điểm danh các buổi, chọn kỳ khác, hoặc tự viết nhận xét.")
    return ask_gemini(build_period_prompt(student, period, evidence), system=PERIOD_SYSTEM), evidence


@lru_cache(maxsize=4)
def _rubric(mtime):
    sections, criterion, level = {}, None, None
    for line in RUBRIC.read_text(encoding="utf-8").splitlines():
        head = re.match(r"^(#{2,3}) (\w+)", line)
        if head and head.group(1) == "##":
            criterion, level = head.group(2), None
        elif head and criterion:
            level = head.group(2)
            sections[(criterion, level)] = []
        elif criterion and level and line.strip():
            sections[(criterion, level)].append(line.strip())
    return {key: " ".join(lines) for key, lines in sections.items()}


def retrieve_rubric(evidence):
    """Lấy đúng đoạn tiêu chí ứng với mức mà số liệu của từng tiêu chí rơi vào."""
    rubric = _rubric(RUBRIC.stat().st_mtime)
    return {key: rubric.get((key, item["level"]), "") for key, item in evidence["criteria"].items()}


def _anonymize(text, student):
    # Full name first, then the given name (last word), as whole words and case-sensitive so that
    # ordinary Vietnamese words such as "an" are left alone.
    for word in sorted({student.name.strip(), *student.name.split()[-1:]}, key=len, reverse=True):
        if len(word) > 1:
            text = re.sub(rf"(?<!\w){re.escape(word)}(?!\w)", "con", text)
    if student.phone:
        text = text.replace(student.phone, "")
    if student.email:
        text = text.replace(student.email, "")
    return text


RULES = (
    "Viết tiếng Việt, gọi học sinh là \"con\", giọng ấm áp, cụ thể, tôn trọng. "
    "Chỉ dùng số liệu và tiêu chí được cung cấp; không bịa số liệu, không suy đoán thái độ hay hoàn cảnh gia đình. "
    "Chỉ nói con tiến bộ hoặc đã khắc phục chỗ vướng cũ khi số liệu cho thấy trực tiếp điều đó; "
    "điểm của một buổi chưa đủ để kết luận con tiến bộ. "
    "Không xưng thầy, cô hay em; khi cần nhắc người dạy thì gọi là \"gia sư\". "
    "Tiêu chí ở mức \"Chưa có dữ liệu\" thì bỏ qua, không nhắc tới. "
    "Không khen hay chê chung chung (như \"con đã nỗ lực\") khi số liệu không cho thấy điều đó. "
    "Nếu có tài liệu của trung tâm, dựa vào đó để chọn lời khuyên và việc cần làm tiếp gắn với nội dung bài; "
    "không trích dài và không thêm kiến thức ngoài số liệu và tài liệu được cung cấp. "
)
SYSTEM = (
    "Bạn là trợ lý viết bản nháp nhận xét của gia sư lập trình gửi phụ huynh sau một buổi học. " + RULES +
    "Trả về JSON với bốn trường: achievement (con đã làm được gì), difficulty (con còn vướng ở đâu), "
    "next_step (trước buổi tới con cần làm gì) — mỗi trường một câu, tối đa 200 ký tự; "
    "note (tối đa 3 câu nhận xét thêm cho phụ huynh)."
)
PERIOD_SYSTEM = (
    "Bạn là trợ lý viết bản nháp nhận xét của gia sư lập trình gửi phụ huynh, tổng kết việc học của con trong "
    "một ngày, một tuần hoặc một tháng. " + RULES +
    "Nếu con đi học đều thì ghi nhận; nếu con vắng nhiều thì nhắc nhẹ để phụ huynh cùng theo dõi. "
    "Trả về JSON với bốn trường: achievement (trong kỳ con đã làm được gì), difficulty (con còn vướng ở đâu), "
    "next_step (trong kỳ tới con cần làm gì) — mỗi trường một câu, tối đa 200 ký tự; "
    "note (tối đa 3 câu tổng kết thêm cho phụ huynh)."
)


def _document_lines(evidence):
    documents = evidence.get("documents") or []
    if not documents:
        return []
    return ["Tài liệu của trung tâm liên quan:"] + [f"- [{item['source']} › {item['heading']}] {item['text']}"
                                                  for item in documents]


def build_prompt(lesson, student, evidence):
    rubric = retrieve_rubric(evidence)
    lines = [f"Buổi học ngày {lesson.date:%d/%m/%Y}" + (f", nội dung: {lesson.topic}." if lesson.topic else ".")]
    if evidence.get("profile"):
        lines.append(evidence["profile"])
    for key, item in evidence["criteria"].items():
        # Without data, only say so: the reason ("not linked to OJ") is for the tutor, not advice for parents.
        text = "không có dữ liệu" if item["level"] == "none" else item["text"]
        lines.append(f"- {item['label']} [{item['level_label']}]: {text}")
        if rubric[key]:
            lines.append(f"  Hướng dẫn của trung tâm: {rubric[key]}")
    lines += _document_lines(evidence)
    if evidence["partial"]:
        lines.append("Lưu ý: dữ liệu OJ chưa đầy đủ, hãy viết thận trọng.")
    return _anonymize("\n".join(lines), student)


def config(name, default=""):
    """Biến môi trường được ưu tiên. Nếu không có, đọc lại tệp .env mỗi lần để khỏi phải khởi động lại ERP."""
    return os.environ.get(name, "").strip() or read_env_file(settings.ENV_FILE).get(name, default)


def api_key():
    return config("GEMINI_API_KEY")


def _http_error_message(error, model):
    """Turn a Gemini HTTP error into a concrete next step for the tutor."""
    reasons, message, quotas = [], "", []
    try:
        detail = json.loads(error.read() or b"{}").get("error", {})
        reasons.append(detail.get("status", ""))
        reasons += [item.get("reason", "") for item in detail.get("details", []) if isinstance(item, dict)]
        message = str(detail.get("message", ""))[:200]
        quotas = [violation for item in detail.get("details", []) if isinstance(item, dict)
                  and "QuotaFailure" in str(item.get("@type", "")) for violation in item.get("violations", [])]
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    daily = next((quota for quota in quotas if "PerDay" in str(quota.get("quotaId", ""))), None)
    if error.code == 429 and daily:
        # Seen 11/12/2026: the free tier allows 20 requests a day for each model, counted per model.
        return (f"Đã hết lượt gọi Gemini miễn phí trong ngày của mô hình {model} (tối đa "
                f"{daily.get('quotaValue', '?')} lượt mỗi ngày). Hạn mức tính riêng cho từng mô hình: đổi "
                "GDG_GEMINI_MODEL trong tệp .env (ví dụ gemini-3.5-flash-lite), thử lại vào ngày mai, "
                "hoặc bật thanh toán trong Google AI Studio.")
    if error.code == 429 and quotas:
        return "Gọi Gemini quá dày trong một phút. Chờ khoảng một phút rồi thử lại."
    google = f" Google báo: {message}" if message else ""
    if "API_KEY_INVALID" in reasons or error.code == 401:
        # Since mid-2026 AI Studio issues keys that start with "AQ."; older keys start with "AIza".
        return ("Khóa Gemini không hợp lệ. Chép lại khóa trong Google AI Studio bằng nút sao chép, dán vào dòng "
                "GEMINI_API_KEY trong tệp .env, không để ký tự thừa phía trước (khóa mới bắt đầu bằng AQ.), rồi thử lại.")
    if error.code == 403:
        return "Khóa Gemini chưa được phép dùng Gemini API. Kiểm tra khóa và dự án trong Google AI Studio."
    if error.code == 404:
        return f"Không tìm thấy mô hình {model}. Kiểm tra dòng GDG_GEMINI_MODEL trong tệp .env.{google}"
    if error.code == 429:
        return "Đã hết hạn mức Gemini. Vui lòng thử lại sau."
    if error.code == 400:
        return f"Gemini từ chối yêu cầu. Kiểm tra khóa API và tên mô hình.{google}"
    return "Gemini đang gặp lỗi. Vui lòng thử lại sau."


def ask_gemini(prompt, system=SYSTEM, *, selection=False, schema=None, search=False):
    key = api_key()
    if not key:
        raise FeedbackError("Chưa cấu hình khóa Gemini (GEMINI_API_KEY trong tệp .env). Bạn vẫn có thể tự viết nhận xét.")
    model = config("GDG_GEMINI_MODEL", DEFAULT_MODEL)
    text = {"type": "STRING"}
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            # Thinking tokens count toward maxOutputTokens: with 800 the JSON came back cut off (11/12/2026).
            # A low thinking level keeps the draft at about 2 seconds instead of 8.
            "temperature": 0.4, "maxOutputTokens": 4096, "thinkingConfig": {"thinkingLevel": "low"},
            "responseMimeType": "application/json",
            "responseSchema": {"type": "OBJECT", "required": [*LINES, "note"],
                               "properties": {name: text for name in (*LINES, "note")}},
        },
    }
    if selection:
        body["generationConfig"].update(temperature=0, responseSchema={
            "type": "OBJECT", "required": ["codes"],
            "properties": {"codes": {"type": "ARRAY", "items": text}},
        })
    if schema is not None:
        body["generationConfig"].update(temperature=0, responseSchema=schema)
    if search:
        body["tools"] = [{"google_search": {}}]
        body["generationConfig"].pop("responseMimeType")
        body["generationConfig"].pop("responseSchema")
    request = Request(GEMINI_URL.format(model=quote(model, safe="-._")), data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urlopen(request, timeout=4 if selection else TIMEOUT) as response:
            data = json.load(response)
        candidate = data["candidates"][0]
        if candidate.get("finishReason") == "MAX_TOKENS":
            raise FeedbackError("Gemini dừng trước khi viết xong bản nháp. Vui lòng thử lại.")
        content = "".join(part.get("text", "") for part in candidate["content"]["parts"]
                          if not part.get("thought"))
        if search:
            metadata = candidate.get("groundingMetadata", {})
            sources = {}
            for chunk in metadata.get("groundingChunks", []):
                web = chunk.get("web", {})
                url = web.get("uri", "")
                if isinstance(url, str) and url.startswith("https://"):
                    sources[url] = str(web.get("title") or "Nguồn tham khảo")[:160]
            if not sources or not content.strip():
                raise FeedbackError("Gemini chưa tìm thấy nguồn đối chiếu. Hãy tra kho hoặc nhập tài liệu.")
            return {"summary": content[:4800], "sources": sources,
                    "suggestions": metadata.get("searchEntryPoint", {}).get("renderedContent", "")}
        draft = json.loads(content)
    except HTTPError as error:
        raise FeedbackError(_http_error_message(error, model)) from error
    except (OSError, HTTPException) as error:
        if isinstance(error, TimeoutError) or isinstance(getattr(error, "reason", None), TimeoutError):
            raise FeedbackError(f"Gemini trả lời quá lâu (hơn {TIMEOUT} giây). Thử lại, hoặc đổi GDG_GEMINI_MODEL "
                                "trong tệp .env sang mô hình nhanh hơn.") from error
        raise FeedbackError("Chưa kết nối được Gemini. Kiểm tra mạng rồi thử lại.") from error
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        raise FeedbackError("Gemini trả về nội dung không hợp lệ. Vui lòng thử lại.") from error
    if schema is not None:
        if not isinstance(draft, dict):
            raise FeedbackError("Chưa nhận được kết quả hợp lệ từ Gemini.")
        return draft
    if selection:
        codes = draft.get("codes") if isinstance(draft, dict) else None
        if not isinstance(codes, list) or not all(isinstance(c, str) for c in codes):
            raise FeedbackError("Mã nhận xét không hợp lệ.")
        return codes
    if not isinstance(draft, dict) or not all(isinstance(draft.get(k), str) for k in (*LINES, "note")):
        raise FeedbackError("Gemini trả về nội dung không hợp lệ. Vui lòng thử lại.")
    result = {k: draft[k].strip()[:240] for k in LINES}
    result["tutor_note"] = draft["note"].strip()[:2000]
    return result


@allow("admin", TUTOR)
def lesson_feedback(request, pk, student_id):
    lesson = get_object_or_404(lessons_for(request.user).select_related("classroom"), pk=pk)
    mark = get_object_or_404(marks_for(request.user).filter(lesson=lesson).select_related("student"),
                             student_id=student_id)
    if lesson.cancelled_at or mark.status == Attendance.PENDING:
        raise PermissionDenied
    student = mark.student
    record = LessonFeedback.objects.filter(lesson=lesson, student=student).first()
    evidence = collect_evidence(lesson, student)
    data = request.POST if request.method == "POST" else {}
    fields = {k: data.get(k, getattr(record, k, "")).strip() for k in (*LINES, "tutor_note")}
    ai_used = data.get("ai_used") == "1" or bool(record and record.ai_used)
    error, saved = "", ""
    action = data.get("action")
    if action == "generate":
        try:
            fields = ask_gemini(build_prompt(lesson, student, evidence))
            ai_used = True
        except FeedbackError as exc:
            error = str(exc)
    elif action in ("save", "publish"):
        if any(len(fields[k]) > 240 for k in LINES) or len(fields["tutor_note"]) > 2000:
            error = "Mỗi dòng tối đa 240 ký tự, nhận xét thêm tối đa 2.000 ký tự."
        elif action == "publish" and not all(fields[k] for k in LINES):
            error = "Hãy điền đủ ba dòng trước khi gửi phụ huynh."
        elif not any(fields.values()):
            error = "Hãy nhập nội dung trước khi lưu."
        else:
            record = record or LessonFeedback(lesson=lesson, student=student)
            for key, value in fields.items():
                setattr(record, key, value)
            record.author = request.user
            record.evidence = evidence
            record.ai_used = ai_used
            if action == "publish" and not record.published_at:
                record.published_at = timezone.now()
            record.save()
            saved = "Đã gửi nhận xét cho phụ huynh." if record.published_at else "Đã lưu bản nháp."
    elif request.method == "POST":
        error = "Thao tác không hợp lệ."
    return render(request, "lesson_feedback.html", {
        "title": "Nhận xét sau buổi học", "lesson": lesson, "student": student, "mark": mark,
        "evidence": evidence, "fields": fields, "ai_used": ai_used, "record": record,
        "error": error, "saved": saved, "has_key": bool(api_key()),
    }, status=400 if error and action != "generate" else 200)

