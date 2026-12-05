import os
import random
import sys
import tempfile
import unittest
from datetime import date, datetime, time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pawminder import behavior, dates, reminders  # noqa: E402
from pawminder.store import Store  # noqa: E402

SAT = date(2026, 12, 5)  # a Saturday


class TestDates(unittest.TestCase):
    def p(self, s, today=SAT):
        return dates.parse_date(s, today)

    def test_words(self):
        self.assertEqual(self.p("today"), SAT)
        self.assertEqual(self.p("tmrw"), date(2026, 12, 6))
        self.assertEqual(self.p("yesterday"), date(2026, 12, 4))
        self.assertEqual(self.p("next week"), date(2026, 12, 7))
        self.assertIsNone(self.p("  "))

    def test_weekdays(self):
        self.assertEqual(self.p("fri"), date(2026, 12, 11))
        self.assertEqual(self.p("sat"), SAT)            # today counts
        self.assertEqual(self.p("monday"), date(2026, 12, 7))
        wed = date(2026, 12, 2)
        self.assertEqual(self.p("fri", wed), date(2026, 12, 4))
        self.assertEqual(self.p("next fri", wed), date(2026, 12, 11))

    def test_relative(self):
        self.assertEqual(self.p("in 3 days"), date(2026, 12, 8))
        self.assertEqual(self.p("2w"), date(2026, 12, 19))
        self.assertEqual(self.p("1 month"), date(2027, 1, 5))

    def test_calendar_dates(self):
        self.assertEqual(self.p("12 dec"), date(2026, 12, 12))
        self.assertEqual(self.p("dec 12th"), date(2026, 12, 12))
        self.assertEqual(self.p("3 jan"), date(2027, 1, 3))  # rolls to next year
        self.assertEqual(self.p("25/12"), date(2026, 12, 25))  # day/month
        self.assertEqual(self.p("2027-02-01"), date(2027, 2, 1))
        self.assertEqual(self.p("15th"), date(2026, 12, 15))
        self.assertEqual(self.p("2nd"), date(2027, 1, 2))

    def test_bad(self):
        with self.assertRaises(ValueError):
            self.p("whenever")
        with self.assertRaises(ValueError):
            dates.parse_time("25:00")

    def test_times(self):
        self.assertEqual(dates.parse_time("9"), time(9))
        self.assertEqual(dates.parse_time("9pm"), time(21))
        self.assertEqual(dates.parse_time("12am"), time(0))
        self.assertEqual(dates.parse_time("9.30 pm"), time(21, 30))
        self.assertEqual(dates.fmt_time(time(16, 0)), "4pm")
        self.assertEqual(dates.fmt_time(time(9, 5)), "9:05am")

    def test_words_out_loud(self):
        w = lambda d: dates.when_words(d, SAT)  # noqa: E731
        self.assertEqual(w(SAT), "today")
        self.assertEqual(w(date(2026, 12, 6)), "tomorrow")
        self.assertEqual(w(date(2026, 12, 7)), "next week")  # Monday after a Saturday
        self.assertEqual(w(date(2026, 12, 25)), "25 Dec")
        wed = date(2026, 12, 2)
        self.assertEqual(dates.when_words(date(2026, 12, 4), wed), "Friday")
        self.assertEqual(dates.when_words(date(2026, 12, 9), wed), "next week")

    def test_groups(self):
        g = lambda d: dates.group_of(d, date(2026, 12, 2))  # noqa: E731
        self.assertEqual(g(None), "No date")
        self.assertEqual(g(date(2026, 12, 1)), "Overdue")
        self.assertEqual(g(date(2026, 12, 3)), "Tomorrow")
        self.assertEqual(g(date(2026, 12, 6)), "This week")
        self.assertEqual(g(date(2026, 12, 8)), "Next week")
        self.assertEqual(g(date(2027, 1, 8)), "Later")


class TempStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(os.path.join(self.tmp.name, "t.db"))

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()


class TestStore(TempStore):
    def test_crud(self):
        a = self.store.add("  Submit   abstract ", SAT, time(9))
        b = self.store.add("Read", None)
        self.assertEqual(self.store.get(a).text, "Submit abstract")
        self.assertEqual([t.id for t in self.store.tasks()], [a, b])  # dated first
        self.store.set_done(a)
        self.assertEqual([t.id for t in self.store.tasks()], [b])
        self.assertEqual(len(self.store.tasks(include_done=True)), 2)
        self.store.update(b, due=SAT)
        self.assertEqual(self.store.get(b).due, SAT)
        self.assertTrue(self.store.delete(b))
        self.assertFalse(self.store.delete(b))
        with self.assertRaises(ValueError):
            self.store.add("   ")

    def test_sent_keys_claim_once(self):
        self.assertTrue(self.store.mark_sent("k"))
        self.assertFalse(self.store.mark_sent("k"))
        self.assertTrue(self.store.was_sent("k"))


class TestReminders(TempStore):
    def test_summary_lines(self):
        s = self.store
        s.add("Pay rent", date(2026, 12, 3))
        s.add("Submit abstract", SAT)
        s.add("Call bank", date(2026, 12, 6))
        s.add("Renew passport", date(2026, 12, 8))
        s.add("Review MCQs", date(2026, 12, 11))
        s.add("Read review")
        summ = reminders.build_summary(s.tasks(), SAT)
        self.assertEqual(summ.lines[0], "Overdue: Pay rent")
        self.assertIn("Today: Submit abstract", summ.lines)
        self.assertIn("Tomorrow: Call bank", summ.lines)
        self.assertIn("Next week: 2 tasks (Renew passport, Review MCQs)", summ.lines)
        self.assertEqual(summ.title, "Marasi: 1 thing today")
        for line in summ.lines:  # days, never hours
            self.assertNotRegex(line, r"\d+\s*(h|hour|min)")

    def test_undated_only(self):
        self.store.add("Read review")
        summ = reminders.build_summary(self.store.tasks(), SAT)
        self.assertEqual(summ.lines, ["1 task without a day. Click me to plan"])

    def test_nothing(self):
        self.assertFalse(reminders.build_summary([], SAT))

    def test_fires_once_a_day_after_morning(self):
        self.store.add("Submit abstract", SAT)
        nine = time(9)
        early = datetime(2026, 12, 5, 7, 0)
        self.assertIsNone(reminders.due_summary(self.store, early, nine))
        late = datetime(2026, 12, 5, 9, 1)
        self.assertTrue(reminders.due_summary(self.store, late, nine))
        self.assertIsNone(reminders.due_summary(self.store, late, nine))  # once
        self.assertIsNone(reminders.due_summary(self.store, late, nine, at_startup=True))

    def test_startup_fires_before_morning(self):
        self.store.add("Submit abstract", SAT)
        early = datetime(2026, 12, 5, 7, 0)
        self.assertTrue(reminders.due_summary(self.store, early, time(9), at_startup=True))


class TestSettings(unittest.TestCase):
    def test_clean_and_round_trip(self):
        import tomllib
        from pawminder import config
        c = config.clean({"name": '  Mo  "x" ', "size": 9, "quiet": 1, "fur": "#123456",
                          "follow_level": -3, "bogus": True})
        self.assertEqual(c["name"], 'Mo "x"')
        self.assertEqual(c["size"], 3.0)          # clamped
        self.assertFalse(c["quiet"])               # 1 isn't a bool
        self.assertEqual(c["follow_level"], 0)
        self.assertNotIn("bogus", c)
        self.assertEqual(config.clean(tomllib.loads(config.render(c))), c)
        self.assertEqual(config.clean({"name": "   "})["name"], "Marasi")

    def test_parse_value(self):
        from pawminder import config
        self.assertIs(config.parse_value("quiet", "on"), True)
        self.assertEqual(config.parse_value("size", "2"), 2.0)
        self.assertEqual(config.parse_value("follow_level", "4"), 4)
        with self.assertRaises(KeyError):
            config.parse_value("bogus", "1")
        with self.assertRaises(ValueError):
            config.parse_value("size", "huge")

    def test_palette(self):
        from pawminder import art
        art.set_palette("black", "green")
        self.assertLess(sum(art.FUR), 0.8)
        self.assertEqual(art.EYE_BLUE, art.EYE_ORANGE)
        self.assertEqual(art.fur_hex("#zzz"), art.FUR_PRESETS["white"])
        art.set_palette("white", "odd")
        self.assertNotEqual(art.EYE_BLUE, art.EYE_ORANGE)


class TestNamedTitles(TempStore):
    def test_name_in_title(self):
        self.store.add("Submit abstract", SAT)
        s = reminders.build_summary(self.store.tasks(), SAT, "Mimi")
        self.assertEqual(s.title, "Mimi: 1 thing today")


class TestBrain(unittest.TestCase):
    def world(self, **kw):
        base = dict(width=1368, height=912, cursor=(400, 400), idle=0.0, hour=14)
        base.update(kw)
        return behavior.World(**base)

    def run_brain(self, seconds, world, seed=1, brain=None):
        b = brain or behavior.Brain(1368, 912, rng=random.Random(seed))
        seen = set()
        t = 0.0
        while t < seconds:
            b.update(0.1, world)
            seen.add(b.state)
            x0, y0, w, h = b.bbox()
            self.assertGreaterEqual(x0 + w * 0.1, 0)
            self.assertLessEqual(b.x, world.width)
            self.assertLessEqual(b.y, world.height)
            t += 0.1
        return b, seen

    def test_lively_day_visits_many_states(self):
        _, seen = self.run_brain(1800, self.world())
        for s in ("sit", "walk", "sleep", "groom", "follow"):
            self.assertIn(s, seen)

    def test_quiet_mode_stays_put(self):
        _, seen = self.run_brain(900, self.world(quiet=True))
        self.assertFalse(seen & {"walk", "follow", "bounce"})

    def test_idle_sleeps_and_wakes(self):
        b, _ = self.run_brain(2, self.world(idle=400))
        self.assertEqual(b.state, "sleep")
        b.update(0.1, self.world(idle=0.5))
        self.assertEqual(b.state, "stretch")

    def follow_share(self, level, seconds=7200):
        b = behavior.Brain(1368, 912, rng=random.Random(7))
        w = self.world(follow_weight=behavior.follow_weight(level))
        follow_t = 0.0
        for _ in range(int(seconds / 0.1)):
            b.update(0.1, w)
            follow_t += 0.1 if b.state == "follow" else 0.0
        return follow_t / seconds

    def test_follow_level_scales(self):
        self.assertEqual(self.follow_share(0), 0.0)
        low, default, high = self.follow_share(1), self.follow_share(3), self.follow_share(5)
        self.assertLess(low, default)
        self.assertLess(default, high)
        self.assertGreater(default, 0.15)   # "often": a real share of her time

    def test_follow_reaches_cursor(self):
        b = behavior.Brain(1368, 912, rng=random.Random(3))
        b._enter("follow", 60)
        w = self.world(cursor=(300, 700))
        for _ in range(200):
            b.update(0.07, w)
        self.assertLess(abs(b.x - (300 + 55)), 5)

    def test_say_queues_lines(self):
        b = behavior.Brain(1368, 912, rng=random.Random(2))
        b.say(["one", "two"], 2)
        self.assertEqual(b.bubble, "one")
        self.assertEqual(b.state, "talk")
        for _ in range(40):
            b.update(0.1, self.world())
        self.assertEqual(b.bubble, "two")

    def test_art_frames_exist(self):
        from pawminder import art
        for s in art.STATES:
            self.assertTrue(art.frames(s))
        for s in behavior.ART.values():
            self.assertIn(s, art.STATES)


if __name__ == "__main__":
    unittest.main()
