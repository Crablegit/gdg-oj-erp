from datetime import timedelta

from django.contrib.auth.models import User
from django.db import models

TUTOR, PARENT, STUDENT = "tutor", "parent", "student"
KINDS = [(TUTOR, "Gia sư"), (PARENT, "Phụ huynh"), (STUDENT, "Học sinh")]


class Person(models.Model):
    kind = models.CharField(max_length=12, choices=KINDS)
    name = models.CharField("Họ và tên", max_length=120)
    phone = models.CharField("Số điện thoại", max_length=30, blank=True)
    email = models.EmailField("Email", blank=True)
    birth_date = models.DateField("Ngày sinh", null=True, blank=True)
    school = models.CharField("Trường đang học", max_length=160, blank=True)
    grade = models.PositiveSmallIntegerField("Khối lớp", null=True, blank=True,
                                              choices=[(number, f"Lớp {number}") for number in range(1, 13)])
    university = models.CharField("Đại học và ngành học", max_length=180, blank=True)
    achievements = models.TextField("Thành tích", blank=True)
    avatar = models.BinaryField(null=True)
    user = models.OneToOneField(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="person")
    parents = models.ManyToManyField("self", symmetrical=False, related_name="children", blank=True,
                                     verbose_name="Phụ huynh")

    class Meta:
        ordering = ["name", "pk"]

    def __str__(self):
        return f"{self.name} · #{self.pk}"


class Classroom(models.Model):
    ACTIVE, PAUSED, ARCHIVED = "active", "paused", "archived"
    STATES = [(ACTIVE, "Đang hoạt động"), (PAUSED, "Tạm dừng"), (ARCHIVED, "Đã lưu trữ")]
    name = models.CharField("Tên lớp", max_length=120, unique=True)
    state = models.CharField("Trạng thái", max_length=10, choices=STATES, default=ACTIVE)
    end_date = models.DateField("Ngày kết thúc dự kiến", blank=True, null=True)
    program = models.CharField("Chương trình", max_length=60, blank=True)
    teaching_format = models.CharField("Hình thức học", max_length=40, blank=True)
    description = models.TextField("Nội dung lớp học", blank=True)
    tutor = models.ForeignKey(Person, on_delete=models.PROTECT, limit_choices_to={"kind": TUTOR},
                              related_name="teaching", verbose_name="Gia sư phụ trách")
    students = models.ManyToManyField(Person, limit_choices_to={"kind": STUDENT}, related_name="classes",
                                      blank=True, verbose_name="Học sinh trong lớp")
    rate = models.PositiveIntegerField("Học phí mỗi buổi (đồng)")
    tutor_fee = models.PositiveIntegerField("Thù lao gia sư mỗi buổi (đồng)", null=True, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Enrollment(models.Model):
    classroom = models.ForeignKey(Classroom, on_delete=models.PROTECT, related_name="enrollments")
    student = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="enrollments")
    joined_on = models.DateField()
    left_on = models.DateField(null=True, blank=True)
    rate = models.PositiveIntegerField("Học phí riêng mỗi buổi (đồng)", null=True, blank=True)

    class Meta:
        ordering = ["student__name", "-joined_on", "-pk"]
        constraints = [
            models.UniqueConstraint(fields=["classroom", "student"], condition=models.Q(left_on__isnull=True),
                                    name="unique_current_enrollment"),
            models.CheckConstraint(condition=models.Q(left_on__gte=models.F("joined_on")) | models.Q(left_on__isnull=True),
                                   name="enrollment_chronology"),
        ]


class ClassChange(models.Model):
    classroom = models.ForeignKey(Classroom, on_delete=models.PROTECT, related_name="changes")
    summary = models.TextField()
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class Lesson(models.Model):
    classroom = models.ForeignKey(Classroom, on_delete=models.PROTECT, related_name="lessons", verbose_name="Lớp")
    tutor = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="assigned_lessons")
    date = models.DateField("Ngày học")
    start = models.TimeField("Giờ bắt đầu")
    end = models.TimeField("Giờ kết thúc")
    topic = models.CharField("Nội dung buổi học", max_length=180, blank=True)
    rate = models.PositiveIntegerField()
    tutor_fee = models.PositiveIntegerField(null=True, blank=True)
    version = models.PositiveIntegerField(default=0)
    roll_started = models.BooleanField(default=False)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True)
    cancellation_reason = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["date", "start", "pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(end__gt=models.F("start")), name="lesson_positive_duration"),
            models.UniqueConstraint(fields=["classroom", "date", "start"], condition=models.Q(cancelled_at__isnull=True),
                                    name="unique_scheduled_class_start"),
        ]


class Attendance(models.Model):
    PENDING, PRESENT, EXCUSED, ABSENT = "", "present", "excused", "absent"
    CHOICES = [(PENDING, "Chưa điểm danh"), (PRESENT, "Có mặt"), (EXCUSED, "Vắng có phép"),
               (ABSENT, "Vắng không phép")]
    BILLABLE = (PRESENT, ABSENT)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="marks")
    student = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="marks")
    status = models.CharField(max_length=10, choices=CHOICES, blank=True)
    rate = models.PositiveIntegerField(null=True, blank=True)
    note = models.CharField("Ghi chú điểm danh", max_length=160, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["lesson", "student"], name="unique_lesson_student")]


class Payment(models.Model):
    COLLECTION, REFUND = "collection", "refund"
    KINDS = [(COLLECTION, "Thu học phí"), (REFUND, "Hoàn học phí")]
    student = models.ForeignKey(Person, on_delete=models.PROTECT, verbose_name="Học sinh")
    classroom = models.ForeignKey(Classroom, on_delete=models.PROTECT, verbose_name="Lớp")
    month = models.DateField("Tháng học phí")
    amount = models.PositiveIntegerField("Số tiền thu (đồng)")
    kind = models.CharField(max_length=10, choices=KINDS, default=COLLECTION)
    date = models.DateField("Ngày thu")
    note = models.CharField("Ghi chú", max_length=160, blank=True)
    reference = models.UUIDField(unique=True)
    collector = models.ForeignKey(User, on_delete=models.PROTECT)

    @property
    def signed_amount(self):
        return -self.amount if self.kind == self.REFUND else self.amount


class BillingMonth(models.Model):
    month = models.DateField(primary_key=True)
    closed_at = models.DateTimeField(auto_now_add=True)
    closed_by = models.ForeignKey(User, on_delete=models.PROTECT)


class BillingAdjustment(models.Model):
    period = models.ForeignKey(BillingMonth, on_delete=models.PROTECT)
    student = models.ForeignKey(Person, on_delete=models.PROTECT)
    classroom = models.ForeignKey(Classroom, on_delete=models.PROTECT)
    amount = models.IntegerField()
    reason = models.CharField(max_length=160)
    reference = models.UUIDField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT)


class TutorPayout(models.Model):
    period = models.ForeignKey(BillingMonth, on_delete=models.PROTECT)
    tutor = models.ForeignKey(Person, on_delete=models.PROTECT)
    amount = models.PositiveIntegerField()
    date = models.DateField()
    note = models.CharField(max_length=160, blank=True)
    reference = models.UUIDField(unique=True)
    recorded_by = models.ForeignKey(User, on_delete=models.PROTECT)


class Announcement(models.Model):
    title = models.CharField("Tiêu đề", max_length=120)
    content = models.TextField("Nội dung", max_length=2000)
    link = models.URLField("Đường dẫn", blank=True)
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class OJAccount(models.Model):
    student = models.OneToOneField(Person, on_delete=models.CASCADE, related_name="oj_account")
    profile_id = models.PositiveBigIntegerField(unique=True)
    username = models.CharField(max_length=150)


class LessonContest(models.Model):
    class Category(models.TextChoices):
        CLASSWORK = "classwork", "Trên lớp"
        HOMEWORK = "homework", "Bài tập về nhà"
        OTHER = "other", "Khác"

    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="oj_contests")
    category = models.CharField(max_length=10, choices=Category.choices, default=Category.CLASSWORK)
    contest_id = models.PositiveBigIntegerField()
    key = models.SlugField(max_length=20)
    name = models.CharField(max_length=100)
    visible = models.BooleanField(default=False)
    # Keys are OJ profile IDs in this lesson's roster at the time of the last sync.
    scores = models.JSONField(default=dict)
    problems = models.JSONField(default=list)
    synced_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["lesson", "category", "key"], name="unique_lesson_category_contest_key"),
            models.UniqueConstraint(fields=["lesson", "category", "contest_id"], name="unique_lesson_category_contest_id"),
        ]

class LessonFeedback(models.Model):
    """Tutor feedback for one student after one lesson. AI may draft it; only the tutor publishes it."""
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="feedback")
    student = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="lesson_feedback")
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    achievement = models.CharField("Con đã làm được gì?", max_length=240, blank=True)
    difficulty = models.CharField("Con còn vướng ở đâu?", max_length=240, blank=True)
    next_step = models.CharField("Trước buổi tới, con cần làm gì?", max_length=240, blank=True)
    tutor_note = models.TextField("Nhận xét thêm", max_length=2000, blank=True)
    # The six criteria the draft was based on, as shown to the tutor.
    evidence = models.JSONField(default=dict, blank=True)
    ai_used = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-lesson__date", "-lesson__start", "-pk"]
        constraints = [models.UniqueConstraint(fields=["lesson", "student"], name="unique_lesson_feedback")]


FEEDBACK_PERIODS = [("day", "Ngày"), ("week", "Tuần"), ("month", "Tháng")]


def period_bounds(period, day):
    """First and last day of the day, the week (Monday to Sunday) or the month that contains `day`."""
    if period == "day":
        return day, day
    if period == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=6)
    start = day.replace(day=1)
    return start, (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def period_label(period, start):
    end = period_bounds(period, start)[1]
    if period == "day":
        return f"Ngày {start:%d/%m/%Y}"
    if period == "week":
        return f"Tuần {start:%d/%m} – {end:%d/%m/%Y}"
    return f"Tháng {start:%m/%Y}"


class StudentFeedback(models.Model):
    """A tutor's feedback for one student over a day, a week or a month (it was monthly-only before)."""
    student = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="period_feedback")
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    period = models.CharField(max_length=5, choices=FEEDBACK_PERIODS, default="month")
    # First day of the period: the day itself, the Monday of the week, or the 1st of the month.
    start = models.DateField()
    achievement = models.CharField("Con đã làm được gì?", max_length=240, blank=True)
    difficulty = models.CharField("Con còn vướng ở đâu?", max_length=240, blank=True)
    next_step = models.CharField("Trước buổi tới, con cần làm gì?", max_length=240, blank=True)
    tutor_note = models.TextField(blank=True)
    ai_note = models.TextField(blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "author", "period", "start"],
                                               name="student_feedback_period")]

    @property
    def end(self):
        return period_bounds(self.period, self.start)[1]

    @property
    def label(self):
        return period_label(self.period, self.start)


LEADERBOARD_PERIODS = [("week", "Tuần"), ("month", "Tháng")]


class Leaderboard(models.Model):
    """A class's ranking for one finished week or month, frozen by an admin so that rewards can be given."""
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name="leaderboards")
    period = models.CharField(max_length=5, choices=LEADERBOARD_PERIODS)
    # First day of the period: the Monday of the week or the 1st of the month.
    start = models.DateField()
    finalized_at = models.DateTimeField()
    finalized_by = models.ForeignKey(User, on_delete=models.PROTECT)

    class Meta:
        ordering = ["-start", "period"]
        constraints = [models.UniqueConstraint(fields=["classroom", "period", "start"], name="unique_class_leaderboard")]


class LeaderboardEntry(models.Model):
    board = models.ForeignKey(Leaderboard, on_delete=models.CASCADE, related_name="entries")
    student = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="leaderboard_entries")
    rank = models.PositiveSmallIntegerField()
    total = models.FloatField()
    # Points per component and the counts behind them, as shown to the tutor when the board was frozen.
    breakdown = models.JSONField(default=dict)
    rewarded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["rank", "student__name"]
        constraints = [models.UniqueConstraint(fields=["board", "student"], name="unique_leaderboard_student")]


class LearningTopic(models.Model):
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name="topics")
    code = models.CharField(max_length=3)
    position = models.PositiveSmallIntegerField(default=1)
    target = models.PositiveSmallIntegerField(default=1200)
    taught = models.BooleanField(default=False)
    published = models.BooleanField(default=False)

    class Meta:
        ordering = ["position", "code"]
        unique_together = ("classroom", "code")


class TopicReview(models.Model):
    topic = models.ForeignKey(LearningTopic, on_delete=models.CASCADE, related_name="reviews")
    student = models.ForeignKey(Person, on_delete=models.CASCADE)
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)
    mark = models.PositiveSmallIntegerField(null=True)
    override = models.CharField(max_length=16, blank=True)
    reason = models.CharField(max_length=400, blank=True)
    automatic = models.CharField(max_length=16)

    class Meta:
        ordering = ["-pk"]


class InsightSelection(models.Model):
    fingerprint = models.CharField(max_length=64, unique=True)
    codes = models.JSONField()


class ExamBlueprint(models.Model):
    """Reviewed, immutable exam version. Only admins can share versions across classes."""
    classroom = models.ForeignKey(Classroom, null=True, on_delete=models.CASCADE)
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)
    active = models.BooleanField(default=True)
    spec = models.JSONField()


class ExamGoal(models.Model):
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE)
    student = models.ForeignKey(Person, on_delete=models.CASCADE)
    blueprint = models.ForeignKey(ExamBlueprint, on_delete=models.PROTECT)
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    primary = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    due = models.DateField(null=True)
    other = models.DecimalField(max_digits=6, decimal_places=2, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["student", "classroom"], condition=models.Q(active=True, primary=True),
                                    name="one_primary_exam_per_class"),
            models.UniqueConstraint(fields=["student", "classroom", "blueprint"], condition=models.Q(active=True),
                                    name="one_active_goal_per_version"),
        ]


class ExamReport(models.Model):
    goal = models.ForeignKey(ExamGoal, related_name="reports", on_delete=models.CASCADE)
    author = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    created = models.DateTimeField(auto_now_add=True)
    evidence = models.JSONField()
    feedback = models.TextField(blank=True)
    ai_used = models.BooleanField(default=False)
    reviewer = models.ForeignKey(User, null=True, on_delete=models.PROTECT, related_name="+")
    published = models.DateTimeField(null=True)
    month = models.DateField(null=True)
    current = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["goal", "month"], condition=models.Q(current=True),
                                               name="one_current_exam_per_month")]
