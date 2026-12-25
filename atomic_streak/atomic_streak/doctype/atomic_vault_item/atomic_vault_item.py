import re

import frappe
from frappe import _
from frappe.model.document import Document

from atomic_streak.doc_mixins import OwnedDocument
from atomic_streak.utils import clean_text

MAX_PASSWORD = 500
# "name:" not followed by a digit is a scheme ("javascript:x"); "host:8080" is a port
SCHEME = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*):(?!\d)")


class AtomicVaultItem(OwnedDocument, Document):
	def validate(self):
		self.validate_owner()
		self.title = clean_text(self.title, _("Name"), 140, required=True)
		self.username = clean_text(self.username, _("Username"), 254)
		self.notes = clean_text(self.notes, _("Notes"), 2000)
		self.site_url = clean_url(self.site_url)
		# the password is kept exactly as typed (no trimming); Frappe encrypts it on save
		if self.password and len(self.password) > MAX_PASSWORD:
			frappe.throw(_("Password can be at most {0} characters.").format(MAX_PASSWORD))

	def on_trash(self):
		self.on_trash_owner_check()


def clean_url(value: str | None) -> str:
	"""Plain http(s) links only, so a saved "URL" can never be a javascript: link in the app."""
	url = (value or "").strip()
	if not url:
		return ""
	if len(url) > 500:
		frappe.throw(_("Site URL can be at most 500 characters."))
	if any(c.isspace() or c in "<>\"'" for c in url):
		frappe.throw(_("Site URL can't contain spaces or quotes."))
	m = SCHEME.match(url)
	scheme = m.group(1).lower() if m else ""
	if not scheme:
		url = "https://" + url
	elif scheme not in ("http", "https"):
		frappe.throw(_("Site URL must start with http:// or https://."))
	return url
