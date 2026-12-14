"""Run via manage.py shell on the isolated Debian sample only."""
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

from django.contrib.auth.models import User
from django.db import transaction
from django.test import Client
from django.utils import timezone
from gdg_catalog.models import StudyClock
from judge.models import Profile, Problem, Submission, Language


with transaction.atomic():
    u = User.objects.create_user('clock' + uuid4().hex[:10])
    profile, _ = Profile.objects.get_or_create(user=u)
    client = Client(HTTP_HOST='localhost')
    client.force_login(u)
    one, two = list(Problem.get_public_problems().filter(gdg_metadata__isnull=False)[:2])

    def send(action, problem=one, owner='first', **kwargs):
        response = client.post('/study-clock/%d/' % problem.pk, dict(owner=owner, action=action, **kwargs))
        assert response.status_code == 200, response.status_code
        return response.json()

    assert send('start')['state'] == 'running'
    assert send('help', assistance='hint')['assistance'] == 'hint'
    send('start', two, 'second')
    assert send('pulse')['state'] == 'paused'
    assert send('start')['state'] == 'running'
    clocks = StudyClock.objects.filter(profile=profile, problem=one)
    assert clocks.get().returned
    clocks.update(touched=timezone.now()-timedelta(minutes=16))
    assert send('pulse')['state'] == 'paused'
    send('start')
    submission = Submission.objects.create(user=profile, problem=one, language=Language.objects.first(), status='G')
    assert send('pulse')['state'] == 'waiting'
    submission.status = 'D'
    submission.result = 'WA'
    submission.save()
    assert send('pulse')['state'] == 'running'
    submission.result = 'AC'
    submission.case_points = submission.case_total = 1
    submission.save()
    assert send('pulse')['state'] == 'done'
    assert send('start')['state'] == 'done'
    path = '/api/erp/classes/0/activity/%d' % profile.pk
    guest = Client(HTTP_HOST='localhost')
    assert 'learning' not in guest.get(path).json()['data']['object']
    key = Path('/etc/gdg-oj/learning.key').read_text().strip()
    row = guest.get(path, HTTP_X_GDG_LEARNING=key).json()['data']['object']['learning'][str(one.pk)]
    assert row['timed'] and row['help'] == 'hint' and row['returned']
    submission.result = 'WA'
    submission.save()
    assert send('start')['state'] == 'running'
    transaction.set_rollback(True)
print('OK: switching, idle, grading, AC, rejudge, assistance, restricted export')
