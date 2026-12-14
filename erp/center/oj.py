import json
import logging
import math
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from django.db import close_old_connections, transaction
from django.conf import settings
from django.utils import timezone

from .models import LessonContest, OJAccount


OJ_URL = "http://127.0.0.1:18765"


class OJError(Exception):
    pass


class OJNotVisible(OJError):
    pass


def read_object(path, classroom_id=None):
    try:
        request = Request(OJ_URL + path)
        key = settings.STATE / "learning.key"
        if "/activity/" in path and key.is_file():
            request.add_header("X-GDG-Learning", key.read_text(encoding="ascii").strip())
        if classroom_id is not None:
            token = settings.STATE / "oj-classes" / f"{classroom_id}.token"
            if token.is_file():
                request.add_header("Authorization", "Bearer " + token.read_text(encoding="ascii").strip())
        with urlopen(request, timeout=5) as response:
            data = json.load(response)["data"]["object"]
    except HTTPError as error:
        if error.code in (401, 403, 404):
            raise OJNotVisible("OJ không tìm thấy mục này hoặc chưa cho phép truy cập.") from error
        raise OJError("OJ đang gặp lỗi. Vui lòng đồng bộ lại sau.") from error
    except (OSError, HTTPException) as error:
        raise OJError("Chưa kết nối được GDG OJ. Hãy kiểm tra máy chủ OJ rồi thử lại.") from error
    except (ValueError, TypeError, KeyError) as error:
        raise OJError("Phản hồi của OJ không hợp lệ.") from error
    if not isinstance(data, dict):
        raise OJError("Phản hồi của OJ không hợp lệ.")
    return data


def find_account(username):
    data = read_object("/api/v2/user/" + quote(username, safe=""))
    name = data.get("username")
    if not isinstance(name, str) or name.casefold() != username.casefold() or type(data.get("id")) is not int or data["id"] <= 0:
        raise OJError("OJ trả về tài khoản không khớp.")
    return data["id"], name


def fetch_contest(key, classroom_id):
    started = timezone.now()
    data = read_object(f"/api/erp/classes/{classroom_id}/contest/" + quote(key, safe=""), classroom_id)
    if (data.get("key") != key or type(data.get("id")) is not int or data["id"] <= 0
            or not isinstance(data.get("name"), str) or type(data.get("visible")) is not bool
            or not isinstance(data.get("results"), list) or not isinstance(data.get("problems"), list)
            or any(not isinstance(name, str) for name in data["problems"])):
        raise OJError("Thông tin contest từ OJ không hợp lệ.")
    scores = {}
    for row in data["results"]:
        if (not isinstance(row, dict) or type(row.get("user_id")) is not int
                or type(row.get("score")) not in (int, float) or not math.isfinite(row["score"])
                or type(row.get("is_disqualified")) is not bool or row["user_id"] in scores):
            raise OJError("Bảng điểm từ OJ không hợp lệ.")
        cells = row.get("problems")
        if not isinstance(cells, list) or len(cells) != len(data["problems"]):
            raise OJError("Bảng điểm từng bài từ OJ không đầy đủ.")
        for cell in cells:
            if (not isinstance(cell, dict) or type(cell.get("attempts")) is not int or cell["attempts"] < 0
                    or "points" not in cell or cell["points"] is not None and
                    (type(cell["points"]) not in (int, float) or not math.isfinite(cell["points"]))):
                raise OJError("Điểm từng bài từ OJ không hợp lệ.")
        scores[row["user_id"]] = {"total": "dq" if row["is_disqualified"] else row["score"], "problems": cells}
    return started, data, scores


def save_snapshot(link, snapshot):
    started, data, scores = snapshot
    if link.contest_id != data["id"]:
        raise OJError("OJ đã thay contest cùng mã. Hãy gỡ liên kết và chọn lại contest.")
    ids = OJAccount.objects.filter(student__marks__lesson_id=link.lesson_id).values_list("profile_id", flat=True)
    link.scores = {str(i): scores.get(i) for i in ids} if data["visible"] else {}
    link.name = data["name"]
    link.problems = data["problems"] if data["visible"] else []
    link.visible = data["visible"]
    link.synced_at = started
    link.save()


def refresh_links(links, snapshot):
    with transaction.atomic():
        for link in links.filter(synced_at__lt=snapshot[0]):
            save_snapshot(link, snapshot)


def sync_linked_contests():
    links = LessonContest.objects.filter(lesson__cancelled_at__isnull=True)
    for key, classroom_id in links.order_by().values_list("key", "lesson__classroom_id").distinct():
        started = timezone.now()
        scoped = links.filter(key=key, lesson__classroom_id=classroom_id)
        try:
            snapshot = fetch_contest(key, classroom_id)
            refresh_links(scoped.filter(contest_id=snapshot[1]["id"]), snapshot)
            scoped.filter(synced_at__lt=started).exclude(contest_id=snapshot[1]["id"]).update(
                visible=False, scores={}, problems=[], synced_at=started)
        except OJNotVisible:
            scoped.filter(synced_at__lt=started).update(visible=False, scores={}, problems=[], synced_at=started)
        except OJError as error:
            logging.getLogger(__name__).warning("Contest %s: %s", key, error)


def sync_loop(stop):
    while not stop.is_set():
        try:
            close_old_connections()
            sync_linked_contests()
        except Exception:
            logging.getLogger(__name__).exception("Không thể hoàn tất đợt đồng bộ OJ.")
        finally:
            close_old_connections()
        stop.wait(60)


def lesson_scores(link, marks):
    for mark in marks:
        cells = []
        account = getattr(mark.student, "oj_account", None)
        if not account:
            value = "Chưa ghép tài khoản"
        elif not link.visible:
            value = "OJ chưa công bố bảng điểm"
        else:
            value = link.scores.get(str(account.profile_id), "Chờ đồng bộ")
            if value is None:
                value = "Chưa tham gia"
            elif isinstance(value, dict):
                for cell in value["problems"]:
                    if cell["attempts"] == 0:
                        cells.append("Chưa nộp")
                    elif cell["points"] is None:
                        cells.append("Chờ điểm")
                    else:
                        cells.append(f"{cell['points']:g} điểm · {cell['attempts']} lượt nộp")
                value = value["total"]
            if value == "dq":
                value = "Bị loại"
        yield mark.student, account, value, cells
