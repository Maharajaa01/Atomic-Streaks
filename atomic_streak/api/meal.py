"""Meal endpoints (signed-in app user, own meals only)."""

import frappe

from atomic_streak.api.habit import _data, _user
from atomic_streak.rate_limits import per_user
from atomic_streak.services import meals


@frappe.whitelist(methods=["GET"])
def get_day(date: str | None = None) -> dict:
	return meals.get_day(_user(), date or None)


@frappe.whitelist(methods=["GET"])
def get_plan() -> list[dict]:
	return meals.list_plan(_user())


@frappe.whitelist(methods=["POST"])
@per_user(1200)
def set_eaten(plan: str, date: str | None = None, eaten=1) -> dict:
	return meals.set_eaten(_user(), plan, date or None, str(eaten).strip().lower() in ("1", "true"))


@frappe.whitelist(methods=["POST"])
@per_user(300)
def save_log(data, date: str | None = None, name: str | None = None, plan: str | None = None) -> dict:
	return meals.save_log(_user(), _data(data), date or None, name or None, plan or None)


@frappe.whitelist(methods=["POST"])
@per_user(300)
def delete_log(name: str) -> dict:
	return meals.delete_log(_user(), name)


@frappe.whitelist(methods=["POST"])
@per_user(300)
def save_planned_meal(data, name: str | None = None) -> list[dict]:
	return meals.save_planned(_user(), _data(data), name or None)


@frappe.whitelist(methods=["POST"])
@per_user(120)
def delete_planned_meal(name: str) -> list[dict]:
	return meals.delete_planned(_user(), name)


@frappe.whitelist(methods=["POST"])
@per_user(20)
def add_starter_plan() -> list[dict]:
	return meals.add_starter(_user())
