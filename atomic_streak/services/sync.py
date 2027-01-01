"""Updating workouts and meals in bulk from outside the app (a coach, a script, an assistant).

Records are found by their title, so sending the same thing twice updates it instead of adding a
copy. Each call is one transaction: if any entry is wrong, nothing is saved.
"""

import frappe
from frappe import _

from atomic_streak.constants import WORKOUT_SESSION
from atomic_streak.services import meals, workouts
from atomic_streak.services.fitness import clean_weekdays, parse_day, rows, text


def _key(value) -> str:
	return " ".join(str(value or "").split()).casefold()


def _find(items: list[dict], title, **also) -> dict | None:
	return next((i for i in items if _key(i["title"]) == _key(title) and all(i[k] == v for k, v in also.items())), None)


def get_data(user: str, day=None) -> dict:
	"""Plans, recent sessions, and one day's meals (today unless a date is given)."""
	return {**workouts.overview(user), "meal_plan": meals.list_plan(user), "meal_day": meals.get_day(user, day)}


def save_workout_plans(user: str, items) -> list[dict]:
	"""Add or update reusable workouts. Fields that are left out keep their value."""
	for item in rows(items, _("Workouts")):
		known = workouts.overview(user)["plans"]
		name = item.get("name") or (_find(known, item.get("title")) or {}).get("name")
		workouts.save_plan(user, item, name)
	return workouts.overview(user)["plans"]


def save_meal_plan(user: str, items) -> list[dict]:
	"""Add or update planned meals. Without a name, a meal matches on title and weekdays together,
	because one title can have different food on different days."""
	for item in rows(items, _("Meals")):
		name = item.get("name")
		if not name:
			days = [d for d in clean_weekdays(item.get("weekdays")).split(",") if d]
			name = (_find(meals.list_plan(user), item.get("title"), weekdays=days) or {}).get("name")
		meals.save_planned(user, item, name)
	return meals.list_plan(user)


def log_workout(user: str, title: str, sets, day=None, notes: str | None = None, finished: bool = True) -> dict:
	"""Record a workout. The same title on the same day is replaced. Sets count as done unless
	they say otherwise, and take target, measure and unit from the workout plan when left out."""
	day = parse_day(day, user)
	sets = rows(sets, _("Sets"))
	plan = _find(workouts.overview(user)["plans"], title)
	known = {_key(e["exercise"]): e for e in plan["exercises"]} if plan else {}
	complete = []
	for s in sets:
		planned = known.get(_key(s.get("exercise")), {})
		defaults = {f: planned[f] for f in workouts.EXERCISE_TEXT if f in planned}
		complete.append({"is_done": 1, **defaults, **s, **({"exercise": planned["exercise"]} if planned else {})})

	same_day = frappe.get_all(
		WORKOUT_SESSION, filters={"user": user, "session_date": day}, fields=["name", "title"], order_by="creation desc"
	)
	existing = _find(same_day, title)
	name = existing["name"] if existing else workouts.start(user, plan["name"] if plan else None, day)["name"]
	data = {"title": plan["title"] if plan else title, "sets": complete, "is_finished": finished}
	if notes is not None:
		data["notes"] = notes
	return workouts.save_session(user, name, data)


def log_meals(user: str, items, day=None) -> dict:
	"""Record what was eaten on a day. A planned meal needs only its title; anything else given
	replaces the planned value for that day. `"eaten": false` takes a meal off the log."""
	day = parse_day(day, user)
	for item in rows(items, _("Meals")):
		meal = _find(meals.get_day(user, day)["meals"], item.get("title"))
		if item.get("eaten", True) in (False, 0):
			if meal and meal["log"]:
				meals.delete_log(user, meal["log"])
			continue
		data = {f: item[f] for f in meals.FIELDS if f in item and f != "title"}
		if not meal:
			meals.save_log(user, {**data, "title": text(item, "title")}, day)
			continue
		if not meal["log"]:
			meal = next(m for m in meals.set_eaten(user, meal["plan"], day, True)["meals"] if m["plan"] == meal["plan"])
		if data:
			meals.save_log(user, data, day, meal["log"])
	return meals.get_day(user, day)
