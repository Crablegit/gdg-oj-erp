from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q

from .models import Attendance, Classroom, Lesson, Person, PARENT, STUDENT, TUTOR

ROLES = {"admin": "Quản trị viên", TUTOR: "Gia sư", PARENT: "Phụ huynh", STUDENT: "Học sinh"}


def role(user):
    if user.is_superuser:
        return "admin"
    profile = getattr(user, "person", None)
    return profile.kind if profile else ""


def allow(*roles):
    def decorator(view):
        @login_required
        @wraps(view)
        def checked(request, *args, **kwargs):
            if role(request.user) not in roles:
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return checked
    return decorator


def students_for(user):
    students = Person.objects.filter(kind=STUDENT)
    kind = role(user)
    if kind == "admin":
        return students
    if kind == TUTOR:
        return students.filter(Q(classes__tutor=user.person) | Q(marks__lesson__tutor=user.person)).distinct()
    if kind == PARENT:
        return students.filter(parents=user.person)
    if kind == STUDENT:
        return students.filter(user=user)
    return students.none()


def marks_for(user):
    rows = Attendance.objects.all()
    kind = role(user)
    if kind == "admin":
        return rows
    if kind == TUTOR:
        return rows.filter(lesson__tutor=user.person)
    return rows.filter(student__in=students_for(user))


def classes_for(user):
    rows = Classroom.objects.all()
    kind = role(user)
    if kind == "admin":
        return rows
    if kind == TUTOR:
        return rows.filter(tutor=user.person)
    students = students_for(user)
    return rows.filter(Q(students__in=students) | Q(lessons__marks__student__in=students)).distinct()


def lessons_for(user):
    kind = role(user)
    if kind == "admin":
        return Lesson.objects.all()
    if kind == TUTOR:
        return Lesson.objects.filter(tutor=user.person)
    return Lesson.objects.filter(marks__in=marks_for(user)).distinct()


def navigation(request):
    if not request.user.is_authenticated:
        return {}
    kind = role(request.user)
    schedules = [("/lessons/", "Lịch học"), ("/attendance/", "Điểm danh")]
    entries = [("/", "Theo dõi con" if kind == PARENT else "Trang chủ", "home", "sky", [])]
    if kind == "admin":
        entries += [
            ("/students/", "Học sinh", "users", "purple", [("/parents/", "Tra cứu phụ huynh")]),
            ("/tutors/", "Gia sư", "graduation", "green", []),
            ("/classes/", "Lớp học", "calendar", "blue", schedules + [("/exams/", "Kho đề mục tiêu")]),
            ("/accounting/", "Kế toán", "document", "red", [("/fees/", "Học phí"), ("/salary/", "Thù lao gia sư")]),
        ]
    elif kind == TUTOR:
        entries += [
            ("/classes/", "Lớp giảng dạy", "book", "blue", schedules + [("/students/", "Học sinh")]),
            ("/salary/", "Bảng Lương", "wallet", "green", []),
            (f"/tutors/{request.user.person.pk}/profile/", "Hồ sơ của tôi", "graduation", "purple", []),
        ]
    else:
        entries += [
            ("/students/", "Học sinh", "users", "purple", []),
            ("/classes/", "Lớp học", "calendar", "blue", schedules),
            ("/fees/", "Học phí", "document", "red", []),
        ]

    def is_active(path):
        return request.path == path or path != "/" and request.path.startswith(path)

    menu = [(path, label, icon, tone, is_active(path) or any(is_active(child) for child, _ in children), children)
            for path, label, icon, tone, children in entries]
    return {"role": kind, "role_name": ROLES.get(kind, ""), "menu": menu}
