"""Workout and meal streaks, worked out from the logs each time (nothing is stored).

They follow the habit streak rules: a planned day that was missed ends the streak, a day with
nothing planned never does, and today can still be done. One difference: a workout on a rest day
counts too. A day is done once one set, or one meal, is ticked.
"""

from datetime import date, timedelta

import frappe
from frappe.utils import getdate

from atomic_streak.constants import MEAL_LOG, MEAL_PLAN, WEEKDAYS, WORKOUT_PLAN, WORKOUT_SESSION, WORKOUT_SET
from atomic_streak.utils import user_today


def day_streak(done: set[date], due: set[int], today: date) -> dict:
	"""`due` holds the planned weekdays (Monday is 0). With none planned, every day is due."""
	due = due or set(range(7))
	run = longest = 0
	day = min(done, default=today)
	while day <= today:
		if day in done:
			run += 1
			longest = max(longest, run)
		elif day.weekday() in due and day != today:
			run = 0
		day += timedelta(days=1)

	monday = today - timedelta(days=today.weekday())
	first = min(done, default=today)
	week = []
	for day in (monday + timedelta(days=i) for i in range(7)):
		if day in done:
			state = "done"
		elif day.weekday() not in due:
			state = "rest"
		else:
			state = "missed" if first < day < today else "open"
		week.append({"date": str(day), "state": state})
	return {
		"current": run,
		"longest": longest,
		"done_today": today in done,
		"due_today": today.weekday() in due,
		"week": week,
	}


def workout_streak(user: str) -> dict:
	days = frappe.db.sql_list(
		f"""select distinct s.session_date from `tab{WORKOUT_SESSION}` s
		join `tab{WORKOUT_SET}` x on x.parent = s.name and x.parenttype = %(dt)s and x.is_done = 1
		where s.user = %(user)s""",
		{"user": user, "dt": WORKOUT_SESSION},
	)
	planned = frappe.get_all(WORKOUT_PLAN, filters={"user": user, "weekday": ["in", WEEKDAYS]}, pluck="weekday")
	return day_streak({getdate(d) for d in days}, {WEEKDAYS.index(w) for w in planned}, user_today(user))


def meal_streak(user: str) -> dict:
	days = frappe.get_all(MEAL_LOG, filters={"user": user}, pluck="log_date", distinct=True, order_by="log_date asc")
	due: set[int] = set()
	for weekdays in frappe.get_all(MEAL_PLAN, filters={"user": user}, pluck="weekdays"):
		due |= {WEEKDAYS.index(w) for w in (weekdays.split(",") if weekdays else WEEKDAYS)}
	return day_streak({getdate(d) for d in days}, due, user_today(user))
