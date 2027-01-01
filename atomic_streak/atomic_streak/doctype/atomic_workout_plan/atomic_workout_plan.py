import frappe
from frappe import _
from frappe.model.document import Document

from atomic_streak.constants import WEEKDAYS
from atomic_streak.doc_mixins import OwnedDocument
from atomic_streak.services.fitness import clean_exercise, clean_int, clean_number
from atomic_streak.utils import clean_text

MAX_EXERCISES = 20
MAX_SETS = 10


class AtomicWorkoutPlan(OwnedDocument, Document):
	def validate(self):
		self.validate_owner()
		self.title = clean_text(self.title, _("Workout name"), 80, required=True)
		self.warmup = clean_text(self.warmup, _("Warm-up"), 140)
		self.weekday = self.weekday if self.weekday in WEEKDAYS else ""
		self.rest_seconds = clean_int(self.rest_seconds, _("Rest"), 0, 600)
		if not self.exercises:
			frappe.throw(_("Add at least one exercise."))
		if len(self.exercises) > MAX_EXERCISES:
			frappe.throw(_("A workout can have up to {0} exercises.").format(MAX_EXERCISES))
		seen = set()
		for row in self.exercises:
			clean_exercise(row)
			row.sets = clean_int(row.sets, _("Sets"), 1, MAX_SETS)
			row.weight = clean_number(row.weight, _("Weight"), 2000) if row.measure == "Weight and reps" else 0
			if row.exercise.lower() in seen:
				frappe.throw(_("{0} is in this workout twice.").format(row.exercise))
			seen.add(row.exercise.lower())

	def on_trash(self):
		self.on_trash_owner_check()
