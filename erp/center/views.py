from csv import writer
from datetime import date, timedelta
from uuid import UUID, uuid4

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.http import require_POST

from .access import ROLES, allow, classes_for, lessons_for, marks_for, role, students_for
from .billing import billing_period, closing_preview, completed_lessons, is_closed, ledger
from .classroom_ops import create_lessons, leave_enrollment, record_change, sync_enrollments, sync_roster, sync_upcoming, schedule_issue
from .forms import (AccountForm, AnnouncementForm, BulkLessonsForm, ClassroomForm, EnrollmentForm, LessonForm, ParentLinksForm,
                    PersonForm, TutorContactForm, TutorProvisionForm, WeeklySlots, ChangeLessonsForm)
from .models import (Announcement, Attendance, BillingAdjustment, BillingMonth, Classroom, Lesson, Payment, Person,
                     TutorPayout, PARENT, STUDENT, TUTOR)
from .practice import parent_dashboard

PEOPLE = {"students": (STUDENT, "Học sinh"), "parents": (PARENT, "Phụ huynh"), "tutors": (TUTOR, "Gia sư")}
WEEKDAYS = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")


def money(value):
    return f"{value:,}".replace(",", ".") + " đ"


def table(request, title, headers, rows, **context):
    return render(request, "table.html", dict(title=title, headers=headers, rows=rows, **context))


def editor(request, title, form, back, **context):
    return render(request, "edit.html", {"title": title, "form": form, "back": back, **context})


def row(cells, url="", action="Sửa"):
    return {"cells": cells, "url": url, "action": action}


@allow(*ROLES)
def dashboard(request):
    user = request.user
    if role(user) == PARENT:
        return parent_dashboard(request)
    now = timezone.localtime()
    today = now.date()
    lessons = lessons_for(user).filter(cancelled_at__isnull=True)
    anchor = parse_day(request.GET.get("day") or request.GET.get("week")) or today
    monday = anchor - timedelta(days=anchor.weekday())
    try:
        days = [monday + timedelta(days=i) for i in range(7)]
        prev, following = anchor - timedelta(weeks=1), anchor + timedelta(weeks=1)
    except OverflowError:
        raise Http404("Tuần không hợp lệ")
    show_all = request.GET.get("mine") != "1"
    scheduled = lessons.filter(date=anchor).select_related("classroom", "tutor")
    admin = user.is_superuser
    if admin and not show_all:
        scheduled = scheduled.filter(tutor__user=user)
    pending = lessons.filter(date__lte=today, marks__in=marks_for(user).filter(status=Attendance.PENDING)).distinct()
    active = classes_for(user).filter(state=Classroom.ACTIVE)
    if admin:
        receipts = Payment.objects.filter(date__year=today.year, date__month=today.month)
        charges, _ = ledger(user, today.replace(day=1))
        expiring = active.filter(end_date__range=(today, today + timedelta(days=14)))
        cards = [(f"Thu ròng đã ghi nhận ({today:%m/%Y})", money(sum(p.signed_amount for p in receipts)), "/accounting/", "wallet", "blue"),
                 ("Lớp đang hoạt động", active.count(), "/classes/?state=active", "book", "green"),
                 ("Hóa đơn chưa thu", sum(row[3] > row[4] for row in charges.values()), "/fees/?status=due", "card", "red"),
                 ("Lớp sắp hết hạn (≤14 ngày)", expiring.count(), "/classes/?expiry=soon", "alert", "neutral")]
    else:
        cards = [("Lớp đang hoạt động", active.count(), "/classes/", "book", "blue"),
                 ("Buổi học hôm nay", lessons.filter(date=today).count(), "/lessons/?date=" + today.isoformat(), "calendar", "green"),
                 ("Buổi cần điểm danh", pending.count(), "/attendance/?status=pending", "clock", "neutral")]
    internal = admin or role(user) == TUTOR
    return render(request, "dashboard.html", {"title": "Trang chủ", "cards": cards, "today": today, "now": now.time(), "internal": internal,
                  "week": zip(WEEKDAYS, days), "selected_day": anchor, "show_all": show_all, "scheduled": lesson_rows(user, scheduled),
                  "previous_week": prev, "next_week": following, "announcements": Announcement.objects.all()[:5] if internal else ()})


@allow("admin")
@transaction.atomic
def announcement_create(request):
    form = AnnouncementForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        announcement = form.save(commit=False)
        announcement.author = request.user
        announcement.save()
        messages.success(request, "Đã gửi thông báo.")
        return redirect("home")
    return editor(request, "Tạo thông báo mới", form, "/")


def parse_day(value):
    if value:
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise Http404("Ngày không hợp lệ")


@allow(*ROLES)
def people(request, section):
    kind, title = PEOPLE[section]
    if kind != STUDENT and role(request.user) != "admin":
        raise PermissionDenied
    qs = students_for(request.user) if kind == STUDENT else Person.objects.filter(kind=kind)
    search = request.GET.get("q", "").strip()
    if search:
        contacts = Q(name__icontains=search) | Q(phone__icontains=search) | Q(email__icontains=search)
        if kind == STUDENT and request.user.is_superuser:
            contacts |= Q(parents__name__icontains=search) | Q(parents__phone__icontains=search)
        qs = qs.filter(contacts).distinct()
    admin = request.user.is_superuser
    if kind == STUDENT:
        qs = qs.annotate(
            active_enrollments=Count("enrollments", filter=Q(enrollments__left_on__isnull=True,
                                                            enrollments__classroom__state=Classroom.ACTIVE), distinct=True),
            current_enrollments=Count("enrollments", filter=Q(enrollments__left_on__isnull=True), distinct=True),
            enrollment_count=Count("enrollments", distinct=True),
        )
        state = request.GET.get("state", "")
        if state == "active":
            qs = qs.filter(active_enrollments__gt=0)
        elif state == "paused":
            qs = qs.filter(active_enrollments=0, current_enrollments__gt=0)
        elif state == "left":
            qs = qs.filter(current_enrollments=0, enrollment_count__gt=0)
        unpaid = admin and request.GET.get("fee") == "due"
        if unpaid:
            result, _ = ledger(request.user, timezone.localdate().replace(day=1))
            qs = qs.filter(pk__in={sid for (sid, _), record in result.items() if record[3] > record[4]})
        if admin:
            qs = qs.prefetch_related("parents")
        return render(request, "student_list.html", {"title": "Quản lý Học Sinh", "q": search, "state": state,
                      "unpaid": unpaid, "page": Paginator(qs.order_by("name", "pk"), 20).get_page(request.GET.get("page"))})
    if kind == TUTOR:
        return render(request, "tutor_list.html", {"title": "Quản lý Gia Sư", "q": search, "tutors": qs.select_related("user"),
                      "provision": TutorProvisionForm()})
    headers = ["Họ và tên", "Mã hồ sơ", "Điện thoại", "Email"]
    rows = []
    for p in qs:
        cells = [p.name, f"#{p.pk}", p.phone or "—", p.email or "—"]
        rows.append(row(cells, f"/{section}/{p.pk}/profile/", "Xem hồ sơ"))
    return table(request, title, headers, rows, search=True, q=search, search_label="Tìm theo tên, điện thoại hoặc email",
                 add=f"/{section}/new/" if admin else "", add_label="Thêm "+title.lower())


@allow("admin")
@transaction.atomic
def person_edit(request, section, pk=None):
    kind, label = PEOPLE[section]
    person = get_object_or_404(Person, kind=kind, pk=pk) if pk else None
    form = PersonForm(request.POST if request.method == "POST" else None,
                      request.FILES if request.method == "POST" else None, instance=person, kind=kind)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Đã lưu hồ sơ.")
        return redirect("/"+section+"/")
    return editor(request, ("Sửa " if pk else "Thêm ")+label.lower(), form, "/"+section+"/")


@allow("admin")
@require_POST
@transaction.atomic
def tutor_provision(request):
    form = TutorProvisionForm(request.POST)
    if form.is_valid():
        data = form.cleaned_data
        account = User.objects.create_user(username=data["email"], email=data["email"], password=data["password"])
        Person.objects.create(kind=TUTOR, name=data["name"], email=data["email"], user=account)
        messages.success(request, "Đã tạo hồ sơ và tài khoản gia sư.")
        return redirect("/tutors/")
    return render(request, "tutor_list.html", {"title": "Quản lý Gia Sư", "tutors": Person.objects.filter(kind=TUTOR).select_related("user"),
                  "provision": form}, status=400)


@allow(*ROLES)
def person_profile(request, section, pk):
    if section not in PEOPLE:
        raise Http404()
    kind, label = PEOPLE[section]
    viewer = role(request.user)
    profiles = Person.objects.filter(kind=kind)
    if kind == STUDENT:
        profiles = students_for(request.user)
    elif viewer != "admin":
        profiles = profiles.filter(user=request.user)
    person = get_object_or_404(profiles, pk=pk)
    context = {"title": person.name, "profile": person, "label": label, "section": section}
    if kind == STUDENT:
        context["enrollments"] = person.enrollments.filter(classroom__in=classes_for(request.user)).select_related("classroom")
        context["marks"] = marks_for(request.user).filter(student=person).select_related("lesson__classroom").order_by("-lesson__date")[:15]
        if viewer in ("admin", PARENT, STUDENT):
            context["transactions"] = person.payment_set.select_related("classroom").order_by("-date", "-pk")[:15]
    elif kind == TUTOR:
        lessons = person.assigned_lessons.filter(cancelled_at__isnull=True)
        context["teaching"] = Classroom.objects.filter(Q(tutor=person) | Q(lessons__in=lessons)).distinct()
        context["payouts"] = person.tutorpayout_set.order_by("-date", "-pk")[:15]
    else:
        context["children"] = person.children.all()
    return render(request, "person_profile.html", context)


@allow(TUTOR)
def own_profile(request):
    return redirect("person_profile", section="tutors", pk=request.user.person.pk)


@allow("admin", TUTOR, PARENT, STUDENT)
def tutor_avatar(request, pk):
    tutors = Person.objects.filter(kind=TUTOR, avatar__isnull=False).only("avatar")
    if role(request.user) in (PARENT, STUDENT):
        students = students_for(request.user)
        tutors = tutors.filter(Q(teaching__enrollments__student__in=students,
                                 teaching__enrollments__left_on__isnull=True,
                                 teaching__state=Classroom.ACTIVE) |
                                Q(assigned_lessons__marks__student__in=students,
                                  assigned_lessons__cancelled_at__isnull=True)).distinct()
    elif not request.user.is_superuser:
        tutors = tutors.filter(user=request.user)
    tutor = get_object_or_404(tutors, pk=pk)
    response = HttpResponse(bytes(tutor.avatar), content_type="image/webp")
    response["Cache-Control"] = "private, no-store"
    return response


@allow(TUTOR)
@transaction.atomic
def tutor_contact(request):
    form = TutorContactForm(request.POST if request.method == "POST" else None,
                            request.FILES if request.method == "POST" else None, instance=request.user.person)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Đã lưu hồ sơ gia sư.")
        return redirect("own_profile")
    return editor(request, "Sửa hồ sơ gia sư", form, "/profile/")


@allow("admin")
@transaction.atomic
def parent_links(request, pk):
    parent = get_object_or_404(Person, pk=pk, kind=PARENT)
    back = f"/parents/{pk}/profile/"
    form = ParentLinksForm(request.POST if request.method == "POST" else None,
                           initial={"children": parent.children.all()})
    if request.method == "POST" and form.is_valid():
        parent.children.set(form.cleaned_data["children"])
        messages.success(request, "Đã lưu liên kết học sinh.")
        return redirect(back)
    return editor(request, f"Liên kết học sinh · {parent.name}", form, back)


@allow(*ROLES)
def classes(request):
    qs = classes_for(request.user).select_related("tutor")
    search = request.GET.get("q", "").strip()
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(program__icontains=search) | Q(tutor__name__icontains=search))
    state = request.GET.get("state", "")
    if state in dict(Classroom.STATES):
        qs = qs.filter(state=state)
    expiring = request.GET.get("expiry") == "soon"
    if expiring:
        today = timezone.localdate()
        qs = qs.filter(state=Classroom.ACTIVE, end_date__range=(today, today + timedelta(days=14)))
    program = request.GET.get("program", "")
    if program:
        qs = qs.filter(program=program)
    programs = classes_for(request.user).exclude(program="").order_by("program").values_list("program", flat=True).distinct()
    pages = Paginator(qs, 20).get_page(request.GET.get("page"))
    return render(request, "class_list.html", {"title": "Quản lý Lớp Học" if request.user.is_superuser else "Lớp giảng dạy",
                  "page": pages, "q": search, "state": state, "states": Classroom.STATES, "program": program,
                  "programs": programs, "expiring": expiring})


@allow(*ROLES)
def class_detail(request, pk):
    c = get_object_or_404(classes_for(request.user).select_related("tutor"), pk=pk)
    visible = c.students.filter(pk__in=students_for(request.user))
    sessions = lessons_for(request.user).filter(classroom=c).select_related("tutor")
    tab = request.GET.get("tab", "overview")
    if tab not in ("overview", "students", "sessions", "history") or tab == "history" and not request.user.is_superuser:
        raise Http404()
    admin = request.user.is_superuser
    roster_filter = request.GET.get("state", "current")
    enrollments = c.enrollments.select_related("student")
    if roster_filter == "left":
        enrollments = enrollments.filter(left_on__isnull=False)
    elif roster_filter != "all":
        enrollments = enrollments.filter(left_on__isnull=True)
    export = request.GET.get("export")
    if export:
        if not admin:
            raise PermissionDenied()
        if export == "roster":
            return download_csv(f"lop-{pk}-hoc-sinh.csv", ("Học sinh", "Ngày ghi danh", "Ngày kết thúc", "Học phí riêng"),
                                ((r.student.name, r.joined_on, r.left_on or "", r.rate) for r in enrollments))
        if export == "sessions":
            return download_csv(f"lop-{pk}-buoi-hoc.csv", ("Ngày học", "Bắt đầu", "Kết thúc", "Gia sư", "Nội dung", "Lý do hủy"),
                                ((s.date, s.start, s.end, s.tutor.name, s.topic, s.cancellation_reason) for s in sessions))
        raise Http404()
    return render(request, "class_detail.html", {"title": c.name, "classroom": c, "tab": tab, "students": visible,
                  "sessions": lesson_rows(request.user, sessions.order_by("-date", "-start")) if tab in ("overview", "sessions") else (),
                  "enrollments": enrollments if admin and tab in ("overview", "students") else (), "roster_filter": roster_filter,
                  "changes": c.changes.select_related("actor")[:100] if admin and tab in ("overview", "history") else (),
                  "enrollment_form": EnrollmentForm(classroom=c) if admin and tab == "overview" and c.state == Classroom.ACTIVE else None,
                  "schedule_form": LessonForm(initial={"date": timezone.localdate()})
                  if (admin or role(request.user) == TUTOR) and tab == "overview" and c.state == Classroom.ACTIVE else None,
                  "class_states": Classroom.STATES,
                  "today": timezone.localdate(), "student_count": visible.count(), "session_count": sessions.count(), "rate": money(c.rate),
                  "tutor_fee": money(c.tutor_fee) if c.tutor_fee is not None else "Chưa đặt"})


@allow("admin")
@transaction.atomic
def class_edit(request, pk=None):
    classroom = get_object_or_404(Classroom, pk=pk) if pk else None
    tracked = ("name", "program", "teaching_format", "tutor", "rate", "tutor_fee", "end_date")
    before = {field: getattr(classroom, field) for field in tracked} if classroom else {}
    form = ClassroomForm(request.POST if request.method == "POST" else None, instance=classroom)
    if request.method == "POST" and form.is_valid():
        c = form.save()
        if not pk:
            record_change(c, request.user, f"Tạo lớp {c.name}.")
        else:
            changes = [
                f'{c._meta.get_field(field).verbose_name.capitalize()}: {before[field] if before[field] is not None else "Chưa đặt"} → '
                f'{getattr(c, field) if getattr(c, field) is not None else "Chưa đặt"}'
                for field in tracked if field in form.changed_data
            ]
            if changes:
                record_change(c, request.user, "\n".join(changes))
        if not pk or "students" in form.changed_data:
            sync_enrollments(c, request.user)
        updates = {"rate", "tutor", "tutor_fee"}.intersection(form.changed_data)
        if updates or "students" in form.changed_data:
            sync_upcoming(c, snapshot_fields=updates, roster_changed="students" in form.changed_data)
        messages.success(request, "Đã lưu lớp học.")
        return redirect("class_detail", pk=c.pk)
    return editor(request, "Sửa lớp" if pk else "Tạo lớp", form, "/classes/")


@allow("admin")
@transaction.atomic
def enroll(request, pk, enrollment_id=None):
    classroom = get_object_or_404(Classroom, pk=pk)
    enrollment = get_object_or_404(classroom.enrollments, pk=enrollment_id, left_on__isnull=True) if enrollment_id else None
    back = f"/classes/{pk}/?tab=students"
    if not enrollment and classroom.state != Classroom.ACTIVE:
        raise PermissionDenied("Chỉ ghi danh thêm cho lớp đang hoạt động.")
    if request.method == "POST" and enrollment and request.POST.get("action") == "leave":
        leave_enrollment(enrollment, request.user)
        sync_upcoming(classroom, roster_changed=True)
        messages.success(request, "Đã kết thúc ghi danh.")
        return redirect(back)
    old_rate = enrollment.rate if enrollment else None
    form = EnrollmentForm(request.POST if request.method == "POST" else None, classroom=classroom, instance=enrollment)
    if request.method == "POST" and form.is_valid():
        record = form.save(commit=False)
        record.classroom = classroom
        if not enrollment:
            record.joined_on = timezone.localdate()
        record.save()
        if not enrollment:
            classroom.students.add(record.student)
            record_change(classroom, request.user, f"Ghi danh {record.student.name}.")
        if record.rate != old_rate:
            previous = money(old_rate) if old_rate is not None else "mặc định"
            next_rate = money(record.rate) if record.rate is not None else "mặc định"
            record_change(classroom, request.user, f"Học phí của {record.student.name}: {previous} → {next_rate}.")
        sync_upcoming(classroom, roster_changed=True)
        messages.success(request, "Đã lưu ghi danh.")
        return redirect(back)
    return render(request, "enrollment.html", {"title": "Sửa ghi danh" if enrollment else "Ghi danh học sinh",
                  "form": form, "back": back, "classroom": classroom, "enrollment": enrollment})


@allow("admin")
@require_POST
@transaction.atomic
def class_state(request, pk):
    classroom = get_object_or_404(Classroom, pk=pk)
    state = request.POST.get("state")
    if state not in dict(Classroom.STATES):
        raise Http404()
    if state == Classroom.ARCHIVED and classroom.lessons.filter(date__gte=timezone.localdate(),
                                                               cancelled_at__isnull=True, roll_started=False).exists():
        messages.error(request, "Xử lý các buổi đã lên lịch trước khi lưu trữ lớp.")
    elif state != classroom.state:
        before = classroom.get_state_display()
        classroom.state = state
        classroom.save(update_fields=["state"])
        record_change(classroom, request.user, f"Trạng thái: {before} → {classroom.get_state_display()}.")
        messages.success(request, "Đã cập nhật trạng thái lớp.")
    return redirect("class_detail", pk=pk)


@allow(*ROLES)
def lessons(request, attendance=False):
    qs = lessons_for(request.user).select_related("classroom", "tutor")
    day = request.GET.get("date", "")
    selected = request.GET.get("classroom", "")
    state = request.GET.get("status", "")
    relevant_classes = Classroom.objects.filter(lessons__in=lessons_for(request.user)).distinct()
    if day:
        qs = qs.filter(date=parse_day(day))
    if selected:
        if not selected.isdecimal() or len(selected) > 18:
            raise Http404("Lớp không hợp lệ")
        qs = qs.filter(classroom_id=selected)
    accessible_marks = marks_for(request.user)
    if state == "pending":
        qs = qs.filter(cancelled_at__isnull=True, date__lte=timezone.localdate(), marks__in=accessible_marks.filter(status="")).distinct()
    elif state == "complete":
        qs = qs.filter(cancelled_at__isnull=True, marks__in=accessible_marks).exclude(marks__in=accessible_marks.filter(status="")).distinct()
    elif state == "upcoming":
        qs = qs.filter(cancelled_at__isnull=True, date__gt=timezone.localdate())
    elif state == "cancelled":
        qs = qs.filter(cancelled_at__isnull=False)
    if attendance:
        qs = qs.order_by("-date", "start")
    return render(request, "schedule.html", {"title": "Điểm danh" if attendance else "Lịch học",
                  "sessions": lesson_rows(request.user, qs), "day": day, "state": state, "classroom_id": selected,
                  "classes": relevant_classes, "attendance": attendance, "today": timezone.localdate()})


def lesson_rows(user, lessons):
    eligible = Q(marks__in=marks_for(user))
    return lessons.annotate(roster_size=Count("marks", filter=eligible, distinct=True),
                            marked=Count("marks", filter=eligible & ~Q(marks__status=""), distinct=True))


@allow("admin", TUTOR)
@transaction.atomic
def lesson_edit(request, pk=None):
    lesson = get_object_or_404(lessons_for(request.user), pk=pk) if pk else None
    if lesson and (lesson.cancelled_at or is_closed(lesson.date)):
        if request.method == "POST":
            raise PermissionDenied("Kỳ học phí đã chốt.")
        return redirect("rollcall", pk=pk)
    selected = request.GET.get("classroom", "")
    initial = {"classroom": int(selected)} if selected.isdecimal() and len(selected) <= 18 else {}
    form = LessonForm(request.POST if request.method == "POST" else None, instance=lesson, initial=initial)
    if role(request.user) == TUTOR:
        if lesson and lesson.classroom.tutor_id != request.user.person.pk:
            raise PermissionDenied
        form.fields.pop("tutor_fee", None)
        form.fields["classroom"].queryset = Classroom.objects.filter(tutor=request.user.person, state=Classroom.ACTIVE)

    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        if pk:
            obj.version += 1
            obj.save()
            messages.success(request, "Đã lưu buổi học.")
            return redirect("rollcall", pk=pk)
        sessions = create_lessons(obj.classroom, form.slots, obj.topic)
        messages.success(request, f"Đã lên lịch {len(sessions)} buổi học.")
        if len(sessions) == 1:
            return redirect("rollcall", pk=sessions[0].pk)
        return redirect(f"/classes/{obj.classroom_id}/?tab=sessions")
    bulk_url = None if pk else "/lessons/bulk/" + (f"?classroom={initial['classroom']}" if initial else "")
    return editor(request, "Sửa buổi học" if pk else "Thêm buổi lẻ", form, "/lessons/", bulk_url=bulk_url)


@allow("admin", TUTOR)
@transaction.atomic
def bulk_lessons(request):
    selected = request.GET.get("classroom", "")
    classroom = None
    if selected.isdecimal() and len(selected) <= 18:
        classroom = get_object_or_404(classes_for(request.user), pk=int(selected), state=Classroom.ACTIVE)
    data = request.POST if request.method == "POST" else None
    form = BulkLessonsForm(data, initial={"classroom": classroom, "date_from": timezone.localdate()})
    if role(request.user) == TUTOR:
        form.fields["classroom"].queryset = Classroom.objects.filter(tutor=request.user.person, state=Classroom.ACTIVE)
    if classroom:
        form.fields["classroom"].disabled = True
    weekly = WeeklySlots(data, prefix="slots")
    if request.method == "POST" and form.is_valid() and weekly.is_valid():
        active_slots = [slot for slot in weekly.cleaned_data if slot and not slot.get("DELETE")]
        try:
            slots = form.scheduled_slots(active_slots)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            classroom = form.cleaned_data["classroom"]
            create_lessons(classroom, slots, form.cleaned_data["topic"])
            messages.success(request, f"Đã lên lịch {len(slots)} buổi học.")
            return redirect(f"/classes/{classroom.pk}/?tab=sessions")
    back = f"/classes/{classroom.pk}/" if classroom else "/lessons/"
    return render(request, "bulk_lessons.html", {"title": "Thêm Loạt Lịch Cố Định", "form": form, "weekly": weekly, "back": back})


@allow("admin", TUTOR)
@transaction.atomic
def change_lessons(request, pk):
    classroom = get_object_or_404(classes_for(request.user), pk=pk, state=Classroom.ACTIVE)
    now = timezone.localtime()
    available = lessons_for(request.user).filter(classroom=classroom, cancelled_at__isnull=True, roll_started=False).filter(
        Q(date__gt=now.date()) | Q(date=now.date(), start__gt=now.time())).exclude(
        marks__status__in=[Attendance.PRESENT, Attendance.EXCUSED, Attendance.ABSENT])
    for month in BillingMonth.objects.values_list("month", flat=True):
        available = available.exclude(date__year=month.year, date__month=month.month)
    available = available.filter(tutor=classroom.tutor)
    form = ChangeLessonsForm(request.POST if request.method == "POST" else None)
    form.fields["lessons"].queryset = available
    if request.method == "POST" and form.is_valid():
        selected = list(form.cleaned_data["lessons"])
        if form.cleaned_data["action"] == "edit":
            slots = [(lesson.date, form.cleaned_data["start"] or lesson.start,
                      form.cleaned_data["end"] or lesson.end) for lesson in selected]
            issue = schedule_issue(classroom, slots, excluded_ids=[lesson.pk for lesson in selected])
            if issue:
                form.add_error(None, issue[1])
        if not form.errors:
            for lesson in selected:
                if form.cleaned_data["action"] == "cancel":
                    lesson.cancelled_at = timezone.now()
                    lesson.cancelled_by = request.user
                    lesson.cancellation_reason = form.cleaned_data["reason"]
                else:
                    lesson.start = form.cleaned_data["start"] or lesson.start
                    lesson.end = form.cleaned_data["end"] or lesson.end
                    lesson.topic = form.cleaned_data["topic"] or lesson.topic
                lesson.version += 1
                lesson.save()
            record_change(classroom, request.user, f"Cập nhật {len(selected)} buổi: " +
                          ", ".join(f"{lesson.date:%d/%m/%Y}" for lesson in selected))
            messages.success(request, f"Đã cập nhật {len(selected)} buổi học.")
            return redirect("class_detail", pk=pk)
    return editor(request, "Cập nhật các buổi sắp học", form, f"/classes/{pk}/")


@allow("admin", TUTOR)
@require_POST
@transaction.atomic
def cancel_lesson(request, pk):
    lesson = get_object_or_404(lessons_for(request.user), pk=pk)
    if role(request.user) == TUTOR and lesson.classroom.tutor_id != request.user.person.pk:
        raise PermissionDenied
    reason = request.POST.get("reason", "").strip()
    if lesson.cancelled_at:
        messages.info(request, "Buổi học đã hủy.")
    elif is_closed(lesson.date) or lesson.roll_started or lesson.marks.exclude(status=Attendance.PENDING).exists():
        messages.error(request, "Buổi đã điểm danh hoặc thuộc kỳ đã chốt không thể hủy bằng thao tác này.")
    elif not 1 <= len(reason) <= 160:
        messages.error(request, "Nhập lý do hủy buổi học, tối đa 160 ký tự.")
    else:
        lesson.cancelled_at = timezone.now()
        lesson.cancelled_by = request.user
        lesson.cancellation_reason = reason
        lesson.version += 1
        lesson.save(update_fields=["cancelled_at", "cancelled_by", "cancellation_reason", "version"])
        record_change(lesson.classroom, request.user, f"Hủy buổi {lesson.date:%d/%m/%Y} lúc {lesson.start:%H:%M}. {reason}")
        messages.success(request, "Đã hủy buổi học.")
    return redirect("rollcall", pk=pk)


@allow(*ROLES)
def rollcall(request, pk):
    with transaction.atomic():
        lesson = get_object_or_404(lessons_for(request.user).select_related("classroom", "tutor"), pk=pk)
        marks = list(marks_for(request.user).filter(lesson=lesson).select_related("student").order_by("student__name", "pk"))
        closed = is_closed(lesson.date)
        can_edit = role(request.user) in ("admin", TUTOR) and lesson.date <= timezone.localdate() and not closed and not lesson.cancelled_at
        error = ""
        if request.method == "POST":
            if not can_edit:
                raise PermissionDenied
            if request.POST.get("version") != str(lesson.version):
                error = "Danh sách đã thay đổi. Vui lòng kiểm tra bản mới và lưu lại."
            elif request.POST.get("action") == "load_roster":
                if not request.user.is_superuser or lesson.roll_started or marks:
                    raise PermissionDenied()
                sync_roster(lesson)
                lesson.version += 1
                lesson.save(update_fields=["version"])
                messages.info(request, "Đã lấy danh sách hiện tại. Kiểm tra học sinh trước khi lưu điểm danh.")
                return redirect("rollcall", pk=pk)
            elif any(request.POST.get(f"mark_{m.pk}") not in dict(Attendance.CHOICES) for m in marks):
                error = "Cần chọn trạng thái hợp lệ cho từng học sinh."
            elif any(len(request.POST.get(f"note_{m.pk}", "").strip()) > 160 for m in marks):
                error = "Ghi chú điểm danh tối đa 160 ký tự."
            else:
                for m in marks:
                    m.status = request.POST[f"mark_{m.pk}"]
                    m.note = request.POST.get(f"note_{m.pk}", m.note).strip()
                Attendance.objects.bulk_update(marks, ["status", "note"])
                lesson.version += 1
                lesson.roll_started = lesson.roll_started or any(m.status for m in marks)
                lesson.save(update_fields=["version", "roll_started"])
                messages.success(request, "Đã lưu điểm danh và cập nhật học phí.")
                return redirect("rollcall", pk=pk)
    sent = set(lesson.feedback.filter(published_at__isnull=False).values_list("student_id", flat=True))
    return render(request, "rollcall.html", {"title": "Điểm danh", "lesson": lesson, "marks": marks, "sent": sent,
                  "choices": Attendance.CHOICES, "can_edit": can_edit, "error": error, "closed": closed,
                  "can_manage": request.user.is_superuser or role(request.user) == TUTOR and lesson.classroom.tutor_id == request.user.person.pk},
                  status=409 if error else 200)


@allow("admin", PARENT, STUDENT)
@transaction.atomic
def fees(request):
    month = billing_period(request.GET.get("month", timezone.localdate().strftime("%Y-%m")))
    result, receipts = ledger(request.user, month)
    state = request.GET.get("status", "")
    rows = []
    export_rows = []
    for (sid, cid), (student, classroom, count, total, paid) in sorted(result.items(), key=lambda item:item[1][:2]):
        balance = total-paid
        status = "credit" if balance < 0 else "due" if balance else "paid"
        if state and state != status:
            continue
        export_rows.append((student, classroom, count, total, paid, balance))
        rows.append({"sid": sid, "cid": cid, "student": student, "classroom": classroom, "count": count,
                     "total": money(total), "paid": money(paid), "balance": money(abs(balance)),
                     "credit": balance < 0, "due": balance > 0, "ref": uuid4(), "limit": max(0, balance),
                     "adjustment_ref": uuid4(), "refund_ref": uuid4(), "refundable": max(0, paid)})
    if request.GET.get("export") == "csv":
        if not request.user.is_superuser:
            raise PermissionDenied()
        return download_csv(f"hoc-phi-{month:%Y-%m}.csv", ("Học sinh", "Lớp", "Số buổi", "Phải thu", "Đã thu ròng", "Còn thiếu/Dư"), export_rows)
    history = [(p.date, p.student, p.classroom, p.get_kind_display(), money(p.signed_amount), p.note)
               for p in receipts.order_by("-date", "-pk")]
    period = BillingMonth.objects.filter(pk=month).select_related("closed_by").first()
    admin = request.user.is_superuser
    reason, preview = closing_preview(month) if admin and not period else ("", "")
    summary = [("Phải thu", money(sum(r[3] for r in result.values()))),
               ("Đã thu", money(sum(r[4] for r in result.values()))),
               ("Còn phải thu", money(sum(max(0, r[3]-r[4]) for r in result.values()))),
               ("Số dư", money(sum(max(0, r[4]-r[3]) for r in result.values())))]
    adjustments = BillingAdjustment.objects.filter(period=period).select_related("student", "classroom", "created_by")
    return render(request, "fees.html", {"title": "Học phí", "month": month.strftime("%Y-%m"), "rows": rows,
                  "period": period, "state": state, "summary": summary, "preview": preview, "close_reason": reason,
                  "adjustments": adjustments.order_by("-created_at") if admin and period else (),
                  "history": history, "today": timezone.localdate()})


@allow("admin")
@transaction.atomic
def accounting(request):
    month = billing_period(request.GET.get("month", timezone.localdate().strftime("%Y-%m")))
    historical = request.GET.get("mode") == "historical"
    periods = list(BillingMonth.objects.order_by("-month")) if historical else ()
    if periods and not request.GET.get("month"):
        month = periods[0].month
    entries, _ = ledger(request.user, month)
    receivable = sum(row[3] for row in entries.values())
    net_collected = sum(row[4] for row in entries.values())
    outstanding = sum(max(0, row[3] - row[4]) for row in entries.values())
    lessons = completed_lessons(month)
    earned = lessons.aggregate(total=Sum("tutor_fee"))["total"] or 0
    paid = TutorPayout.objects.filter(period_id=month).aggregate(total=Sum("amount"))["total"] or 0
    rows = [("Học phí phải thu", money(receivable)), ("Học phí đã thu ròng", money(net_collected)),
            ("Còn phải thu", money(outstanding)), ("Thù lao đã xác nhận", money(earned)),
            ("Thù lao đã chi", money(paid)), ("Dòng tiền ròng", money(net_collected - paid))]
    badges = [("Học phí thu vào", money(net_collected)), ("Lương Gia sư", money(earned)),
              ("Dòng tiền ròng", money(net_collected - paid))]
    return render(request, "accounting.html", {"title": "Kế toán & Học phí", "month": f"{month:%Y-%m}", "summary": rows,
                  "finance_cards": badges, "historical": historical, "periods": periods,
                  "closed": is_closed(month), "missing": lessons.filter(tutor_fee__isnull=True).count()})


@allow("admin")
@require_POST
@transaction.atomic
def close_month(request):
    month = billing_period(request.POST.get("month", ""))
    if is_closed(month):
        messages.info(request, "Kỳ học phí đã được chốt.")
    else:
        reason, preview = closing_preview(month)
        if reason:
            messages.error(request, reason)
        elif request.POST.get("confirm") != "yes" or not constant_time_compare(request.POST.get("preview", ""), preview):
            messages.error(request, "Dữ liệu xem trước đã thay đổi. Kiểm tra lại trước khi chốt kỳ.")
        else:
            BillingMonth.objects.create(month=month, closed_by=request.user)
            messages.success(request, "Đã chốt kỳ học phí.")
    return redirect(f"/fees/?month={month:%Y-%m}")


@allow("admin")
@require_POST
@transaction.atomic
def adjust_fee(request):
    month = billing_period(request.POST.get("month", ""))
    period = get_object_or_404(BillingMonth, pk=month)
    try:
        sid, cid, amount = (int(request.POST[key]) for key in ("sid", "cid", "amount"))
        reference = UUID(request.POST["ref"])
    except (ValueError, KeyError):
        raise Http404()
    reason = request.POST.get("reason", "").strip()
    old = BillingAdjustment.objects.filter(reference=reference).first()
    found = ledger(request.user, month)[0].get((sid, cid))
    if old:
        if (old.period_id, old.student_id, old.classroom_id, old.amount, old.reason) == (month, sid, cid, amount, reason):
            messages.info(request, "Điều chỉnh đã được ghi nhận.")
        else:
            messages.error(request, "Mã điều chỉnh đã được sử dụng.")
    elif not found or not amount or abs(amount) > 2_147_483_647 or not 1 <= len(reason) <= 160 or found[3] + amount < 0:
        messages.error(request, "Nhập lý do và số tiền khác 0. Tổng phải thu sau điều chỉnh phải từ 0 đồng trở lên.")
    else:
        BillingAdjustment.objects.create(period=period, student_id=sid, classroom_id=cid, amount=amount,
                                         reason=reason, reference=reference, created_by=request.user)
        messages.success(request, "Đã ghi điều chỉnh học phí.")
    return redirect(f"/fees/?month={month:%Y-%m}")


@allow("admin", TUTOR)
def salary(request):
    month = billing_period(request.GET.get("month", timezone.localdate().strftime("%Y-%m")))
    lessons = completed_lessons(month).filter(pk__in=lessons_for(request.user))
    lessons = lessons.select_related("tutor", "classroom").order_by("-date", "start")
    rows, total, missing = [], 0, 0
    payout_summary = {}
    for lesson in lessons:
        rate = lesson.tutor_fee
        missing += rate is None
        total += rate or 0
        rows.append((lesson, money(rate) if rate is not None else "Chưa xác nhận"))
        group = payout_summary.setdefault(lesson.tutor_id, {"tutor": lesson.tutor, "total": 0, "paid": 0, "ref": uuid4()})
        group["total"] += rate or 0
    payouts = TutorPayout.objects.filter(period_id=month, tutor_id__in=payout_summary).select_related("tutor").order_by("-date", "-pk")
    for payout in payouts:
        payout_summary[payout.tutor_id]["paid"] += payout.amount
    for group in payout_summary.values():
        group["due"] = group["total"] - group["paid"]
        group["show_total"] = money(group["total"])
        group["show_paid"] = money(group["paid"])
        group["show_due"] = money(group["due"])
    return render(request, "salary.html", {"title": "Thù lao gia sư", "month": month.strftime("%Y-%m"),
                  "rows": rows, "total": money(total), "missing": missing, "closed": is_closed(month),
                  "payouts": payouts, "payout_summary": sorted(payout_summary.values(), key=lambda g: g["tutor"].name),
                  "today": timezone.localdate()})


@allow("admin")
@require_POST
@transaction.atomic
def receive(request):
    month = billing_period(request.POST.get("month", ""))
    try:
        sid, cid, amount = (int(request.POST[k]) for k in ("sid", "cid", "amount"))
        token = UUID(request.POST["ref"])
        collected = date.fromisoformat(request.POST["date"])
    except (ValueError, KeyError):
        raise Http404
    note = request.POST.get("note", "").strip()
    old = Payment.objects.filter(reference=token).first()
    found = ledger(request.user, month)[0].get((sid, cid))
    if old:
        same = (old.kind, old.student_id, old.classroom_id, old.month, old.amount, old.date, old.note) == (
            Payment.COLLECTION, sid, cid, month, amount, collected, note)
        if same:
            messages.info(request, "Khoản thu này đã được ghi nhận.")
        else:
            messages.error(request, "Phiếu thu đã được sử dụng. Vui lòng kiểm tra lại.")
    elif not found or not 0 < amount <= min(found[3]-found[4], 2_147_483_647) or collected > timezone.localdate() or len(note) > 160:
        messages.error(request, "Kiểm tra ngày thu, ghi chú và số tiền. Số tiền phải nằm trong khoản còn thiếu.")
    else:
        Payment.objects.create(student_id=sid, classroom_id=cid, month=month, amount=amount, collector=request.user,
                               date=collected, reference=token, note=note)
        messages.success(request, "Đã ghi nhận khoản thu.")
    return redirect(reverse("fees")+"?month="+month.strftime("%Y-%m"))


@allow("admin")
@require_POST
@transaction.atomic
def refund(request):
    month = billing_period(request.POST.get("month", ""))
    try:
        sid, cid, amount = (int(request.POST[key]) for key in ("sid", "cid", "amount"))
        reference = UUID(request.POST["ref"])
        day = date.fromisoformat(request.POST["date"])
    except (ValueError, KeyError):
        raise Http404()
    note = request.POST.get("note", "").strip()
    old = Payment.objects.filter(reference=reference).first()
    found = ledger(request.user, month)[0].get((sid, cid))
    if old:
        if (old.kind, old.student_id, old.classroom_id, old.month, old.amount, old.date, old.note) == (
            Payment.REFUND, sid, cid, month, amount, day, note,
        ):
            messages.info(request, "Đã ghi nhận khoản hoàn trước đó.")
        else:
            messages.error(request, "Mã giao dịch đã được sử dụng.")
    elif not found or not 0 < amount <= min(found[4], 2_147_483_647) or day > timezone.localdate() or not 1 <= len(note) <= 160:
        messages.error(request, "Khoản hoàn phải nằm trong số tiền đã thu ròng. Cần có ngày và lý do hoàn.")
    else:
        Payment.objects.create(kind=Payment.REFUND, month=month, student_id=sid, classroom_id=cid, amount=amount,
                               date=day, note=note, reference=reference, collector=request.user)
        messages.success(request, "Đã ghi khoản hoàn học phí.")
    return redirect(f"/fees/?month={month:%Y-%m}")


@allow("admin")
@require_POST
@transaction.atomic
def tutor_payout(request):
    month = billing_period(request.POST.get("month", ""))
    period = get_object_or_404(BillingMonth, pk=month)
    try:
        tutor_id, amount = (int(request.POST[key]) for key in ("tutor", "amount"))
        reference = UUID(request.POST["ref"])
        day = date.fromisoformat(request.POST["date"])
    except (ValueError, KeyError):
        raise Http404()
    if not 0 < tutor_id < 2**63:
        raise Http404()
    tutor = get_object_or_404(Person, pk=tutor_id, kind=TUTOR)
    note = request.POST.get("note", "").strip()
    old = TutorPayout.objects.filter(reference=reference).first()
    earned = completed_lessons(month).filter(tutor=tutor).aggregate(total=Sum("tutor_fee"))["total"] or 0
    paid = TutorPayout.objects.filter(period=period, tutor=tutor).aggregate(total=Sum("amount"))["total"] or 0
    if old:
        if (old.period_id, old.tutor_id, old.amount, old.date, old.note) == (month, tutor_id, amount, day, note):
            messages.info(request, "Đã ghi nhận khoản chi trước đó.")
        else:
            messages.error(request, "Mã giao dịch đã được sử dụng.")
    elif not 0 < amount <= min(earned - paid, 2_147_483_647) or day > timezone.localdate() or len(note) > 160:
        messages.error(request, "Số tiền chi phải nằm trong khoản thù lao còn phải trả.")
    else:
        TutorPayout.objects.create(period=period, tutor=tutor, amount=amount, date=day, note=note,
                                   reference=reference, recorded_by=request.user)
        messages.success(request, "Đã ghi khoản chi thù lao.")
    return redirect(f"/salary/?month={month:%Y-%m}")


def download_csv(filename, headings, rows):
    response = HttpResponse("\ufeff", content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    csv = writer(response)
    csv.writerow(headings)
    for values in rows:
        csv.writerow(["'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value
                      for value in values])
    return response


@allow("admin")
def accounts(request):
    rows = []
    for account in User.objects.select_related("person").order_by("username"):
        profile = getattr(account, "person", None)
        rows.append(row([account.username, ROLES.get(role(account), "Chưa gán"), profile or "—",
                        "Đang hoạt động" if account.is_active else "Đã khóa"], f"/accounts/{account.pk}/"))
    return table(request, "Phân quyền", ["Tài khoản", "Vai trò", "Hồ sơ", "Trạng thái"], rows,
                 add="/accounts/new/", add_label="Tạo tài khoản")


@allow("admin")
@transaction.atomic
def account_edit(request, pk=None):
    account = get_object_or_404(User, pk=pk) if pk else User()
    person = getattr(account, "person", None)
    form = AccountForm(request.POST if request.method == "POST" else None, account=account, actor=request.user,
                       initial={"username": account.username, "role": role(account) if pk else STUDENT,
                                "active": account.is_active, "person": person})
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        changed_scope = pk and (role(account) != data["role"] or person != data["person"]
                                or account.is_active != data["active"])
        account.username = data["username"]
        account.is_active = data["active"]
        account.is_superuser = data["role"] == "admin"
        if data["password"]:
            account.set_password(data["password"])
        account.save()
        Person.objects.filter(user=account).update(user=None)
        if data["person"]:
            Person.objects.filter(pk=data["person"].pk).update(user=account)
        if changed_scope:
            for session in Session.objects.filter(expire_date__gt=timezone.now()):
                if session.get_decoded().get("_auth_user_id") == str(account.pk):
                    session.delete()
        if account.pk == request.user.pk and data["password"]:
            update_session_auth_hash(request, account)
        messages.success(request, "Đã lưu quyền truy cập.")
        return redirect("accounts")
    return editor(request, "Sửa tài khoản" if pk else "Tạo tài khoản", form, "/accounts/")


def csrf_failure(request, reason=""):
    """A form sent with an expired token (sent twice, reopened with Back, or after signing in or out in another tab):
    go back to the page instead of showing Django's 403 page. Signed-in users leaving the login page go to `next`."""
    from django.utils.http import url_has_allowed_host_and_scheme

    def safe(url):
        return url and url_has_allowed_host_and_scheme(url, {request.get_host()}, request.is_secure())

    login = reverse("login")
    if request.path == login:
        if request.user.is_authenticated:
            target = request.POST.get("next") or request.GET.get("next")
            return redirect(target if safe(target) else "/")
        messages.warning(request, "Trang đăng nhập đã mở quá lâu hoặc được gửi hai lần. Hãy đăng nhập lại.")
        return redirect(request.get_full_path())
    messages.warning(request, "Trang đã mở quá lâu hoặc phiên đăng nhập vừa thay đổi. Hãy thử lại.")
    referer = request.META.get("HTTP_REFERER")
    return redirect(referer if safe(referer) else "/")
