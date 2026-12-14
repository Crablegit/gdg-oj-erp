from django.test import SimpleTestCase

from center.management.commands.seed_demo_evaluations import cut, write


def criteria(**levels):
    base = {key: {"level": "none", "text": f"{key} text", "label": key, "level_label": "-"}
            for key in ("attendance", "contest", "homework", "practice", "progress", "history", "class")}
    for key, level in levels.items():
        base[key] = dict(base[key], level=level)
    return base


class WriteTests(SimpleTestCase):
    def test_weak_contest_names_untried_problems_and_next_step(self):
        text = write(criteria(contest="weak", attendance="good"), ["Bài A", "Bài B"])
        self.assertIn("attendance text", text["achievement"])
        self.assertIn("Con chưa thử: Bài A, Bài B.", text["difficulty"])
        self.assertTrue(text["next_step"].startswith("Trước buổi tới, làm lại Bài A, Bài B trên OJ"))

    def test_no_data_states_it_without_praise(self):
        text = write(criteria(), lesson=False)
        self.assertEqual(text["achievement"], "Chưa có số liệu cho thấy kết quả nổi bật trong kỳ.")
        self.assertEqual(text["difficulty"], "Số liệu trong kỳ chưa cho thấy điểm vướng rõ.")
        self.assertTrue(text["next_step"].startswith("Trong kỳ tới, "))

    def test_fields_fit_their_columns(self):
        long = criteria(contest="good", homework="good")
        long["contest"]["text"] = "x " * 300
        text = write(long)
        for key in ("achievement", "difficulty", "next_step"):
            self.assertLessEqual(len(text[key]), 240)
        self.assertEqual(cut("một hai ba", 7), "một…")
