"""Workout and meal tracking tests: starting from last time, history, snapshots and isolation.

Everything is created inside the test transaction and rolled back afterwards.

Run:  CI=1 bench --site <site> run-tests --module atomic_streak.tests.test_fitness
"""

from datetime import date, timedelta

import frappe
from frappe.tests.utils import FrappeTestCase

from atomic_streak.services import meals, sync, workouts
from atomic_streak.services.fitness import (
	DAYS_BACK,
	MEAL_LOG,
	MEAL_PLAN,
	WORKOUT_PLAN,
	WORKOUT_SESSION,
	weekday,
)
from atomic_streak.services.fitness_streaks import day_streak
from atomic_streak.tests.test_ownership import ALICE, BOB, make_user
from atomic_streak.utils import user_today


class FitnessTestCase(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_user(ALICE)
		make_user(BOB)

	def setUp(self):
		frappe.db.savepoint("fitness_test")
		frappe.set_user(ALICE)
		self.today = user_today(ALICE)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="fitness_test")

	def day(self, offset=0):
		return str(self.today + timedelta(days=offset))

	def assert_not_found(self, *actions):
		for action in actions:
			with self.assertRaises(frappe.DoesNotExistError):
				action()


class TestUserDeletion(FitnessTestCase):
	def test_deleting_a_user_removes_their_workouts_and_meals(self):
		email = "dave@atomicstreak.test"
		make_user(email)
		frappe.set_user(email)
		plan = workouts.add_starter(email)[0]["name"]
		session = workouts.start(email, plan)["name"]
		meal = meals.add_starter(email)[0]["name"]
		meals.set_eaten(email, meal, None, True)
		frappe.set_user("Administrator")
		frappe.delete_doc("User", email)
		self.assertFalse(frappe.db.exists("User", email))
		for doctype in (WORKOUT_PLAN, WORKOUT_SESSION, MEAL_PLAN, MEAL_LOG):
			self.assertFalse(frappe.db.exists(doctype, {"user": email}), doctype)
		self.assertFalse(frappe.db.exists("Atomic Workout Plan Exercise", {"parent": plan}))
		self.assertFalse(frappe.db.exists("Atomic Workout Set", {"parent": session}))


class TestWorkouts(FitnessTestCase):
	def plan(self, **kw):
		exercises = [
			{"exercise": "Bench press", "sets": 3, "target": "8-10"},
			{"exercise": "Plank", "sets": 2, "target": "30", "measure": "Time"},
		]
		return workouts.save_plan(ALICE, {"title": "Push", "exercises": exercises, **kw})

	def log(self, plan, day, weights, finished=True):
		s = workouts.start(ALICE, plan["name"], day)
		bench = [r for r in s["sets"] if r["exercise"] == "Bench press"]
		for row, (weight, reps) in zip(bench, weights, strict=False):
			row.update(weight=weight, reps=reps, is_done=1)
		return workouts.save_session(ALICE, s["name"], {"sets": s["sets"], "is_finished": finished})

	def test_first_session_has_empty_sets_from_the_plan(self):
		s = workouts.start(ALICE, self.plan(rest_seconds=120)["name"])
		self.assertEqual([r["exercise"] for r in s["sets"]], ["Bench press"] * 3 + ["Plank"] * 2)
		self.assertEqual({r["weight"] for r in s["sets"]}, {0})
		self.assertEqual((s["date"], s["rest_seconds"], s["last"]), (self.day(), 120, {}))

	def test_next_session_starts_from_last_time(self):
		plan = self.plan()
		self.log(plan, self.day(-7), [(12.5, 12), (15, 10)])
		s = workouts.start(ALICE, plan["name"])
		bench = [(r["weight"], r["reps"], r["is_done"]) for r in s["sets"] if r["exercise"] == "Bench press"]
		self.assertEqual(bench, [(12.5, 12, 0), (15, 10, 0), (15, 10, 0)])
		self.assertEqual(s["last"]["Bench press"]["date"], self.day(-7))
		self.assertEqual(len(s["last"]["Bench press"]["sets"]), 2)
		self.assertNotIn("Plank", s["last"])  # never ticked

	def test_changing_unit_does_not_carry_over_the_number(self):
		plan = self.plan()
		self.log(plan, self.day(-7), [(20, 10)])
		workouts.save_plan(ALICE, {"exercises": [{"exercise": "Bench press", "sets": 1, "unit": "lbs"}]}, plan["name"])
		self.assertEqual(workouts.start(ALICE, plan["name"])["sets"][0]["weight"], 0)

	def test_planned_weight_beats_last_time(self):
		plan = self.plan(exercises=[{"exercise": "Bench press", "sets": 2, "weight": 17.5}])
		self.assertEqual(plan["exercises"][0]["weight"], 17.5)
		s = self.log(plan, self.day(-7), [(15, 10), (17.5, 8)])
		s = workouts.start(ALICE, plan["name"])
		self.assertEqual([(r["weight"], r["reps"]) for r in s["sets"]], [(17.5, 0), (17.5, 8)])

	def test_starting_twice_resumes_but_finished_allows_another(self):
		plan = self.plan()
		first = workouts.start(ALICE, plan["name"])
		self.assertEqual(workouts.start(ALICE, plan["name"])["name"], first["name"])
		workouts.save_session(ALICE, first["name"], {"is_finished": 1})
		self.assertNotEqual(workouts.start(ALICE, plan["name"])["name"], first["name"])

	def test_empty_workout_and_reopen(self):
		s = workouts.start(ALICE)
		sets = [{"exercise": "  Pull-up ", "measure": "Reps", "reps": 8, "is_done": True}]
		done = workouts.save_session(ALICE, s["name"], {"title": "Evening", "sets": sets, "is_finished": 1})
		self.assertEqual((done["title"], done["sets"][0]["exercise"], done["is_finished"]), ("Evening", "Pull-up", 1))
		self.assertEqual(workouts.save_session(ALICE, s["name"], {"is_finished": 0})["is_finished"], 0)

	def test_history_is_newest_first(self):
		plan = self.plan()
		self.log(plan, self.day(-14), [(10, 10)])
		self.log(plan, self.day(-7), [(12.5, 10)])
		history = workouts.exercise_history(ALICE, "Bench press")
		self.assertEqual([h["sets"][0]["weight"] for h in history], [12.5, 10])

	def test_deleting_a_workout_keeps_sessions(self):
		plan = self.plan()
		s = self.log(plan, self.day(-1), [(10, 10)])
		workouts.delete_plan(ALICE, plan["name"])
		kept = workouts.get_session(ALICE, s["name"])
		self.assertEqual((kept["title"], kept["workout_plan"], len(kept["sets"])), ("Push", None, 5))

	def test_overview_and_today(self):
		self.plan(weekday=weekday(self.today))
		self.assertEqual(workouts.today_summary(ALICE)["planned"], "Push")
		s = self.log(workouts.overview(ALICE)["plans"][0], self.day(), [(10, 10)])
		row = workouts.today_summary(ALICE)["sessions"][0]
		self.assertEqual((row["name"], row["sets_done"], row["sets_total"]), (s["name"], 1, 5))

	def test_starter_plans_only_once(self):
		self.assertEqual(len(workouts.add_starter(ALICE)), len(workouts.STARTER))
		with self.assertRaises(frappe.ValidationError):
			workouts.add_starter(ALICE)

	def test_bad_input_rejected(self):
		plan = self.plan()
		s = workouts.start(ALICE, plan["name"])
		for bad in (
			lambda: self.plan(title=" "),
			lambda: self.plan(exercises=[]),
			lambda: self.plan(exercises="x"),
			lambda: self.plan(exercises=[{"exercise": "A", "sets": 0}]),
			lambda: self.plan(exercises=[{"exercise": "A", "sets": 1}, {"exercise": "a", "sets": 1}]),
			lambda: workouts.start(ALICE, plan["name"], self.day(1)),
			lambda: workouts.start(ALICE, plan["name"], self.day(-DAYS_BACK - 1)),
			lambda: workouts.save_session(ALICE, s["name"], {"sets": [{"exercise": "A", "weight": -1}]}),
			lambda: workouts.save_session(ALICE, s["name"], {"sets": [{"exercise": "A", "weight": "nan"}]}),
			lambda: workouts.save_session(ALICE, s["name"], {"sets": [{"exercise": "A", "reps": "many"}]}),
		):
			with self.assertRaises(frappe.ValidationError):
				bad()

	def test_other_users_workouts_are_untouchable(self):
		plan = self.plan()
		s = self.log(plan, self.day(), [(10, 10)])
		frappe.set_user(BOB)
		self.assert_not_found(
			lambda: workouts.start(BOB, plan["name"]),
			lambda: workouts.save_plan(BOB, {"title": "x"}, plan["name"]),
			lambda: workouts.delete_plan(BOB, plan["name"]),
			lambda: workouts.get_session(BOB, s["name"]),
			lambda: workouts.save_session(BOB, s["name"], {"title": "x"}),
			lambda: workouts.delete_session(BOB, s["name"]),
		)
		self.assertEqual(workouts.exercise_history(BOB, "Bench press"), [])
		self.assertEqual(workouts.overview(BOB)["sessions"], [])


class TestMeals(FitnessTestCase):
	def planned(self, **kw):
		data = {"title": "Breakfast", "meal_time": "08:30", "foods": "3 eggs", "protein": 20.5, "calories": 300, **kw}
		return next(m for m in meals.save_planned(ALICE, data) if m["title"] == data["title"])

	def test_tick_and_untick_is_repeatable(self):
		p = self.planned()
		for _i in range(2):
			day = meals.set_eaten(ALICE, p["name"], None, True)
			self.assertEqual([bool(m["log"]) for m in day["meals"]], [True])
		self.assertEqual(frappe.db.count(MEAL_LOG, {"user": ALICE}), 1)
		for _i in range(2):
			self.assertIsNone(meals.set_eaten(ALICE, p["name"], None, False)["meals"][0]["log"])

	def test_weekday_meals_and_target(self):
		self.planned()
		self.planned(title="Fish", weekdays=[weekday(self.today)], protein=40, calories=350)
		self.planned(title="Other day", weekdays=[weekday(self.today + timedelta(days=1))])
		day = meals.get_day(ALICE)
		self.assertEqual({m["title"] for m in day["meals"]}, {"Breakfast", "Fish"})
		self.assertEqual(day["target"], {"protein": 60.5, "calories": 650})

	def test_all_seven_days_means_every_day(self):
		from atomic_streak.constants import WEEKDAYS

		self.assertEqual(self.planned(weekdays=list(WEEKDAYS))["weekdays"], [])

	def test_plan_changes_do_not_rewrite_eaten_meals(self):
		p = self.planned()
		meals.set_eaten(ALICE, p["name"], None, True)
		meals.save_planned(ALICE, {"protein": 99, "weekdays": [weekday(self.today + timedelta(days=1))]}, p["name"])
		self.assertEqual([m["protein"] for m in meals.get_day(ALICE)["meals"]], [20.5])
		meals.delete_planned(ALICE, p["name"])
		kept = meals.get_day(ALICE)["meals"]
		self.assertEqual([(m["title"], m["plan"]) for m in kept], [("Breakfast", None)])

	def test_eating_something_different_and_extras(self):
		p = self.planned()
		day = meals.save_log(ALICE, {"title": "Breakfast", "foods": "2 dosa", "protein": 8}, None, None, p["name"])
		self.assertEqual([(m["foods"], m["protein"]) for m in day["meals"]], [("2 dosa", 8)])
		day = meals.save_log(ALICE, {"title": "Shake", "meal_time": "07:00", "protein": 24})
		self.assertEqual([m["title"] for m in day["meals"]], ["Shake", "Breakfast"])
		self.assertEqual(len(meals.delete_log(ALICE, day["meals"][0]["log"])["meals"]), 1)

	def test_future_can_be_seen_but_not_ticked(self):
		p = self.planned()
		self.assertEqual(len(meals.get_day(ALICE, self.day(1))["meals"]), 1)
		with self.assertRaises(frappe.ValidationError):
			meals.set_eaten(ALICE, p["name"], self.day(1), True)

	def test_bad_input_rejected(self):
		for bad in ({"title": ""}, {"meal_time": "8am"}, {"protein": -1}, {"calories": "lots"}, {"weekdays": ["Funday"]}):
			with self.subTest(bad=bad), self.assertRaises(frappe.ValidationError):
				self.planned(**bad) if "title" not in bad else meals.save_planned(ALICE, bad)

	def test_other_users_meals_are_untouchable(self):
		p = self.planned()
		log = meals.set_eaten(ALICE, p["name"], None, True)["meals"][0]["log"]
		frappe.set_user(BOB)
		self.assert_not_found(
			lambda: meals.set_eaten(BOB, p["name"], None, True),
			lambda: meals.save_log(BOB, {"title": "x"}, None, None, p["name"]),
			lambda: meals.save_log(BOB, {"title": "x"}, None, log),
			lambda: meals.delete_log(BOB, log),
			lambda: meals.save_planned(BOB, {"title": "x"}, p["name"]),
			lambda: meals.delete_planned(BOB, p["name"]),
		)
		self.assertEqual(meals.get_day(BOB)["meals"], [])

	def test_app_users_have_no_direct_access(self):
		for doctype in (WORKOUT_PLAN, WORKOUT_SESSION, MEAL_PLAN, MEAL_LOG):
			self.assertFalse(frappe.has_permission(doctype, "read", user=ALICE), doctype)
			self.assertFalse(frappe.has_permission(doctype, "create", user=ALICE), doctype)


class TestSync(FitnessTestCase):
	def test_plans_are_updated_by_title_not_copied(self):
		exercises = [{"exercise": "Row", "sets": 3, "target": "8-10", "weight": 80, "unit": "lbs"}]
		sync.save_workout_plans(ALICE, [{"title": "Pull", "weekday": "Tuesday", "exercises": exercises}])
		plans = sync.save_workout_plans(ALICE, [{"title": " pull ", "rest_seconds": 120}])
		self.assertEqual([(p["weekday"], p["rest_seconds"]) for p in plans], [("Tuesday", 120)])
		self.assertEqual((plans[0]["exercises"][0]["weight"], plans[0]["exercises"][0]["unit"]), (80, "lbs"))

	def test_same_meal_title_on_different_days(self):
		dinner = [{"title": "Dinner", "weekdays": ["Monday"], "foods": "chicken"}, {"title": "Dinner", "weekdays": ["Thursday"], "foods": "fish"}]
		sync.save_meal_plan(ALICE, dinner)
		plan = sync.save_meal_plan(ALICE, [{"title": "Dinner", "weekdays": ["Thursday"], "meal_time": "21:15"}])
		self.assertEqual({(m["foods"], m["meal_time"]) for m in plan}, {("chicken", None), ("fish", "21:15")})

	def test_log_workout_replaces_the_same_day(self):
		sync.save_workout_plans(ALICE, [{"title": "Pull", "exercises": [{"exercise": "Row", "sets": 1, "target": "8-10", "unit": "lbs"}]}])
		for reps in (8, 9):
			s = sync.log_workout(ALICE, "Pull", [{"exercise": "row", "weight": 80, "reps": reps}, {"exercise": "Plank", "measure": "Time", "reps": 45}])
		self.assertEqual(len(workouts.overview(ALICE)["sessions"]), 1)
		self.assertEqual([(r["exercise"], r["unit"], r["target"], r["reps"], r["is_done"]) for r in s["sets"]], [("Row", "lbs", "8-10", 9, 1), ("Plank", "kg", "", 45, 1)])
		self.assertEqual((s["is_finished"], bool(s["workout_plan"])), (1, True))

	def test_log_meals(self):
		sync.save_meal_plan(ALICE, [{"title": "Lunch", "foods": "rice", "protein": 40}])
		for _i in range(2):
			day = sync.log_meals(ALICE, [{"title": "lunch", "protein": 30}, {"title": "Shake", "protein": 24}])
		self.assertEqual({(m["title"], m["foods"], m["protein"]) for m in day["meals"]}, {("Lunch", "rice", 30), ("Shake", "", 24)})
		day = sync.log_meals(ALICE, [{"title": "Lunch", "eaten": False}, {"title": "Shake", "eaten": False}])
		self.assertEqual([(m["title"], m["log"]) for m in day["meals"]], [("Lunch", None)])

	def test_other_users_records_cannot_be_named(self):
		name = sync.save_workout_plans(ALICE, [{"title": "Pull", "exercises": [{"exercise": "Row", "sets": 1}]}])[0]["name"]
		meal = sync.save_meal_plan(ALICE, [{"title": "Lunch"}])[0]["name"]
		frappe.set_user(BOB)
		self.assert_not_found(
			lambda: sync.save_workout_plans(BOB, [{"name": name, "title": "x"}]),
			lambda: sync.save_meal_plan(BOB, [{"name": meal, "title": "x"}]),
		)


class TestStreaks(FitnessTestCase):
	def test_day_rules(self):
		mon = date(2026, 11, 2)
		days = lambda *offsets: {mon + timedelta(days=o) for o in offsets}  # noqa: E731
		due = {0, 1, 3}  # Monday, Tuesday, Thursday

		def streak(done, today):
			s = day_streak(done, due, mon + timedelta(days=today))
			return s["current"], s["longest"]

		self.assertEqual(streak(set(), 3), (0, 0))
		self.assertEqual(streak(days(0, 1, 3), 6), (3, 3))  # rest days don't break it
		self.assertEqual(streak(days(0, 1), 3), (2, 2))  # today is still open
		self.assertEqual(streak(days(0, 1), 4), (0, 2))  # Thursday was missed
		self.assertEqual(streak(days(0, 1, 3, 4), 4), (4, 4))  # a workout on a rest day counts
		week = day_streak(days(0, 3), due, mon + timedelta(days=4))["week"]
		self.assertEqual([d["state"] for d in week], ["done", "missed", "rest", "done", "rest", "rest", "rest"])

	def test_workout_counts_once_a_set_is_ticked(self):
		s = workouts.start(ALICE)
		sets = [{"exercise": "Row", "reps": 8, "is_done": 0}]
		workouts.save_session(ALICE, s["name"], {"sets": sets})
		self.assertEqual(workouts.overview(ALICE)["streak"]["current"], 0)
		workouts.save_session(ALICE, s["name"], {"sets": [{**sets[0], "is_done": 1}]})
		self.assertEqual(workouts.today_summary(ALICE)["streak"]["current"], 1)

	def test_ticking_a_meal_grows_and_unticking_shrinks(self):
		meals.save_planned(ALICE, {"title": "Lunch"})
		for offset in (-2, -1):
			sync.log_meals(ALICE, [{"title": "Lunch"}], self.day(offset))
		self.assertEqual((meals.get_day(ALICE)["streak"]["current"], meals.get_day(ALICE)["streak"]["done_today"]), (2, False))
		self.assertEqual(sync.log_meals(ALICE, [{"title": "Lunch"}])["streak"]["current"], 3)
		self.assertEqual(sync.log_meals(ALICE, [{"title": "Lunch", "eaten": False}])["streak"]["current"], 2)
		frappe.set_user(BOB)
		self.assertEqual(meals.get_day(BOB)["streak"]["current"], 0)
