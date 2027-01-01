from frappe.model.document import Document

from atomic_streak.doc_mixins import OwnedDocument
from atomic_streak.services.fitness import clean_meal, clean_weekdays


class AtomicMealPlan(OwnedDocument, Document):
	def validate(self):
		self.validate_owner()
		clean_meal(self)
		self.weekdays = clean_weekdays(self.weekdays)

	def on_trash(self):
		self.on_trash_owner_check()
