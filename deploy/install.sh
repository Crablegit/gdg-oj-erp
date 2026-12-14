#!/usr/bin/env bash
# Debian 12, dedicated local VM. Run as root from the project directory.
set -eu -o pipefail
export DEBIAN_FRONTEND=noninteractive
root=/opt/gdg-oj
site=$root/site
project=$root/project
state=/var/lib/gdg-oj
conf=/etc/gdg-oj
snapshot=${1:-}
if [[ -n $snapshot ]]; then
    snapshot=$(realpath -e "$snapshot")
    if [[ ! -s $snapshot/gdgoj.sql || ! -s $snapshot/problems.tar.gz ]]; then
        echo 'Snapshot must contain gdgoj.sql and problems.tar.gz.' >&2
        exit 1
    fi
    if [[ -e $site/manage.py || -e $state || -e $conf ]]; then
        echo 'Restore requires a new GDG OJ installation.' >&2
        exit 1
    fi
fi
apt-get -o Acquire::Retries=3 update
apt-get -y -o Acquire::Retries=3 install python3-venv python3-dev build-essential git pkg-config libseccomp-dev gettext mariadb-server default-libmysqlclient-dev memcached nginx-light unzip
for user in gdgsite gdgjudge; do
    id "$user" >/dev/null 2>&1 || useradd --system --home-dir "/var/lib/$user" --create-home "$user"
done
install -d "$root" "$conf" "$state/static" "$state/problems/gdgden"
chown gdgsite:gdgsite "$state" "$state/static"
if [[ ! -e $site/manage.py ]]; then
    git clone --recurse-submodules https://github.com/DMOJ/online-judge "$site"
    git -C "$site" checkout 6aaddea6aaeabf4927b83787714509ff9fff8897
    git -C "$site" submodule update --init
fi
if [[ ! -f $site/resources/style.css ]]; then
    apt-get -y install npm
    npm install --prefix "$root/styles" sass@1.77.8 postcss-cli@11 autoprefixer@10
    (cd "$site" && PATH="$root/styles/node_modules/.bin:$PATH" bash make_style.sh)
fi
chmod -R go-w "$site" "$project"
python3 -m venv "$root/venv"
bin=$root/venv/bin
"$bin/pip" install 'setuptools<81' wheel 'Cython<3.2'
"$bin/pip" install -r "$site/requirements.txt" mysqlclient gunicorn pymemcache
# Judge and website have independent Python environments.
python3 -m venv "$root/worker"
worker=$root/worker/bin
"$worker/pip" install 'setuptools<81' wheel 'Cython<3.2'
"$worker/pip" install --no-build-isolation 'dmoj @ git+https://github.com/DMOJ/judge-server@1245dc4158dbb9e906c4c103e1ea939e012ee79b'
umask 077
for key in site judge learning; do
    test -f "$conf/$key.key" || python3 -c 'import secrets; print(secrets.token_hex(32))' > "$conf/$key.key"
    chown root:gdgsite "$conf/$key.key"
    chmod 640 "$conf/$key.key"
done
cat > "$conf/judge.yml" <<EOF
id: gdgjudge
key: $(cat "$conf/judge.key")
problem_storage_globs:
  - '$state/problems/*'
runtime:
  python3: /usr/bin/python3
  g++17: /usr/bin/g++
EOF
chown root:gdgjudge "$conf/judge.yml"
chmod 640 "$conf/judge.yml"
umask 022
python3 "$project/ui/install.py" "$site"
install -m 644 "$project/deploy/local_settings.py" "$site/dmoj/local_settings.py"
chown gdgsite:gdgsite "$state/problems" "$state/problems/gdgden"
if [[ -z $snapshot && ! -e $state/problems/gdgden/tests.zip ]]; then
    install -o gdgsite -g gdgsite -m 644 "$project/data/problems/gdgden/tests.zip" "$state/problems/gdgden/"
fi
systemctl enable --now mariadb memcached
if [[ $(mariadb -Nse "SELECT CONVERT_TZ('2026-01-01','UTC','Asia/Ho_Chi_Minh') IS NULL") == 1 ]]; then
    mariadb-tzinfo-to-sql /usr/share/zoneinfo | mariadb mysql
fi
if [[ -n $snapshot ]]; then
    mariadb -e 'CREATE DATABASE gdgoj CHARACTER SET utf8mb4'
fi
mariadb -e "CREATE DATABASE IF NOT EXISTS gdgoj CHARACTER SET utf8mb4; CREATE USER IF NOT EXISTS gdgsite@localhost IDENTIFIED VIA unix_socket; GRANT ALL ON gdgoj.* TO gdgsite@localhost;"
cd "$site"
manage() { runuser -u gdgsite -- "$bin/python" manage.py "$@"; }
if [[ -n $snapshot ]]; then
    mariadb gdgoj < "$snapshot/gdgoj.sql"
    tar --no-same-owner --no-same-permissions -xzf "$snapshot/problems.tar.gz" -C "$state"
    chown -R gdgsite:gdgsite "$state/problems"
fi
manage migrate --noinput
if [[ -n $snapshot ]]; then
    manage shell <<'PY'
from pathlib import Path

from django.contrib.sessions.models import Session
from judge.models import Judge, Profile

Session.objects.all().delete()
Profile.objects.exclude(api_token__isnull=True).update(api_token=None)
Judge.objects.filter(name='gdgjudge').update(
    auth_key=Path('/etc/gdg-oj/judge.key').read_text().strip(), online=False,
)
PY
else
    manage loaddata language_all navbar
    (umask 077; manage shell < "$project/deploy/seed.py")
    manage shell < "$project/deploy/import_sample.py"
fi
for catalog in locale/vi/LC_MESSAGES/*.po; do
    msgfmt "$catalog" -o "${catalog%.po}.mo"
done
manage compilejsi18n -o "$state/static/jsi18n"
manage collectstatic --noinput
for svc in web bridge worker; do
    user=gdgsite
    case "$svc" in
        web) cmd="$bin/gunicorn --env DJANGO_SETTINGS_MODULE=dmoj.settings --bind 127.0.0.1:8001 --workers 2 dmoj.wsgi:application";;
        bridge) cmd="$bin/python manage.py runbridged";;
        worker) user=gdgjudge; cmd="$worker/dmoj -c $conf/judge.yml -e PY3,CPP17 127.0.0.1";;
    esac
    cat > "/etc/systemd/system/gdg-$svc.service" <<EOF
[Unit]
Description=GDG Online Judge ($svc)
After=network.target mariadb.service memcached.service
[Service]
User=$user
WorkingDirectory=$site
ExecStart=$cmd
Restart=always
RestartSec=3
PrivateTmp=yes
[Install]
WantedBy=multi-user.target
EOF
done
cat > /etc/nginx/conf.d/gdg-oj.conf <<EOF
server {
    listen 8000;
    server_name localhost;
    location /static/ { alias $state/static/; }
    location / {
        proxy_set_header Host \$http_host;
        proxy_pass http://127.0.0.1:8001;
    }
}
EOF
nginx -t
systemctl daemon-reload
systemctl enable --now nginx gdg-bridge gdg-web gdg-worker
systemctl restart gdg-bridge gdg-web gdg-worker
systemctl reload nginx
