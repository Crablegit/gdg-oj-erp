"""Auditable, versioned OJ rubric. The model can rank eligible codes only."""
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean

from django.utils import timezone

from .models import InsightSelection, LearningTopic, TopicReview

CATALOG = Path(__file__).resolve().parents[2] / "data/csatoj-sample/coverage.json"
TAGS = {k: v["label"].split(" - ", 1)[-1] for k, v in
        json.loads(CATALOG.read_text(encoding="utf8"))["tag_counts"].items()}
POINTS = (800, 1000, 1200, 1500, 1800, 2000)
LEVELS = {"master": "Thành thạo", "solid": "Đã vững", "growing": "Đang củng cố",
          "help": "Cần hỗ trợ", "unknown": "Chưa đủ dữ liệu", "new": "Chưa học"}
GUIDE = {
    "master": "Con đã làm được cả bài nâng cao. Hãy thử giải trong thời gian giới hạn.",
    "solid": "Con đã nắm được dạng bài này. Nên thử thêm bài nâng cao.",
    "growing": "Con cần luyện thêm bài ở mức mục tiêu trước khi tăng độ khó.",
    "help": "Con nên cùng gia sư xem lại cách làm và thử một bài cơ bản tương tự.",
    "unknown": "Cần ít nhất 5 bài khác nhau trong 8 tuần để đánh giá tự động.",
    "new": "Gia sư chưa đánh dấu đã dạy nội dung này.",
}
MARKS = {0: "Cần hướng dẫn", 50: "Làm được một phần", 80: "Tự làm được", 100: "Vận dụng nâng cao"}


def attempts(evidence, today):
    groups = [dict(), dict()]
    for _, stamp, pk, _, ac in sorted(evidence.get("events", {}).values(), key=lambda row: (row[1], row[0])):
        age = (today - stamp.date()).days
        if not 0 <= age < 56:
            continue
        group = groups[age // 28]
        item = group.setdefault(pk, dict(evidence["meta"].get(str(pk), {}), pk=pk,
                                         day=stamp.date(), solved=False, wrong=0))
        if not item["solved"]:
            item["solved"] = ac
            item["wrong"] += int(not ac)
            item["day"] = stamp.date()
            item["last_attempt"] = stamp
    return groups


def rate(items):
    return sum(i["solved"] for i in items) / len(items)


def assess(topic, items, review, today):
    rows = [i for i in items if topic.code in i.get("tags", []) and i.get("points") in POINTS]
    hard = [r for r in rows if r["points"] > topic.target]
    standard = [r for r in rows if r["points"] >= topic.target]
    solved = [r for r in rows if r["solved"]]
    # At the ceiling, 2000-point problems are also the advanced benchmark.
    if topic.target == max(POINTS):
        hard = standard
    level, score = "unknown", None
    if not topic.taught:
        level = "new"
    elif len(rows) >= 5:
        def weight(r):
            return (2 if (today-r["day"]).days < 28 else 1) * (1 if r in standard else .6)
        parts = [(30, sum(weight(r) for r in solved) / sum(map(weight, rows)))]
        if hard:
            parts.append((15, rate(hard)))
        autonomy = {"solo": 1, "hint": .7, "tutor": .4, "solution": .1}
        if solved:
            # Undeclared support only contributes the retry signal.
            values = [1 / (1 + .15*r["wrong"]) for r in solved]
            declared = [autonomy[r["help"]] for r in solved if r.get("help") in autonomy]
            parts.append((5, mean(values)))
            if declared:
                parts.append((5, mean(declared)))
        timed = [r for r in solved if r.get("seconds", 0) >= 60 and r.get("timed")
                 and r.get("help") == "solo"]
        if len(timed) >= 3:
            parts.append((10, mean(min(1, (15 + 10*POINTS.index(r["points"]))*60 / r["seconds"])
                                   for r in timed)))
        weeks = {(today-r["day"]).days // 7 for r in rows}
        if len(weeks) >= 2:
            parts.append((15, len({(today-r["day"]).days // 7 for r in solved}) / len(weeks)))
        if review and review.mark is not None:
            parts.append((20, review.mark / 100))
        score = round(100 * sum(w*v for w, v in parts) / sum(w for w, v in parts))
        independent = sum(r["solved"] and r.get("help") == "solo" for r in hard)
        if score >= 85 and independent >= 2 and rate(hard) >= .7:
            level = "master"
        elif score >= 70 and len(standard) >= 2 and rate(standard) >= .6 and any(
                r["solved"] and r.get("help") not in ("tutor", "solution") for r in standard):
            level = "solid"
        else:
            level = "growing" if score >= 45 else "help"
    override = review and review.override and topic.taught
    shown = review.override if override else level
    detail = GUIDE[shown]
    if not override and level in ("growing", "help") and standard and not any(r["solved"] for r in standard) and solved:
        detail = "Con mới giải được bài cơ bản. Hãy luyện từng bước ở mức mục tiêu cùng gia sư."
    return dict(topic=topic, title=TAGS[topic.code], level=shown, label=LEVELS[shown], guide=detail,
                auto=level, automatic=LEVELS[level], score=score, count=len(rows), solved=len(solved),
                advanced=len(hard), passed=sum(r["solved"] for r in hard), review=review,
                reason=review.reason if override else "", mark=MARKS.get(review.mark) if review else None)


def assessments(student, topics, groups, today):
    reviews = {}
    for r in TopicReview.objects.filter(student=student, topic__in=topics):
        reviews.setdefault(r.topic_id, r)
    recent, previous = groups
    items = {**previous, **recent}.values()
    return [assess(t, items, reviews.get(t.pk), today) for t in topics]


def benchmark(item, targets):
    if isinstance(targets, int):
        return targets
    return max((targets[tag] for tag in item.get("tags", []) if tag in targets), default=1200)


def switches(meta, today, target, recent, previous):
    hard, skipped = [], []
    for key, item in meta.items():
        limit = benchmark(item, target)
        if not item.get("opened") or item.get("points", 0) <= limit:
            continue
        opened = datetime.fromisoformat(item["opened"])
        if (not 0 <= (today-timezone.localdate(opened)).days < 28
                or timezone.now()-opened < timedelta(days=7)):
            continue
        hard.append(key)
        dest = meta.get(str(item.get("destination")), {})
        if (item.get("switched") and not item.get("returned") and 0 < item.get("seconds", 0) < 300
                and 0 < dest.get("points", 0) <= limit and not recent.get(int(key), {}).get("solved")
                and not previous.get(int(key), {}).get("solved")):
            switched = datetime.fromisoformat(item["switched"])
            if (timezone.now()-switched >= timedelta(days=7)
                    and not (int(key) in recent and recent[int(key)]["last_attempt"] > switched)):
                skipped.append(key)
    return len(skipped), len(hard)


def candidates(groups, meta, today, target):
    recent, previous = groups
    rows = list(recent.values())
    prior = list(previous.values())
    choices = {}
    def add(code, title, detail):
        choices[code] = [title, detail]

    skipped, total = switches(meta, today, target, recent, previous)
    if total >= 5 and skipped / total >= .6:
        add("switch", "Con thường chuyển sang bài dễ hơn khi gặp bài khó",
            f"Con dừng {skipped}/{total} bài trên mức mục tiêu sau chưa đầy 5 phút và chưa quay lại sau 7 ngày.")
    if len(rows) < 5:
        return choices
    # Compare the same point bands, with equal weights across the two windows.
    bands = []
    for points in POINTS:
        a, b = ([r for r in group if r.get("points") == points] for group in (rows, prior))
        if a and b:
            bands.append((min(len(a), len(b)), rate(a), rate(b)))
    n = sum(w for w, _, _ in bands)
    if n >= 5:
        now, before = (round(100*sum(r[0]*r[i] for r in bands)/n) for i in (1, 2))
        detail = f"Tỉ lệ đúng ở cùng độ khó từ {before}% lên {now}% so với 4 tuần trước."
        if now-before >= 10:
            add("progress", "Con có tiến bộ", detail)
        elif before-now >= 10:
            add("drop", "Tỉ lệ giải đúng đang giảm", f"Ở cùng độ khó, con đạt {now}% so với {before}% của 4 tuần trước.")
        elif abs(now-before) <= 3 and now < 65:
            add("flat", "Kết quả đang chững lại", f"Ở cùng độ khó, con đạt {now}% so với {before}% của 4 tuần trước.")
    solved = [r for r in rows if r["solved"]]
    hard = [r for r in rows if r.get("points", 0) > benchmark(r, target)]
    if len(hard) >= 3:
        detail = f"Con giải đúng {sum(r['solved'] for r in hard)}/{len(hard)} bài trên mức mục tiêu."
        if rate(hard) < .4 and "switch" not in choices:
            add("hard", "Con còn gặp khó khăn với bài nâng cao", detail)
        elif rate(hard) >= .75:
            add("challenge", "Con làm tốt bài nâng cao", detail)
        elif len(hard) >= 5:
            add("try", "Con đã thử sức với nhiều bài khó", detail)
    retried = sum(r["wrong"] >= 2 for r in solved)
    returned = sum(bool(r.get("returned")) for r in solved)
    if returned >= 3:
        add("return", "Con quay lại giải được bài từng bỏ dở", f"Con hoàn thành {returned} bài sau khi quay lại.")
    elif retried >= 3:
        add("persist", "Con kiên trì sửa bài", f"Con giải đúng {retried} bài sau ít nhất hai lần nộp sai mỗi bài.")
    days = len({r["day"] for r in rows})
    if days >= 12:
        add("regular", "Con chăm chỉ luyện bài", f"Con luyện {len(rows)} bài trong {days}/28 ngày.")
    elif len(prior) >= 5 and len(rows) >= 1.5*len(prior):
        add("more", "Con luyện nhiều bài hơn trước", f"Con thử {len(rows)} bài, so với {len(prior)} bài trong 4 tuần trước.")
    elif days <= 2 and len(rows) >= 8:
        add("burst", "Con đang luyện bài dồn vào ít ngày", f"Con làm {len(rows)} bài trong {days} ngày. Nên chia đều các buổi luyện.")
    solo = sum(r.get("help") == "solo" for r in solved)
    supported = sum(r.get("help") in ("solution", "tutor") for r in solved)
    first = sum(not r["wrong"] for r in solved)
    if solo >= 5 and solo >= .8*len(solved):
        add("solo", "Con thường tự giải được bài", f"Con đánh dấu tự giải {solo}/{len(solved)} bài đã hoàn thành.")
    elif supported >= 3 and supported > len(solved)/2:
        add("support", "Con nên thử lại bài mà không xem hướng dẫn", f"Con ghi nhận có hướng dẫn hoặc xem lời giải ở {supported}/{len(solved)} bài đúng.")
    elif first >= 5 and first >= .8*len(rows):
        add("first", "Con thường làm đúng ngay lần nộp đầu trong kỳ", f"Con đạt trọn điểm ngay lần nộp đầu ở {first}/{len(rows)} bài.")
    hinted = sum(r.get("help") == "hint" for r in solved)
    if hinted >= 4 and hinted > len(solved)/2:
        add("hint", "Con giải được bài sau khi có gợi ý", f"Con đánh dấu cần gợi ý ở {hinted}/{len(solved)} bài đúng.")
    easy = [r for r in rows if 0 < r.get("points", 0) < benchmark(r, target)]
    if len(easy) >= 8 and len(easy) >= .9*len(rows) and rate(easy) >= .85 and "switch" not in choices:
        add("basic", "Con có thể thử thêm bài ở mức mục tiêu",
            f"Con chọn {len(easy)}/{len(rows)} bài dưới mức mục tiêu và giải đúng {round(rate(easy)*100)}% số bài này.")
    good = rate(rows)
    code, title = (("excellent", "Con đang làm rất tốt") if good >= .9 else
                   ("good", "Con đang làm tốt") if good >= .7 else
                   ("practice", "Con cần luyện thêm để giải trọn vẹn") if good >= .4 else
                   ("review", "Con cần cùng gia sư xem lại các bài còn vướng"))
    add(code, title, f"Con giải đúng {len(solved)}/{len(rows)} bài đã thử trong 4 tuần qua.")
    return choices


def select(choices):
    from .feedback_ai import FeedbackError, api_key, ask_gemini
    codes = list(choices)[:3]
    # Keep one item on overall results when the default ranking would only praise study habits.
    if len(choices) > 3 and not set(codes) & {"switch", "progress", "drop", "flat", "hard"}:
        codes[-1] = next(reversed(choices))
    if len(choices) > 3:
        payload = json.dumps(choices, ensure_ascii=False)
        fingerprint = hashlib.sha256(("v1"+payload).encode()).hexdigest()
        saved = InsightSelection.objects.filter(fingerprint=fingerprint).first()
        if not saved and not api_key():
            return [choices[c] for c in codes]
        if not saved:
            try:
                ranked = ask_gemini(payload, "Chọn đúng 3 mã khác nhau từ dữ liệu. Ưu tiên thay đổi, "
                                    "sự kiên trì và một hướng cải thiện. Giữ mã switch nếu có.", selection=True)
                if (len(ranked) == len(set(ranked)) == 3 and set(ranked) <= choices.keys()
                        and ("switch" not in choices or "switch" in ranked)):
                    codes = ranked
            except FeedbackError:
                pass
            saved, _ = InsightSelection.objects.get_or_create(fingerprint=fingerprint, defaults={"codes": codes})
        codes = saved.codes
    return [choices[c] for c in codes]


TOPIC_GROUPS = {
    "Viết chương trình": "A01 A02 A03 A04 A08",
    "Mảng và xâu": "A05 A06 A07 A09",
    "Số học": "B03 B04 B05 B06 B07 B08 B09",
    "Dữ liệu và tìm kiếm": "B01 B02 B10 B11 B12 B13 B14 B15",
    "Xử lý dãy": "C01 C02 C03 C04",
    "Cấu trúc dữ liệu và băm": "C05 C06 C07 C13",
    "Chiến lược giải bài": "C08 C09 C10 C11 C12",
    "Quy hoạch động": "D01 D02 D03 D04 D05 D06 D07",
}
GROUP_BY_CODE = {code: group for group, codes in TOPIC_GROUPS.items() for code in codes.split()}
DISPLAY_NAMES = {
    "A01": "Môi trường lập trình và nhập xuất", "A03": "Cấu trúc rẽ nhánh",
    "A04": "Vòng lặp", "A05": "Mảng một chiều cơ bản", "A06": "Thao tác trên mảng một chiều",
    "A07": "Mảng hai chiều", "A08": "Hàm, tham số và giá trị trả về",
    "B02": "Mảng đếm tần suất", "B04": "Số nguyên tố và đếm ước", "B05": "Sàng Eratosthenes",
    "B06": "Euclid, ƯCLN và BCNN", "B13": "Sắp xếp cơ bản với sort()",
    "B14": "Chặt nhị phân trên mảng", "B15": "Xử lý xâu nâng cao",
    "C05": "Cấu trúc dữ liệu tuyến tính", "C06": "Cây và băm", "C07": "Hàng đợi và ngăn xếp",
    "C08": "Đệ quy và chia để trị", "C09": "Quay lui để sinh tổ hợp",
    "C10": "Mô hình hóa bài toán quay lui", "C11": "Thuật toán tham lam",
    "C12": "Chặt nhị phân trên đáp án", "C13": "Thuật toán băm (hashing)",
    "D01": "Nhập môn quy hoạch động", "D02": "Quy hoạch động trên lưới",
    "D03": "Bài toán cái túi", "D05": "Dãy con tăng dài nhất (LIS)",
    "D06": "Dãy con chung dài nhất và xâu", "D07": "Quy hoạch động mở rộng",
}


def group_mastery(rows):
    """Preserve the tutor's order within groups and order groups by their first topic."""
    rooms = {}
    for row in rows:
        topic = row["topic"]
        room = rooms.setdefault(topic.classroom_id, {"name": topic.classroom.name, "groups": {}, "count": 0})
        room["count"] += 1
        name = GROUP_BY_CODE.get(topic.code, "Kiến thức khác")
        group = room["groups"].setdefault(name, {"name": name, "items": [], "solid": 0})
        title = DISPLAY_NAMES.get(topic.code, row["title"].split(": ")[-1])
        group["items"].append({**row, "title": title})
        group["solid"] += row["level"] in ("master", "solid")
    for room in rooms.values():
        groups = list(room.pop("groups").values())
        mid = (len(groups) + 1) // 2
        room["columns"] = [groups[:mid], groups[mid:]] if len(groups) > 1 else [groups]
    return list(rooms.values())


def summary(student, classrooms, evidence, today):
    topics = list(LearningTopic.objects.filter(classroom__in=classrooms, published=True)
                  .select_related("classroom").order_by("classroom__name", "position", "code"))
    groups = attempts(evidence, today)
    target = defaultdict(int)
    for t in topics:
        if t.taught:
            target[t.code] = max(target[t.code], t.target)
    return {"insights": select(candidates(groups, evidence.get("meta", {}), today, target)),
            "mastery": group_mastery(assessments(student, topics, groups, today))}
