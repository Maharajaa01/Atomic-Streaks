"""Meal tracking: the meals planned for each day, and what was eaten.

Ticking a planned meal copies it into that day's log, so editing the plan later never changes
past days.
"""

import frappe
from frappe import _

from atomic_streak.services.fitness import (
	MEAL_LOG,
	MEAL_PLAN,
	clean_weekdays,
	owned,
	parse_day,
	read_day,
	store,
	text,
	weekday,
)
from atomic_streak.services.fitness_streaks import meal_streak
from atomic_streak.utils import user_today

MAX_PLANNED = 60
MAX_PER_DAY = 40
TEXT_FIELDS = ("title", "meal_time", "foods")
FIELDS = (*TEXT_FIELDS, "protein", "calories")

# A plain day of eating people can start from and edit. Protein and calories are rough estimates.
STARTER = [
	("Early snack", "06:30", "1 banana, 200 ml milk", 8, 220),
	("Breakfast", "08:30", "3 eggs, 50 g oats", 26, 420),
	("Morning snack", "11:00", "1 fruit, a handful of nuts", 6, 240),
	("Lunch", "13:30", "150 g chicken or paneer, 100 g rice (dry), vegetables, curd", 42, 700),
	("Evening snack", "17:30", "30 g roasted chana, 1 fruit", 7, 200),
	("Dinner", "20:30", "150 g chicken or 4 eggs, 3 chapatis, vegetables", 42, 600),
]


def _out(d) -> dict:
	return {
		"title": d.get("title"),
		"meal_time": d.get("meal_time") or None,
		"foods": d.get("foods") or "",
		"protein": d.get("protein") or 0,
		"calories": d.get("calories") or 0,
	}


def _plan_out(d) -> dict:
	return {"name": d.get("name"), **_out(d), "weekdays": [w for w in (d.get("weekdays") or "").split(",") if w]}


def _by_time(meal: dict) -> tuple:
	return (0 if meal["meal_time"] else 1, meal["meal_time"] or "")


def list_plan(user: str) -> list[dict]:
	found = frappe.get_all(MEAL_PLAN, filters={"user": user}, fields=["name", "weekdays", *FIELDS], order_by="creation asc", limit_page_length=0)
	return sorted((_plan_out(m) for m in found), key=_by_time)


def get_day(user: str, day=None) -> dict:
	"""Everything for one day: planned meals (eaten or not) and anything extra, in time order."""
	today = user_today(user)
	day = read_day(day) or today
	logs = frappe.get_all(
		MEAL_LOG, filters={"user": user, "log_date": day}, fields=["name", "meal_plan", *FIELDS], order_by="creation asc", limit_page_length=0
	)
	by_plan = {log.meal_plan: log for log in logs if log.meal_plan}
	all_planned = list_plan(user)
	planned = [p for p in all_planned if not p["weekdays"] or weekday(day) in p["weekdays"]]
	meals = []
	for p in planned:
		log = by_plan.pop(p["name"], None)
		meals.append({**(_out(log) if log else _out(p)), "plan": p["name"], "log": log.name if log else None})
	# extras, and meals eaten that day that have since moved to other weekdays
	extras = [log for log in logs if not log.meal_plan or log.meal_plan in by_plan]
	meals += [{**_out(log), "plan": log.meal_plan or None, "log": log.name} for log in extras]
	return {
		"date": str(day),
		"today": str(today),
		"has_plan": bool(all_planned),
		"meals": sorted(meals, key=_by_time),
		"streak": meal_streak(user),
		"target": {"protein": round(sum(p["protein"] for p in planned), 1), "calories": sum(p["calories"] for p in planned)},
	}


def _fill(doc, data: dict) -> None:
	for f in TEXT_FIELDS:
		if f in data:
			doc.set(f, text(data, f))
	for f in ("protein", "calories"):
		if f in data:
			doc.set(f, data[f])


def set_eaten(user: str, plan: str, day, eaten: bool) -> dict:
	"""Tick or untick a planned meal. Repeating the same call changes nothing."""
	day = parse_day(day, user)
	meal = owned(MEAL_PLAN, user, plan, _("Meal"), for_update=True)  # a double tap waits here
	existing = frappe.db.get_value(MEAL_LOG, {"user": user, "meal_plan": plan, "log_date": day})
	if eaten and not existing:
		_new_log(user, day, {f: meal.get(f) for f in FIELDS}, plan)
	elif not eaten and existing:
		frappe.delete_doc(MEAL_LOG, existing, ignore_permissions=True)
	return get_day(user, day)


def _new_log(user: str, day, data: dict, plan: str | None = None) -> None:
	if frappe.db.count(MEAL_LOG, {"user": user, "log_date": day}) >= MAX_PER_DAY:
		frappe.throw(_("A day can hold up to {0} meals.").format(MAX_PER_DAY))
	doc = frappe.new_doc(MEAL_LOG)
	doc.update({"user": user, "log_date": day, "meal_plan": plan})
	_fill(doc, data)
	store(doc)


def save_log(user: str, data: dict, day=None, name: str | None = None, plan: str | None = None) -> dict:
	"""Record what was eaten: change a logged meal, log a planned one differently, or add an extra."""
	day = parse_day(day, user)
	if plan and not name:
		owned(MEAL_PLAN, user, plan, _("Meal"), for_update=True)
		name = frappe.db.get_value(MEAL_LOG, {"user": user, "meal_plan": plan, "log_date": day})
	if name:
		doc = owned(MEAL_LOG, user, name, _("Meal"))
		_fill(doc, data)
		store(doc)
		day = doc.log_date
	else:
		_new_log(user, day, data, plan)
	return get_day(user, day)


def delete_log(user: str, name: str) -> dict:
	day = owned(MEAL_LOG, user, name, _("Meal")).log_date
	frappe.delete_doc(MEAL_LOG, name, ignore_permissions=True)
	return get_day(user, day)


def save_planned(user: str, data: dict, name: str | None = None) -> list[dict]:
	if not name and frappe.db.count(MEAL_PLAN, {"user": user}) >= MAX_PLANNED:
		frappe.throw(_("You can plan up to {0} meals.").format(MAX_PLANNED))
	doc = owned(MEAL_PLAN, user, name, _("Meal")) if name else frappe.new_doc(MEAL_PLAN)
	if doc.is_new():
		doc.user = user
	_fill(doc, data)
	if "weekdays" in data:
		doc.weekdays = clean_weekdays(data["weekdays"])
	store(doc)
	return list_plan(user)


def delete_planned(user: str, name: str) -> list[dict]:
	owned(MEAL_PLAN, user, name, _("Meal"))
	# what was already eaten stays in the log
	frappe.db.set_value(MEAL_LOG, {"meal_plan": name, "user": user}, "meal_plan", None, update_modified=False)
	frappe.delete_doc(MEAL_PLAN, name, ignore_permissions=True)
	return list_plan(user)


def add_starter(user: str) -> list[dict]:
	if frappe.db.exists(MEAL_PLAN, {"user": user}):
		frappe.throw(_("You already have a meal plan."))
	for values in STARTER:
		save_planned(user, dict(zip(FIELDS, values, strict=True)))
	return list_plan(user)
