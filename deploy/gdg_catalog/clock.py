from datetime import timedelta
from hmac import compare_digest
from pathlib import Path

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from judge.models import Problem, Profile, Submission
from .models import StudyClock


def settle(clock, now):
    """Never charge a disconnected tab, grading interval or time past the idle limit."""
    attempts = Submission.objects.filter(user_id=clock.profile_id, problem_id=clock.problem_id)
    ac = next((s for s in attempts.filter(status='D', is_pretested=False, result='AC').order_by('date')
               if s.result_class == 'AC'), None)
    pending = attempts.filter(status__in=['QU', 'P', 'G']).order_by('date').first()
    deadline = clock.touched + timedelta(minutes=15)
    until = min(now, deadline, ac.date if ac else now, pending.date if pending else now)
    gap = (now - clock.tick).total_seconds()
    if clock.owner and not clock.waiting and 0 <= gap <= 45:
        # Short grading cycles can begin and end between heartbeats.
        start = clock.tick
        for sent, judged in attempts.filter(date__gte=start, date__lt=until,
                                             judged_date__isnull=False).order_by("date").values_list("date", "judged_date"):
            clock.seconds += max(0, (sent - start).total_seconds())
            start = max(start, judged)
        clock.seconds += max(0, (until - start).total_seconds())
    clock.complete = bool(ac)
    clock.waiting = bool(pending and not ac)
    if ac or now >= deadline or gap > 45:
        clock.owner = ''
    clock.tick = now


@login_required
@require_POST
@csrf_protect
@transaction.atomic
def update(request, pk):
    problem = get_object_or_404(Problem, pk=pk)
    if not problem.is_accessible_by(request.user):
        raise Http404
    owner, action = request.POST.get('owner', ''), request.POST.get('action', '')
    if not owner or len(owner) > 64 or action not in ('start', 'pulse', 'pause', 'leave', 'help'):
        raise Http404
    profile = Profile.objects.select_for_update().get(user=request.user)
    now = timezone.now()
    clock, _ = StudyClock.objects.get_or_create(profile=profile, problem=problem,
        defaults={'opened': now, 'tick': now, 'touched': now})
    if action == 'start':
        # Same-tab navigation sends leave before the next problem opens.
        previous = StudyClock.objects.filter(profile=profile, switched__isnull=False, destination=None,
                                             switched__gte=now-timedelta(seconds=45)).order_by('-switched').first()
        if previous and previous.pk != clock.pk:
            previous.destination = problem
            previous.save(update_fields=['destination'])
        for other in StudyClock.objects.filter(profile=profile).exclude(owner='').exclude(pk=clock.pk):
            settle(other, now)
            if other.owner and not other.waiting:
                other.switched, other.destination = now, problem
            other.owner = ''
            other.save()
    if action == 'start' or clock.owner == owner:
        settle(clock, now)
        if action == 'start' and not clock.complete:
            if clock.destination_id:
                clock.returned = True
            elif clock.switched:
                clock.switched = None
            clock.owner = owner
            clock.touched = now
        elif action in ('pause', 'leave'):
            if action == 'leave' and clock.owner and not clock.waiting:
                clock.switched, clock.destination = now, None
            clock.owner = ''
        elif clock.owner and request.POST.get('active') == '1':
            clock.touched = now
    if action == 'help':
        value = request.POST.get('assistance')
        if value not in ('solo', 'hint', 'tutor', 'solution'):
            raise Http404
        clock.assistance = value
    clock.save()
    state = ('done' if clock.complete else 'paused' if owner != clock.owner else
             'waiting' if clock.waiting else 'running')
    return JsonResponse({'state': state, 'seconds': int(clock.seconds), 'assistance': clock.assistance})


def authorized(request):
    key = Path('/etc/gdg-oj/learning.key')
    if not key.is_file():
        return False
    secret = key.read_text().strip()
    return len(secret) >= 32 and compare_digest(secret.encode(), request.headers.get('X-GDG-Learning', '').encode())


def evidence(profile, submissions, public, since, include_views):
    # Only visible submissions and public problems. Never export an inaccessible switch target.
    ids = {s.problem_id for s in submissions}
    clocks = StudyClock.objects.filter(profile=profile)
    if include_views:
        opened = clocks.filter(problem_id__in=public)
        if since:
            opened = opened.filter(tick__gte=since)
        ids.update(opened.values_list('problem_id', flat=True))
    by_problem = {c.problem_id: c for c in clocks.filter(problem_id__in=ids)}
    # Navigating to the verdict page can end heartbeats before grading finishes.
    # Correlate the final pulse with a permitted, official AC in this response.
    timed = set()
    for s in submissions:
        c = by_problem.get(s.problem_id)
        if (c and s.status == 'D' and not s.is_pretested and s.result_class == 'AC'
                and c.opened <= s.date and (c.complete or abs((s.date - c.tick).total_seconds()) <= 45)):
            timed.add(s.problem_id)
    result = {}
    for p in Problem.objects.filter(pk__in=ids).select_related('gdg_metadata').prefetch_related('gdg_metadata__tags'):
        meta = getattr(p, 'gdg_metadata', None)
        item = result[p.pk] = {'points': int(p.points), 'tags': [t.code for t in meta.tags.all()] if meta else []}
        c = by_problem.get(p.pk)
        if c:
            item.update(timed=p.pk in timed, seconds=int(c.seconds), help=c.assistance, opened=c.opened.isoformat(),
                        returned=c.returned, destination=c.destination_id if c.destination_id in ids else None,
                        switched=c.switched.isoformat() if c.switched else None)
    return result
