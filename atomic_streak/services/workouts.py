"""Workout tracking: reusable workouts, and the sets done in each session.

Starting a workout copies its exercises into a session, so editing or deleting the workout later
never changes what was recorded. Each new set starts from the weight planned for it, or else from the
numbers of the last session that had the same exercise.
"""

from datetime import date

import frappe
from frappe import _

from atomic_streak.services.fitness import (
	WORKOUT_PLAN,
	WORKOUT_SESSION,
	WORKOUT_SET,
	owned,
	parse_day,
	rows,
	store,
	text,
	weekday,
)
from atomic_streak.services.fitness_streaks import workout_streak
from atomic_streak.utils import user_today

MAX_PLANS = 30
RECENT = 20
HISTORY = 12
SET_FIELDS = ("exercise", "measure", "unit", "target", "weight", "reps", "is_done")
EXERCISE_TEXT = ("exercise", "target", "measure", "unit")

# (title, weekday, [(exercise, target, measure)]): a common five-day split people can start from and edit
W, R, T = "Weight and reps", "Reps", "Time"
STARTER = [
	("Push", "Monday", [("Shoulder press", "8-10", W), ("Bench press", "8-10", W), ("Lateral raise", "12-15", W), ("Triceps pushdown", "10-12", W)]),
	("Pull", "Tuesday", [("Pull-up", "6-10", R), ("Seated row", "10-12", W), ("Face pull", "12-15", W), ("Biceps curl", "10-12", W), ("Hammer curl", "10-12", W)]),
	("Legs", "Thursday", [("Leg press", "10-12", W), ("Leg curl", "10-12", W), ("Calf raise", "12-15", W), ("Plank", "30-45", T)]),
	("Upper body", "Saturday", [("Incline press", "8-10", W), ("Chest-supported row", "8-10", W), ("Lateral raise", "12-15", W), ("Biceps curl", "10-12", W), ("Triceps extension", "10-12", W)]),
	("Legs and core", "Sunday", [("Goblet squat", "8-10", W), ("Hip thrust", "8-10", W), ("Walking lunge", "10", W), ("Calf raise", "12-15", W), ("Side plank", "20-40", T)]),
]


# ------------------------------------------------------------------ workouts (plans)
def _plan_out(doc) -> dict:
	return {
		"name": doc.name,
		"title": doc.title,
		"weekday": doc.weekday or "",
		"warmup": doc.warmup or "",
		"rest_seconds": doc.rest_seconds,
		"exercises": [{**{f: r.get(f) or "" for f in EXERCISE_TEXT}, "sets": r.sets, "weight": r.weight or 0} for r in doc.exercises],
	}


def _plans(user: str) -> list[dict]:
	names = frappe.get_all(WORKOUT_PLAN, filters={"user": user}, pluck="name", order_by="sort_order asc, creation asc")
	return [_plan_out(frappe.get_doc(WORKOUT_PLAN, n)) for n in names]


def save_plan(user: str, data: dict, name: str | None = None) -> dict:
	count = frappe.db.count(WORKOUT_PLAN, {"user": user})
	if not name and count >= MAX_PLANS:
		frappe.throw(_("You can have up to {0} workouts.").format(MAX_PLANS))
	doc = owned(WORKOUT_PLAN, user, name, _("Workout")) if name else frappe.new_doc(WORKOUT_PLAN)
	if doc.is_new():
		doc.user = user
		doc.sort_order = count + 1
	for f in ("title", "weekday", "warmup"):
		if f in data:
			doc.set(f, text(data, f))
	if "rest_seconds" in data:
		doc.rest_seconds = data["rest_seconds"]
	if "exercises" in data:
		doc.set("exercises", [])
		for r in rows(data["exercises"], _("Exercises")):
			doc.append("exercises", {"sets": r.get("sets"), "weight": r.get("weight"), **{f: text(r, f) for f in EXERCISE_TEXT}})
	store(doc)
	return _plan_out(doc)


def add_starter(user: str) -> list[dict]:
	if frappe.db.exists(WORKOUT_PLAN, {"user": user}):
		frappe.throw(_("You already have workouts."))
	for title, day, exercises in STARTER:
		save_plan(
			user,
			{
				"title": title,
				"weekday": day,
				"warmup": "5 minutes of cardio, then 2 light sets",
				"rest_seconds": 90,
				"exercises": [{"exercise": e, "sets": 3, "target": t, "measure": m} for e, t, m in exercises],
			},
		)
	return _plans(user)


def delete_plan(user: str, name: str) -> None:
	owned(WORKOUT_PLAN, user, name, _("Workout"))
	# what was already recorded stays
	frappe.db.set_value(WORKOUT_SESSION, {"workout_plan": name, "user": user}, "workout_plan", None, update_modified=False)
	frappe.delete_doc(WORKOUT_PLAN, name, ignore_permissions=True)


# ------------------------------------------------------------------ sessions
def _last_sets(user: str, exercise: str, before: date, exclude: str = "", sessions: int = 1) -> list[dict]:
	"""The most recent sessions (newest first) with completed sets of `exercise`, up to `before`."""
	found = frappe.db.sql(
		f"""select s.name, s.session_date from `tab{WORKOUT_SESSION}` s
		where s.user = %(user)s and s.session_date <= %(before)s and s.name != %(exclude)s
			and exists (select 1 from `tab{WORKOUT_SET}` x
				where x.parent = s.name and x.parenttype = %(dt)s and x.exercise = %(exercise)s and x.is_done = 1)
		order by s.session_date desc, s.creation desc limit {int(sessions)}""",
		{"user": user, "before": before, "exclude": exclude, "dt": WORKOUT_SESSION, "exercise": exercise},
		as_dict=True,
	)
	out = []
	for s in found:
		sets = frappe.get_all(
			WORKOUT_SET,
			filters={"parent": s.name, "parenttype": WORKOUT_SESSION, "exercise": exercise, "is_done": 1},
			fields=["measure", "unit", "weight", "reps"],
			order_by="idx asc",
		)
		out.append({"date": str(s.session_date), "sets": [dict(r) for r in sets]})
	return out


def _session_out(doc) -> dict:
	day = frappe.utils.getdate(doc.session_date)
	last = {}
	for exercise in dict.fromkeys(r.exercise for r in doc.sets):
		previous = _last_sets(doc.user, exercise, day, doc.name)
		if previous:
			last[exercise] = previous[0]
	return {
		"name": doc.name,
		"date": str(day),
		"title": doc.title,
		"workout_plan": doc.workout_plan or None,
		"warmup": doc.warmup or "",
		"rest_seconds": doc.rest_seconds,
		"is_finished": 1 if doc.is_finished else 0,
		"notes": doc.notes or "",
		"sets": [{f: r.get(f) for f in SET_FIELDS} for r in doc.sets],
		"last": last,
	}


def _summaries(user: str, filters: dict | None = None) -> list[dict]:
	sessions = frappe.get_all(
		WORKOUT_SESSION,
		filters={"user": user, **(filters or {})},
		fields=["name", "session_date", "title", "workout_plan", "is_finished"],
		order_by="session_date desc, creation desc",
		limit_page_length=RECENT,
	)
	counts = {s.name: [0, 0] for s in sessions}
	if sessions:
		for r in frappe.get_all(
			WORKOUT_SET,
			filters={"parent": ["in", list(counts)], "parenttype": WORKOUT_SESSION},
			fields=["parent", "is_done"],
			limit_page_length=0,
		):
			counts[r.parent][1] += 1
			counts[r.parent][0] += 1 if r.is_done else 0
	return [
		{
			"name": s.name,
			"date": str(s.session_date),
			"title": s.title,
			"workout_plan": s.workout_plan,
			"is_finished": s.is_finished,
			"sets_done": counts[s.name][0],
			"sets_total": counts[s.name][1],
		}
		for s in sessions
	]


def overview(user: str) -> dict:
	today = user_today(user)
	return {"today": str(today), "weekday": weekday(today), "plans": _plans(user), "sessions": _summaries(user), "streak": workout_streak(user)}


def today_summary(user: str) -> dict:
	"""The little that the Home card needs."""
	today = user_today(user)
	return {
		"planned": frappe.db.get_value(WORKOUT_PLAN, {"user": user, "weekday": weekday(today)}, "title"),
		"has_plans": bool(frappe.db.exists(WORKOUT_PLAN, {"user": user})),
		"sessions": _summaries(user, {"session_date": today}),
		"streak": workout_streak(user),
	}


def start(user: str, plan: str | None = None, day=None) -> dict:
	"""Open a session. Starting the same workout twice on one day returns the one already open."""
	day = parse_day(day, user)
	doc = frappe.new_doc(WORKOUT_SESSION)
	doc.update({"user": user, "session_date": day, "title": _("Workout"), "rest_seconds": 90})
	if plan:
		source = owned(WORKOUT_PLAN, user, plan, _("Workout"), for_update=True)  # a double tap waits here
		existing = frappe.db.get_value(WORKOUT_SESSION, {"user": user, "workout_plan": plan, "session_date": day, "is_finished": 0})
		if existing:
			return _session_out(frappe.get_doc(WORKOUT_SESSION, existing))
		doc.update({"title": source.title, "workout_plan": plan, "warmup": source.warmup, "rest_seconds": source.rest_seconds})
		for e in source.exercises:
			previous = _last_sets(user, e.exercise, day)
			before = [s for s in previous[0]["sets"] if s["unit"] == e.unit and s["measure"] == e.measure] if previous else []
			for i in range(e.sets):
				known = before[min(i, len(before) - 1)] if before else {}
				if e.weight and known.get("weight") != e.weight:
					known = {"weight": e.weight}  # the planned weight wins; old reps don't apply to it
				doc.append(
					"sets",
					{
						"exercise": e.exercise,
						"measure": e.measure,
						"unit": e.unit,
						"target": e.target,
						"weight": known.get("weight") or 0,
						"reps": known.get("reps") or 0,
					},
				)
	store(doc)
	return _session_out(doc)


def get_session(user: str, name: str) -> dict:
	return _session_out(owned(WORKOUT_SESSION, user, name, _("Workout")))


def save_session(user: str, name: str, data: dict) -> dict:
	"""Replace a session's sets and details with what the app shows."""
	doc = owned(WORKOUT_SESSION, user, name, _("Workout"), for_update=True)
	for f in ("title", "notes"):
		if f in data:
			doc.set(f, text(data, f))
	if data.get("date") and str(data["date"]) != str(doc.session_date):
		doc.session_date = parse_day(data["date"], user)
	if "is_finished" in data:
		doc.is_finished = 1 if data["is_finished"] else 0
	if "sets" in data:
		doc.set("sets", [])
		for r in rows(data["sets"], _("Sets")):
			row = {f: text(r, f) for f in ("exercise", "measure", "unit", "target")}
			doc.append("sets", {**row, "weight": r.get("weight"), "reps": r.get("reps"), "is_done": 1 if r.get("is_done") else 0})
	store(doc)
	return _session_out(doc)


def delete_session(user: str, name: str) -> None:
	owned(WORKOUT_SESSION, user, name, _("Workout"))
	frappe.delete_doc(WORKOUT_SESSION, name, ignore_permissions=True)


def exercise_history(user: str, exercise: str) -> list[dict]:
	return _last_sets(user, str(exercise or ""), user_today(user), sessions=HISTORY)
