import json
import secrets
import socket
from threading import Event, Thread

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import BaseCommand, CommandError, call_command
from django.core.wsgi import get_wsgi_application
from django.db import transaction


def port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", port)) == 0


class Command(BaseCommand):
    help = "Khởi tạo dữ liệu nếu cần và chạy GDG ERP trên loopback."

    def add_arguments(self, parser):
        parser.add_argument("--port", type=int, default=18766)
        parser.add_argument("--init-only", action="store_true")

    def handle(self, *args, **opts):
        # On Windows a second server can bind the same port without an error; both then take requests at
        # random, and an old copy keeps answering with old code (seen 11/12/2026). Refuse to start instead.
        if not opts["init_only"] and port_in_use(opts["port"]):
            raise CommandError(f"Cổng {opts['port']} đang có một ERP khác chạy. Tắt bản đó trước (Ctrl+C trong cửa sổ "
                               "đang chạy nó), hoặc chạy bản này ở cổng khác bằng --port.")
        from center.postgres import lock_down_schema, prepare_schema
        prepare_schema()
        call_command("migrate", interactive=False, verbosity=0)
        lock_down_schema()
        path = settings.STATE / "first-admin.json"
        with transaction.atomic():
            if not User.objects.exists():
                if path.exists():
                    raise CommandError("Đã có tệp tài khoản nhưng cơ sở dữ liệu trống. Kiểm tra thư mục dữ liệu ERP.")
                password = secrets.token_urlsafe(18)
                User.objects.create_superuser("damn", password=password)
                with path.open("x", encoding="utf-8") as stream:
                    json.dump({"username": "damn", "password": password}, stream, indent=2)
        if not opts["init_only"]:
            from center.oj import sync_loop
            from waitress import serve
            self.stdout.write(f"GDG ERP: http://127.0.0.1:{opts['port']}/")
            stop = Event()
            worker = Thread(target=sync_loop, args=(stop,), daemon=True)
            worker.start()
            try:
                serve(get_wsgi_application(), host="127.0.0.1", port=opts["port"])
            finally:
                stop.set()
