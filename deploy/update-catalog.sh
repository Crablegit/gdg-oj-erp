#!/usr/bin/env bash
set -euo pipefail
root=/opt/gdg-oj
project=$root/project
cd "$root/site"
key=/etc/gdg-oj/learning.key
if [ ! -f "$key" ]; then
    (umask 077; python3 -c 'import secrets; print(secrets.token_hex(32))' > "$key")
    chown root:gdgsite "$key"
    chmod 640 "$key"
fi
python3 "$project/ui/install.py" "$PWD"
install -m 644 "$project/deploy/local_settings.py" dmoj/local_settings.py
manage() { runuser -u gdgsite -- "$root/venv/bin/python" manage.py "$@"; }
manage check
manage migrate --noinput
manage shell < "$project/deploy/import_sample.py"
manage collectstatic --noinput
systemctl restart gdg-web gdg-worker
