"""Names and checks shared by workout and meal tracking."""

import math
from datetime import date, timedelta

import frappe
from frappe import _

from atomic_streak.constants import WEEKDAYS
from atomic_streak.utils import clean_hhmm, clean_text, user_today

WORKOUT_PLAN = "Atomic Workout Plan"
WORKOUT_SESSION = "Atomic Workout Session"
WORKOUT_SET = "Atomic Workout Set"
MEAL_PLAN = "Atomic Meal Plan"
MEAL_LOG = "Atomic Meal Log"

MEASURES = ("Weight and reps", "Reps", "Time")
UNITS = ("kg", "lbs")
DAYS_BACK = 90  # how far back a workout or meal can be added


def clean_number(value, label: str, highest: float) -> float:
	try:
		number = float(value or 0)
	except (TypeError, ValueError):
		number = math.nan
	if not math.isfinite(number) or number < 0 or number > highest:
		frappe.throw(_("{0} must be a number from 0 to {1}.").format(label, highest))
	return number


def clean_int(value, label: str, lowest: int, highest: int) -> int:
	number = int(clean_number(value, label, highest))
	if number < lowest:
		frappe.throw(_("{0} must be at least {1}.").format(label, lowest))
	return number


def clean_exercise(row) -> None:
	row.exercise = " ".join(clean_text(row.exercise, _("Exercise"), 80, required=True).split())
	row.target = clean_text(row.target, _("Target"), 20)
	row.measure = row.measure if row.measure in MEASURES else MEASURES[0]
	row.unit = row.unit if row.unit in UNITS else UNITS[0]


def clean_meal(doc) -> None:
	doc.title = clean_text(doc.title, _("Meal name"), 80, required=True)
	doc.meal_time = clean_hhmm(doc.meal_time, _("Time"))
	doc.foods = clean_text(doc.foods, _("What to eat"), 500)
	doc.protein = clean_number(doc.protein, _("Protein"), 1000)
	doc.calories = clean_int(doc.calories, _("Calories"), 0, 10000)


def clean_weekdays(value) -> str:
	"""Comma-separated weekdays in week order. Every day is stored as an empty string."""
	names = value if isinstance(value, list) else (value or "").split(",")
	names = {str(n).strip() for n in names} - {""}
	if names - set(WEEKDAYS):
		frappe.throw(_("Days must be weekday names."))
	return "" if len(names) == 7 else ",".join(d for d in WEEKDAYS if d in names)


def text(data: dict, key: str) -> str:
	value = data.get(key)
	return "" if value is None else str(value)


def parse_day(value, user: str) -> date:
	"""A date the user may log for: today (the default) or up to DAYS_BACK days ago."""
	today = user_today(user)
	day = read_day(value) or today
	if day > today:
		frappe.throw(_("You can't log something for a day that hasn't come yet."))
	if day < today - timedelta(days=DAYS_BACK):
		frappe.throw(_("You can go back at most {0} days.").format(DAYS_BACK))
	return day


def read_day(value) -> date | None:
	try:
		return frappe.utils.getdate(value) if value else None
	except Exception:
		frappe.throw(_("Date must be a date like 2026-12-31."))


def weekday(day: date) -> str:
	return WEEKDAYS[day.weekday()]


def owned(doctype: str, user: str, name: str, label: str, for_update: bool = False):
	# same message whether it doesn't exist or belongs to someone else
	if not name or not isinstance(name, str) or frappe.db.get_value(doctype, name, "user") != user:
		frappe.throw(_("{0} not found.").format(label), frappe.DoesNotExistError)
	return frappe.get_doc(doctype, name, for_update=for_update)


def store(doc) -> None:
	if doc.is_new():
		doc.insert(ignore_permissions=True)
	else:
		doc.save(ignore_permissions=True)


def rows(value, label: str) -> list[dict]:
	if not isinstance(value, list) or not all(isinstance(r, dict) for r in value):
		frappe.throw(_("{0} must be a list.").format(label))
	return value
