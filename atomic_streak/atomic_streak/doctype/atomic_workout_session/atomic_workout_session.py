import frappe
from frappe import _
from frappe.model.document import Document

from atomic_streak.doc_mixins import OwnedDocument
from atomic_streak.services.fitness import WORKOUT_PLAN, clean_exercise, clean_int, clean_number
from atomic_streak.utils import clean_text

MAX_SETS = 200


class AtomicWorkoutSession(OwnedDocument, Document):
	def validate(self):
		self.validate_owner()
		self.assert_same_user(WORKOUT_PLAN, self.workout_plan, _("Workout"))
		self.title = clean_text(self.title, _("Workout name"), 80, required=True)
		self.warmup = clean_text(self.warmup, _("Warm-up"), 140)
		self.notes = clean_text(self.notes, _("Notes"), 1000)
		self.rest_seconds = clean_int(self.rest_seconds, _("Rest"), 0, 600)
		if len(self.sets) > MAX_SETS:
			frappe.throw(_("A workout can have up to {0} sets.").format(MAX_SETS))
		for row in self.sets:
			clean_exercise(row)
			row.weight = clean_number(row.weight, _("Weight"), 2000)
			row.reps = clean_int(row.reps, _("Reps"), 0, 10000)
			row.is_done = 1 if row.is_done else 0
		if self.is_finished and not self.finished_at:
			self.finished_at = frappe.utils.now_datetime()
		elif not self.is_finished:
			self.finished_at = None

	def on_trash(self):
		self.on_trash_owner_check()
