from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.http import Http404
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.shortcuts import redirect, render
from django.urls import path
from django.views.decorators.http import require_http_methods

from dmoj.urls import urlpatterns as upstream
from gdg_catalog import clock
from gdg_catalog.views import CatalogList, CatalogRandom
from judge.models import Contest, ContestParticipation, ContestSubmission, Problem, Profile, Submission
from judge.views.api.api_v2 import APIContestDetail, APIDetailView


class StudentForm(UserCreationForm):
    username = forms.RegexField(regex=r'^\w+$', max_length=30, label='Tên đăng nhập',
                                help_text='Dùng chữ, số hoặc dấu gạch dưới.',
                                widget=forms.TextInput(attrs={'autocomplete': 'username'}))


@require_http_methods(['GET', 'POST'])
def register(request):
    if request.user.is_authenticated:
        return redirect('home')
    form = StudentForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
                Profile.objects.get_or_create(user=user)
        except IntegrityError:
            if not form._meta.model.objects.filter(username=form.cleaned_data['username']).exists():
                raise
            form.add_error('username', 'Tên đăng nhập đã có người sử dụng.')
        else:
            return redirect('auth_login')
    return render(request, 'gdg-register.html', {'form': form, 'title': 'Tạo tài khoản'})


class ERPContest(APIContestDetail):
    """Use the same contest and scoreboard permissions as the DMOJ API."""
    def get_object(self, queryset=None):
        contest = super().get_object(queryset)
        user = self.request.user
        if user.is_authenticated and (user.is_staff or user.is_superuser or
                                      user.username != 'erpclass%d' % self.kwargs['classroom_id']):
            raise Http404
        if contest.is_private or contest.is_organization_private or not contest.is_visible:
            if not user.is_authenticated or not contest.view_contest_scoreboard.filter(pk=user.profile.pk).exists():
                raise Http404
        return contest

    def get_object_data(self, contest):
        visible = contest.can_see_full_scoreboard(self.request.user)
        problems, results = [], []
        if visible:
            ordered = list(contest.contest_problems.select_related('problem').order_by('order', 'pk'))
            user = self.request.user
            show_names = (contest.ended or contest.is_in_contest(user) or contest.is_editable_by(user)
                          or user.is_authenticated and contest.view_contest_scoreboard.filter(pk=user.profile.pk).exists())
            problems = [cp.problem.name if show_names else 'Bài %d' % i for i, cp in enumerate(ordered, 1)]
            attempts = ContestSubmission.objects.filter(participation__contest=contest,
                participation__virtual=ContestParticipation.LIVE).values('participation_id', 'problem_id').annotate(n=Count('pk'))
            counts = {(row['participation_id'], row['problem_id']): row['n'] for row in attempts}
            for entry in contest.users.filter(virtual=ContestParticipation.LIVE):
                breakdown = contest.format.get_problem_breakdown(entry, ordered)
                results.append({'user_id': entry.user_id, 'score': entry.score, 'is_disqualified': entry.is_disqualified,
                    'problems': [{'attempts': counts.get((entry.pk, cp.pk), 0), 'points': (item or {}).get('points')}
                                 for cp, item in zip(ordered, breakdown)]})
        return {
            'id': contest.pk, 'key': contest.key, 'name': contest.name,
            'visible': visible, 'problems': problems, 'results': results,
        }


class ERPActivity(APIDetailView):
    model = Profile

    def get_object_data(self, profile):
        user = self.request.user
        params = self.request.GET
        classroom = self.kwargs['classroom_id']
        if user.is_authenticated and (user.is_staff or user.is_superuser or
                                      user.username != 'erpclass%d' % classroom):
            raise Http404
        try:
            after = int(params.get('after', 0))
            since = parse_datetime(params['since']) if 'since' in params else None
            if after < 0 or 'since' in params and (since is None or timezone.is_naive(since)):
                raise ValueError
            keys = {int(n) for n in params['ids'].split(',')} if classroom else set()
            if len(keys) > 100:
                raise ValueError
        except (KeyError, ValueError, OverflowError):
            raise Http404

        public_problems = Problem.get_public_problems().order_by().values('pk')
        rows = Submission.objects.filter(user=profile, pk__gt=after)
        if since:
            rows = rows.filter(date__gte=since)
        members = {}
        if classroom:
            allowed = []
            revealed = []
            for contest in Contest.objects.filter(pk__in=keys):
                private = contest.is_private or contest.is_organization_private or not contest.is_visible
                granted = user.is_authenticated and contest.view_contest_scoreboard.filter(pk=user.profile.pk).exists()
                if (private and not granted) or not contest.is_accessible_by(user) or not contest.can_see_full_scoreboard(user):
                    continue
                if not contest.show_scoreboard or private:
                    if not user.is_authenticated or not contest.view_contest_submissions.filter(pk=user.profile.pk).exists():
                        continue
                allowed.append(contest.pk)
                if contest.ended or granted:
                    if granted and contest.view_contest_submissions.filter(pk=user.profile.pk).exists():
                        revealed.append(contest.pk)
                    members[contest.pk] = list(contest.contest_problems.values_list('problem_id', flat=True))
                else:
                    members[contest.pk] = []
            rows = rows.filter(contest_object_id__in=allowed).filter(
                Q(problem_id__in=public_problems) | Q(contest_object_id__in=revealed))
        else:
            now = timezone.now()
            public = Contest.objects.filter(is_visible=True, is_private=False, is_organization_private=False,
                                            start_time__lte=now).filter(
                Q(scoreboard_visibility=Contest.SCOREBOARD_VISIBLE) |
                Q(end_time__lt=now, scoreboard_visibility__in=[
                    Contest.SCOREBOARD_AFTER_PARTICIPATION, Contest.SCOREBOARD_AFTER_CONTEST]))
            rows = rows.filter(problem_id__in=public_problems).filter(
                Q(contest_object__isnull=True) | Q(contest_object__in=public))
        rows = rows.exclude(contest__participation__is_disqualified=True)
        rows = list(rows.order_by('pk').only('pk', 'problem_id', 'contest_object_id', 'date', 'status',
                                            'result', 'case_points', 'case_total', 'is_pretested')[:1001])
        more, rows = len(rows) > 1000, rows[:1000]
        data = {'profile': profile.pk, 'members': members, 'more': more,
                'rows': [[s.pk, s.date.isoformat(), s.problem_id, s.contest_object_id,
                          s.status == 'D' and not s.is_pretested and s.result_class == 'AC'] for s in rows]}
        if params.get('detail') == '1':
            # For the ERP leaderboard: the verdict of each finished submission (None while judging), and the
            # rating (points) and cognitive level A–F of every problem that appears in these rows.
            data['results'] = [s.result if s.status == 'D' else None for s in rows]
            ids = {s.problem_id for s in rows}
            problems = Problem.objects.filter(pk__in=ids).values_list('pk', 'points', 'gdg_metadata__level')
            data['problems'] = {str(pk): [points, level or ''] for pk, points, level in problems}
        if clock.authorized(self.request):
            # For the ERP learning pages: submissions not yet officially judged, and study-clock evidence.
            data['ungraded'] = [s.pk for s in rows if s.is_pretested or s.status not in ('D', 'CE')]
            data['learning'] = clock.evidence(profile, rows, public_problems, since, not classroom and not after)
        return data


catalog_views = {'problem_list': CatalogList, 'problem_random': CatalogRandom}
urlpatterns = [
    path('study-clock/<int:pk>/', clock.update),
    path('api/erp/classes/<int:classroom_id>/activity/<int:pk>', ERPActivity.as_view()),
    path('api/erp/classes/<int:classroom_id>/contest/<slug:contest>', ERPContest.as_view()),
    path('accounts/register/', register),
    *(path(str(route.pattern), catalog_views[route.name].as_view(), name=route.name)
      if getattr(route, 'name', None) in catalog_views else route for route in upstream),
]
