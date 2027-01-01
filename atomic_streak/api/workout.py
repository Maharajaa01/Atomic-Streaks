"""Workout endpoints (signed-in app user, own workouts only)."""

import frappe

from atomic_streak.api.habit import _data, _user
from atomic_streak.rate_limits import per_user
from atomic_streak.services import workouts


@frappe.whitelist(methods=["GET"])
def get_overview() -> dict:
	return workouts.overview(_user())


@frappe.whitelist(methods=["GET"])
def get_today() -> dict:
	return workouts.today_summary(_user())


@frappe.whitelist(methods=["GET"])
def get_session(name: str) -> dict:
	return workouts.get_session(_user(), name)


@frappe.whitelist(methods=["GET"])
def get_exercise_history(exercise: str) -> list[dict]:
	return workouts.exercise_history(_user(), exercise)


@frappe.whitelist(methods=["POST"])
@per_user(120)
def start_session(plan: str | None = None, date: str | None = None) -> dict:
	return workouts.start(_user(), plan or None, date or None)


@frappe.whitelist(methods=["POST"])
@per_user(1200)
def save_session(name: str, data) -> dict:
	return workouts.save_session(_user(), name, _data(data))


@frappe.whitelist(methods=["POST"])
@per_user(120)
def delete_session(name: str) -> dict:
	workouts.delete_session(_user(), name)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
@per_user(300)
def save_plan(data, name: str | None = None) -> dict:
	return workouts.save_plan(_user(), _data(data), name or None)


@frappe.whitelist(methods=["POST"])
@per_user(120)
def delete_plan(name: str) -> dict:
	workouts.delete_plan(_user(), name)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
@per_user(20)
def add_starter_plans() -> list[dict]:
	return workouts.add_starter(_user())
