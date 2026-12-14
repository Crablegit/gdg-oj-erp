from datetime import timedelta

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .access import allow, classes_for
from .learning import LEVELS, MARKS, POINTS, TAGS, assess, assessments, attempts
from .models import LearningTopic, TopicReview, TUTOR
from .oj import OJError
from .practice import student_activity


@never_cache
@allow("admin", TUTOR)
@require_http_methods(["GET", "POST"])
def curriculum(request, pk):
    room = get_object_or_404(classes_for(request.user), pk=pk)
    today = timezone.localdate()
    students = room.enrollments.filter(joined_on__lte=today, left_on__isnull=True).select_related("student")
    topics = list(room.topics.all())
    data = request.POST if request.method == "POST" else request.GET
    selected = data.get("student", "")
    student = next((r.student for r in students if str(r.student_id) == selected), None)
    if selected and student is None:
        raise Http404
    error = notice = ""
    evidence = {}
    if student:
        account = getattr(student, "oj_account", None)
        if account:
            try:
                _, partial, _ = student_activity(student, account, today-timedelta(days=55), today, evidence)
                if partial or not evidence["meta"]:
                    notice = "Chưa có đủ dữ liệu phân loại từ OJ. Hãy kiểm tra quyền đọc và khóa đồng bộ."
                    evidence = {}
            except OJError:
                notice = "Chưa kết nối được OJ."
                evidence = {}
        else:
            notice = "Học sinh chưa liên kết tài khoản OJ."
    groups = attempts(evidence, today)
    rows = assessments(student, topics, groups, today) if student else []
    if request.method == "POST":
        code = data.get("code")
        if code not in TAGS:
            raise Http404
        if student:
            row = next((r for r in rows if r["topic"].code == code and r["topic"].taught), None)
            if not row:
                raise Http404
            override, reason = data.get("override", ""), data.get("reason", "").strip()
            mark = data.get("mark", "")
            if override not in ("", "master", "solid", "growing", "help", "unknown") or (
                    mark and mark not in {str(m) for m in MARKS}):
                raise Http404
            if (override and not reason) or len(reason) > 400:
                error = "Khi ghi đè, hãy nhập lý do từ 1 đến 400 ký tự."
            else:
                review = TopicReview(topic=row["topic"], student=student, author=request.user,
                                     mark=int(mark) if mark else None, override=override, reason=reason if override else "")
                review.automatic = assess(review.topic, {**groups[1], **groups[0]}.values(), review, today)["auto"]
                review.save()
        else:
            target, position = data.get("target"), data.get("position", "")
            if target not in {str(p) for p in POINTS} or not position.isdecimal() or len(position)>2 or not 1 <= int(position) <= 99:
                error = "Chọn mức điểm và thứ tự từ 1 đến 99."
            else:
                LearningTopic.objects.update_or_create(classroom=room, code=code, defaults={
                    "position": int(position), "target": int(target), "taught": "taught" in data,
                    "published": "published" in data})
        if not error:
            messages.success(request, "Đã lưu thay đổi.")
            return redirect(request.path + (f"?student={student.pk}" if student else "") + "#" + code)
    for t in topics:
        t.title = TAGS[t.code]
    if student:
        history = TopicReview.objects.filter(topic__classroom=room, student=student).select_related("author", "topic")
        logs = {t.pk: [] for t in topics}
        for r in history:
            r.result = LEVELS[r.override or r.automatic]
            r.original = LEVELS[r.automatic]
            logs[r.topic_id].append(r)
        for r in rows:
            r["log"] = logs[r["topic"].pk]
    return render(request, "curriculum.html", dict(title="Kiến thức của lớp", classroom=room, topics=topics,
        available={k:v for k,v in TAGS.items() if k not in {t.code for t in topics}},
        points=POINTS, students=students, student=student, rows=rows, marks=MARKS, notice=notice, error=error,
        levels={k:v for k,v in LEVELS.items() if k != "new"}))
