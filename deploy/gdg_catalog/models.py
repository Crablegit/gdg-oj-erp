from django.core.validators import RegexValidator
from django.db import models


LEVELS = (
    ('A', 'Nhớ'),
    ('B', 'Hiểu'),
    ('C', 'Vận dụng'),
    ('D', 'Phân tích'),
    ('E', 'Đánh giá'),
    ('F', 'Đặc biệt'),
)
DIFFICULTIES = (
    (1, 'Rất dễ'),
    (2, 'Dễ'),
    (3, 'Trung bình'),
    (4, 'Khá'),
    (5, 'Khó'),
    (6, 'Thử thách'),
)


class Tag(models.Model):
    code = models.CharField('mã tag', max_length=12, unique=True,
                            validators=[RegexValidator(r'^[A-Z0-9]+$')])
    label = models.CharField('tên tag', max_length=200)

    class Meta:
        ordering = ('code',)
        verbose_name = 'tag bài tập'
        verbose_name_plural = 'tag bài tập'

    def __str__(self):
        return self.label


class ProblemMetadata(models.Model):
    problem = models.OneToOneField('judge.Problem', on_delete=models.CASCADE, related_name='gdg_metadata')
    level = models.CharField('mức độ nhận thức', max_length=1, choices=LEVELS, blank=True, db_index=True)
    difficulty = models.PositiveSmallIntegerField('độ khó', choices=DIFFICULTIES, null=True, blank=True, db_index=True)
    tags = models.ManyToManyField(Tag, blank=True, verbose_name='tag')
    source_url = models.URLField('liên kết nguồn', blank=True)
    source_note = models.CharField('ghi chú nguồn', max_length=255, blank=True)

    class Meta:
        verbose_name = 'phân loại bài tập'
        verbose_name_plural = 'phân loại bài tập'

class StudyClock(models.Model):
    profile = models.ForeignKey('judge.Profile', on_delete=models.CASCADE)
    problem = models.ForeignKey('judge.Problem', on_delete=models.CASCADE)
    owner = models.CharField(max_length=64, blank=True)
    opened = models.DateTimeField()
    touched = models.DateTimeField()
    tick = models.DateTimeField()
    seconds = models.FloatField(default=0)
    assistance = models.CharField(max_length=12, blank=True)
    switched = models.DateTimeField(null=True)
    destination = models.ForeignKey('judge.Problem', null=True, related_name='+', on_delete=models.SET_NULL)
    returned = models.BooleanField(default=False)
    complete = models.BooleanField(default=False)
    waiting = models.BooleanField(default=False)

    class Meta:
        unique_together = ('profile', 'problem')
