from pathlib import Path
from shutil import copyfile, copytree
from textwrap import indent
import re
import sys

src = Path(__file__).resolve().parent
site = Path(sys.argv[1])
for filename in ('study-clock.html', 'home.html', 'gdg-register.html', 'site-logo-fragment.html', 'catalog-search.html',
                 'catalog-meta.html', 'gdg-entry-hero.html', 'gdg-theme-switch.html'):
    copyfile(src / filename, site / 'templates' / filename)
for filename in ('study-clock.js', 'gdg.css', 'gdg.js', 'gdg.svg'):
    copyfile(src / filename, site / 'resources' / filename)
for filename in ('gdg-mark.svg', 'icons.svg', 'gdg-theme.css', 'gdg-glass.js', 'archivo.css', 'archivo-vi.woff2',
                 'archivo-latin.woff2', 'archivo-latin-ext.woff2', 'LICENSE-Archivo.txt', 'LICENSE-Lucide.txt'):
    copyfile(src.parent / 'erp/assets' / filename, site / 'resources' / filename)
copyfile(src / 'login.html', site / 'templates/registration/login.html')
organizations = site / 'templates/organization/list.html'
org_markup = organizations.read_text(encoding='utf-8')
empty = '<tr><td colspan="2" class="oj-empty">{{ _("Chưa có tổ chức nào.") }}</td></tr>'
if empty not in org_markup:
    org_markup = org_markup.replace('{% endfor %}', '{% else %}' + empty + '{% endfor %}', 1)
    organizations.write_text(org_markup, encoding='utf-8')
copyfile(src / 'gdg_urls.py', site / 'gdg_urls.py')
copytree(src.parent / 'deploy/gdg_catalog', site / 'gdg_catalog', dirs_exist_ok=True)


def patch_file(relative_path, changes):
    target = site / relative_path
    contents = target.read_text(encoding='utf-8')
    for before, after in changes:
        if after not in contents:
            if contents.count(before) != 1:
                raise ValueError(f'{relative_path}: {before}')
            contents = contents.replace(before, after)
    target.write_text(contents, encoding='utf-8')


patch_file('templates/problem/list.html', [
    ('{% include "problem/search-form.html" %}', '{% include "catalog-search.html" %}'),
    ('<table id="problem-table" class="table striped">',
     """{% if not request.in_contest %}
            <p class="gdg-result-count">{{ page_obj.paginator.count }} bài tập</p>
            {% if not problems %}<p class="gdg-catalog-empty">Không có bài phù hợp. Hãy đổi bộ lọc.</p>{% endif %}
            {% endif %}
            <table id="problem-table" class="table striped">"""),
    ('{{ problem.i18n_name or problem.name }}</a>',
     """{{ problem.i18n_name or problem.name }}</a>
                            {% if not request.in_contest %}
                                <code class="gdg-problem-code">{{ problem.code }}</code>
                                {% include "catalog-meta.html" %}
                            {% endif %}"""),
])
patch_file('templates/problem/problem.html', [
    ('{% block info_float %}',
     """{% block info_float %}
    {% with catalog_detail=true %}{% include "catalog-meta.html" %}{% endwith %}"""),
])
patch_file('templates/problem/problem.html', [
    ('{% include "catalog-meta.html" %}{% endwith %}', '{% include "catalog-meta.html" %}{% endwith %}\n    {% include "study-clock.html" %}'),
])
patch_file('templates/problem/submit.html', [
    ('{% block body %}', '{% block body %}\n    {% include "study-clock.html" %}'),
    ('                    editor.focus();',
     "                    if (!matchMedia('(pointer: coarse)').matches) editor.focus();"),
])

patch_file('judge/views/submission.py', [
    ('from django.contrib.auth.mixins import LoginRequiredMixin',
     'from django.contrib.auth.mixins import LoginRequiredMixin\n'
     'from django.contrib.auth.views import redirect_to_login'),
    ('''        # Block all page > 1 for non-authenticated users. Page = 1 is not specified at all.
        if not request.user.is_authenticated and 'page' in kwargs:
            raise PermissionDenied()''',
     '''        if not request.user.is_authenticated and (
            'page' in kwargs or request.GET.get('page') not in (None, '', '1')
        ):
            return redirect_to_login(request.get_full_path(), reverse('auth_login'))'''),
    ('''class AllSubmissions(InfinitePaginationMixin, SubmissionsListBase):
    stats_update_interval = 3600''',
     '''class AllSubmissions(InfinitePaginationMixin, SubmissionsListBase):
    stats_update_interval = 3600

    def get(self, request, *args, **kwargs):
        try:
            return super().get(request, *args, **kwargs)
        except Http404:
            if 'page' not in kwargs and 'page' not in request.GET:
                raise

            # After login, the active contest may narrow the list to fewer pages.
            filters = request.GET.copy()
            filters.pop('page', None)
            first_page = reverse('all_submissions')
            if filters:
                first_page += '?' + filters.urlencode()
            return HttpResponseRedirect(first_page)'''),
])

base = site / 'templates/base.html'
markup = base.read_text(encoding='utf-8')
for legacy in ('<link rel="stylesheet" href="{{ static(\'gdg.css\') }}">\n',
               '    <link rel="stylesheet" href="{{ static(\'gdg-theme.css\') }}">\n',
               '<a class="gdg-mobile" href="{{ url(\'home\') }}">{% include "site-logo-fragment.html" %}</a>\n        '):
    markup = markup.replace(legacy, '')
for filename, version in (('gdg.css', 11), ('gdg-theme.css', 4), ('gdg.js', 2)):
    asset = f"{{{{ static('{filename}') }}}}"
    markup = re.sub(re.escape(asset) + r'\?v=\d+', f'{asset}?v={version}', markup)
markup = re.sub(r'(<meta name="theme-color" content=")[^"]+', r'\g<1>#f5f7fb', markup)
markup = markup.replace('class="gdg-brand" href="{{ url(\'home\') }}">',
                        'class="gdg-brand" href="{{ url(\'home\') }}" aria-label="GDGoc OJ">')
markup = markup.replace('aria-label="GDG OJ"', 'aria-label="GDGoc OJ"')

theme_start = '        {# TODO: once dark mode support is better, enable for all users by deleting the else branch #}'
if theme_start in markup:
    start = markup.index(theme_start)
    end = markup.index('        {% if INLINE_FONTAWESOME %}', start)
    markup = markup[:start] + markup[end:]

changes = [
    ('&nbsp;{{ _(\'or\') }}&nbsp;', '{# Account actions are spaced by CSS. #}'),
    ('id="viewport" name="viewport"', 'id="gdg-viewport" name="viewport"'),
    ("href=\"/icon.svg\"", "href=\"{{ static('gdg-mark.svg') }}\""),
    ('    {% block media %}{% endblock %}', '''    <link rel="stylesheet" href="{{ static('style.css') }}">
    <link rel="stylesheet" id="gdg-dark-style" href="{{ static('dark/style.css') }}" media="not all">
    {% block media %}{% endblock %}'''),
    ('</head>', '''
    <link rel="stylesheet" href="{{ static('archivo.css') }}">
    <link rel="stylesheet" href="{{ static('gdg.css') }}?v=11">
    <script src="{{ static('gdg.js') }}?v=2"></script>
</head>'''),
    ('in mptt_tree(nav_bar) recursive', "in mptt_tree(nav_bar) if node.key != 'about' recursive"),
    ('{{ user_trans(node.label) }}', "{{ {'problems':'Bài tập','submit':'Bài nộp','user':'Thành viên','contest':'Kỳ thi'}.get(node.key, user_trans(node.label)) if LANGUAGE_CODE == 'vi' else user_trans(node.label) }}"),
    ('<nav id="navigation" class="unselectable">',
     '''<a class="gdg-skip" href="#content">Đến nội dung</a>
<nav id="navigation" class="unselectable" aria-label="Điều hướng chính">'''),
    ('''<a id="navicon" href="javascript:void(0)"><i class="fa fa-bars"></i></a>
        <ul id="nav-list">
            <li class="home-nav-element"><a href="{{ url('home') }}">{% include "site-logo-fragment.html" %}</a></li>
            <li class="home-nav-element"><span class="nav-divider"></span></li>''',
     '''<button id="gdg-menu-toggle" type="button" aria-label="Menu" aria-expanded="false" aria-controls="nav-list">
            <svg class="gdg-icon" aria-hidden="true"><use href="{{ static('icons.svg') }}#menu"></use></svg>
        </button>
        <a class="gdg-brand" href="{{ url('home') }}" aria-label="GDGoc OJ">{% include "site-logo-fragment.html" %}</a>
        <ul id="nav-list">'''),
    ('''active{% endif %}">
                        {{ {''', '''active{% endif %}"{% if node.key in nav_tab %} aria-current="page"{% endif %}>
                        {% set icon = {'problems':'book','submit':'document','user':'users','contest':'calendar','rank':'users','organization':'layout','organizations':'layout'}.get(node.key) %}
                        {% if icon %}<svg class="gdg-icon" aria-hidden="true"><use href="{{ static('icons.svg') }}#{{ icon }}"></use></svg>{% endif %}
                        {{ {'''),
    ('<span id="user-links">', '''<span id="user-links">
            {% include "gdg-theme-switch.html" %}'''),
    ('<main id="content">', '<main id="content" tabindex="-1">'),
]
for before, after in changes:
    if after not in markup:
        if markup.count(before) != 1:
            raise ValueError(before)
        markup = markup.replace(before, after)

theme_assets = (
    '''    <link rel="stylesheet" href="{{ static('gdg-theme.css') }}?v=4">''',
    '''    <script src="{{ static('gdg-glass.js') }}" defer></script>''',
)
missing_theme_assets = [tag for tag in theme_assets if tag not in markup]
if missing_theme_assets:
    css_link = '''    <link rel="stylesheet" href="{{ static('archivo.css') }}">'''
    if markup.count(css_link) != 1:
        raise ValueError(css_link)
    markup = markup.replace(css_link, '\n'.join([*missing_theme_assets, css_link]))

# Keep the timer in view without letting a saved position cover the editor or heading.
timer_script = '    {% if request.in_contest %}\n        <script>$(function () {'
if timer_script in markup:
    start = markup.index(timer_script)
    end = markup.index('    {% if request.user.is_authenticated and not tfa_in_progress %}', start)
    markup = markup[:start] + '''    {% if request.in_contest %}
        <script>$(function () { count_down($("#contest-time-remaining")); });</script>
    {% endif %}

''' + markup[end:]

timer_markup = '\n{% if request.in_contest %}\n    <div id="contest-info">'
end = markup.index('<div id="page-container">')
if timer_markup in markup[:end]:
    start = markup.index(timer_markup)
    timer = indent(markup[start:end].strip(), '        ')
    markup = markup[:start] + '\n' + markup[end:]
    main_start = '<main id="content" tabindex="-1">'
    markup = markup.replace(main_start, main_start + '\n' + timer, 1)

base.write_text(markup, encoding='utf-8')
