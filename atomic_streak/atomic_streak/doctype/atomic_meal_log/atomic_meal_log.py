from frappe import _
from frappe.model.document import Document

from atomic_streak.doc_mixins import OwnedDocument
from atomic_streak.services.fitness import MEAL_PLAN, clean_meal


class AtomicMealLog(OwnedDocument, Document):
	def validate(self):
		self.validate_owner()
		self.assert_same_user(MEAL_PLAN, self.meal_plan, _("Meal"))
		clean_meal(self)

	def on_trash(self):
		self.on_trash_owner_check()
