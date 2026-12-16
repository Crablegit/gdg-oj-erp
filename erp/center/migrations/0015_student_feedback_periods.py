# Monthly feedback becomes feedback per day, week or month. Existing rows keep their data as "month" periods.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('center', '0014_lesson_feedback'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveConstraint(model_name='monthlyfeedback', name='monthly_feedback_author'),
        migrations.RenameModel(old_name='MonthlyFeedback', new_name='StudentFeedback'),
        migrations.RenameField(model_name='studentfeedback', old_name='month', new_name='start'),
        migrations.AddField(
            model_name='studentfeedback',
            name='period',
            field=models.CharField(choices=[('day', 'Ngày'), ('week', 'Tuần'), ('month', 'Tháng')], default='month',
                                   max_length=5),
        ),
        migrations.AlterField(
            model_name='studentfeedback',
            name='student',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='period_feedback',
                                    to='center.person'),
        ),
        migrations.AddConstraint(
            model_name='studentfeedback',
            constraint=models.UniqueConstraint(fields=('student', 'author', 'period', 'start'),
                                               name='student_feedback_period'),
        ),
    ]
