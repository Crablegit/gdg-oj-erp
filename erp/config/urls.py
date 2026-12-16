from re import fullmatch

from django.conf import settings
from django.contrib.auth.views import LoginView, LogoutView
from django.http import FileResponse, Http404
from django.urls import path

from center import exam_views, feedback_ai, leaderboard, learning_views, oj_views, practice, views

assets = settings.BASE_DIR / "assets"
asset_types = {".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png",
               ".woff2": "font/woff2", ".js": "text/javascript"}


def asset(request, name):
    if not fullmatch(r"[a-z0-9][a-z0-9_.-]*", name):
        raise Http404()
    path = (assets / name).resolve()
    if path.parent != assets.resolve() or path.suffix not in asset_types or not path.is_file():
        raise Http404()
    return FileResponse(path.open("rb"), content_type=asset_types[path.suffix])


urlpatterns = [
    path("students/<int:pk>/feedback/", practice.feedback_edit, name="feedback_edit"),
    path("students/<int:pk>/report/", practice.report, name="practice_report"),
    path("students/<int:pk>/oj/", oj_views.account, name="student_oj"),
    path("lessons/<int:pk>/oj/", oj_views.contest, name="lesson_oj"),
    path("lessons/<int:pk>/feedback/<int:student_id>/", feedback_ai.lesson_feedback, name="lesson_feedback"),
    path("assets/<str:name>", asset),
    path("dang-nhap/", LoginView.as_view(template_name="login.html", redirect_authenticated_user=True), name="login"),
    path("dang-xuat/", LogoutView.as_view(), name="logout"),
    path("", views.dashboard, name="home"),
    path("announcements/new/", views.announcement_create),
    path("classes/<int:pk>/exams/<int:student_id>/", exam_views.targets, name="exam_targets"),
    path("exams/", exam_views.library, name="exam_library"),
    path("classes/<int:pk>/knowledge/", learning_views.curriculum, name="curriculum"),
    path("classes/", views.classes), path("classes/new/", views.class_edit),
    path("classes/<int:pk>/", views.class_detail, name="class_detail"), path("classes/<int:pk>/edit/", views.class_edit),
    path("classes/<int:pk>/state/", views.class_state),
    path("classes/<int:pk>/leaderboard/", leaderboard.class_leaderboard, name="class_leaderboard"),
    path("classes/<int:pk>/schedule/edit/", views.change_lessons),
    path("classes/<int:pk>/enroll/", views.enroll), path("classes/<int:pk>/enroll/<int:enrollment_id>/", views.enroll),
    path("lessons/", views.lessons), path("lessons/new/", views.lesson_edit), path("lessons/<int:pk>/edit/", views.lesson_edit),
    path("lessons/bulk/", views.bulk_lessons),
    path("attendance/", views.lessons, {"attendance":True}), path("attendance/<int:pk>/", views.rollcall, name="rollcall"),
    path("attendance/<int:pk>/cancel/", views.cancel_lesson),
    path("fees/", views.fees, name="fees"), path("fees/receive/", views.receive),
    path("accounting/", views.accounting),
    path("fees/refund/", views.refund),
    path("fees/close/", views.close_month), path("fees/adjust/", views.adjust_fee),
    path("salary/", views.salary, name="salary"),
    path("salary/payout/", views.tutor_payout),
    path("accounts/", views.accounts, name="accounts"), path("accounts/new/", views.account_edit),
    path("accounts/<int:pk>/", views.account_edit),
    path("profile/", views.own_profile, name="own_profile"), path("profile/edit/", views.tutor_contact),
    path("parents/<int:pk>/links/", views.parent_links),
    path("tutors/provision/", views.tutor_provision),
    path("tutors/<int:pk>/avatar/", views.tutor_avatar, name="tutor_avatar"),
    path("<str:section>/<int:pk>/profile/", views.person_profile, name="person_profile"),
]
for section in views.PEOPLE:
    urlpatterns.extend([path(section+"/", views.people, {"section":section}),
                        path(section+"/new/", views.person_edit, {"section":section}),
                        path(section+"/<int:pk>/", views.person_edit, {"section":section})])

