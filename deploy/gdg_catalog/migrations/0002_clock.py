from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('gdg_catalog', '0001_initial')]
    operations = [
        migrations.CreateModel(name='StudyClock', fields=[
            ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('profile', models.ForeignKey('judge.Profile', on_delete=models.CASCADE)),
            ('problem', models.ForeignKey('judge.Problem', on_delete=models.CASCADE)),
            ('owner', models.CharField(max_length=64, blank=True)),
            ('opened', models.DateTimeField()),
            ('touched', models.DateTimeField()),
            ('tick', models.DateTimeField()),
            ('seconds', models.FloatField(default=0)),
            ('assistance', models.CharField(max_length=12, blank=True)),
            ('switched', models.DateTimeField(null=True)),
            ('destination', models.ForeignKey('judge.Problem', null=True, related_name='+', on_delete=models.SET_NULL)),
            ('returned', models.BooleanField(default=False)),
            ('complete', models.BooleanField(default=False)),
            ('waiting', models.BooleanField(default=False)),
        ], options={'unique_together': {('profile', 'problem')}})
    ]
