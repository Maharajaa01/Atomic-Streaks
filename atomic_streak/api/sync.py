"""Update workouts and meals from outside the app.

Sign in with the app user's own Frappe API key: `Authorization: token <api_key>:<api_secret>`.
Like every other endpoint, these only ever touch that user's own records.
"""

import frappe

from atomic_streak.api.habit import _user
from atomic_streak.rate_limits import per_user
from atomic_streak.services import sync


def _list(value):
	return frappe.parse_json(value) if isinstance(value, str) else value


@frappe.whitelist(methods=["GET"])
def get_data(date: str | None = None) -> dict:
	return sync.get_data(_user(), date or None)


@frappe.whitelist(methods=["POST"])
@per_user(120)
def save_workout_plans(workouts) -> list[dict]:
	return sync.save_workout_plans(_user(), _list(workouts))


@frappe.whitelist(methods=["POST"])
@per_user(120)
def save_meal_plan(meals) -> list[dict]:
	return sync.save_meal_plan(_user(), _list(meals))


@frappe.whitelist(methods=["POST"])
@per_user(120)
def log_workout(title: str, sets, date: str | None = None, notes: str | None = None, finished=1) -> dict:
	done = str(finished).strip().lower() in ("1", "true")
	return sync.log_workout(_user(), title, _list(sets), date or None, notes, done)


@frappe.whitelist(methods=["POST"])
@per_user(120)
def log_meals(meals, date: str | None = None) -> dict:
	return sync.log_meals(_user(), _list(meals), date or None)
