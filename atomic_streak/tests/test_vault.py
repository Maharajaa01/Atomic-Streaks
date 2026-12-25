"""My Vault tests: encryption at rest, locking, ownership and cleanup.

Everything is created inside the test transaction and rolled back afterwards.

Run:  CI=1 bench --site <site> run-tests --module atomic_streak.tests.test_vault
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils.password import update_password

from atomic_streak.constants import VAULT_ITEM
from atomic_streak.services import vault
from atomic_streak.tests.test_ownership import ALICE, BOB, DOMAIN, make_user

ACCOUNT_PWD = "Vault-Test-Account-9!"


def auth_rows(name):
	# __Auth has no `modified` column, so frappe.db.get_value/exists can't query it
	return frappe.db.sql("select password from `__Auth` where doctype=%s and name=%s", (VAULT_ITEM, name), pluck=True)


class TestVault(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_user(ALICE)
		make_user(BOB)
		update_password(ALICE, ACCOUNT_PWD)

	def setUp(self):
		frappe.set_user(ALICE)

	def tearDown(self):
		vault.lock()
		frappe.set_user("Administrator")

	def add(self, **kw):
		return vault.save(ALICE, {"title": "Vault-Bank", "username": "alice", "password": "s3cret pass ", **kw})

	# ------------------------------------------------------------------ storage
	def test_password_encrypted_and_never_listed(self):
		item = self.add()
		self.assertTrue(item["has_password"])
		self.assertNotIn("password", item)
		raw = frappe.db.get_value(VAULT_ITEM, item["name"], "password")
		self.assertNotIn("s3cret", raw)
		stored = auth_rows(item["name"])
		self.assertEqual(len(stored), 1)
		self.assertNotIn("s3cret", stored[0])
		for row in vault.list_items(ALICE):
			self.assertNotIn("password", row)
		# kept exactly as typed, trailing space included
		self.assertEqual(vault.reveal(ALICE, item["name"])["password"], "s3cret pass ")

	def test_edit_without_password_keeps_it_and_empty_clears_it(self):
		item = self.add()
		vault.save(ALICE, {"title": "Vault-Bank-2"}, item["name"])
		self.assertEqual(vault.reveal(ALICE, item["name"])["password"], "s3cret pass ")
		vault.save(ALICE, {"password": "new-one"}, item["name"])
		self.assertEqual(vault.reveal(ALICE, item["name"])["password"], "new-one")
		cleared = vault.save(ALICE, {"password": ""}, item["name"])
		self.assertFalse(cleared["has_password"])
		self.assertEqual(vault.reveal(ALICE, item["name"])["password"], "")

	def test_url_cleaning(self):
		self.assertEqual(self.add(site_url="example.com/login")["site_url"], "https://example.com/login")
		self.assertEqual(self.add(site_url="http://intranet")["site_url"], "http://intranet")
		self.assertEqual(self.add(site_url="localhost:8080")["site_url"], "https://localhost:8080")
		for bad in ("javascript:alert(1)//x", "data:text/html,x", "ftp://files.example.com", "https://a b.com"):
			with self.assertRaises(frappe.ValidationError, msg=bad):
				self.add(site_url=bad)

	def test_dummy_password_rejected(self):
		with self.assertRaises(frappe.ValidationError):
			self.add(password="*****")

	# ------------------------------------------------------------------ lock
	def test_unlock_needs_correct_account_password(self):
		vault.lock()
		self.assertFalse(vault.is_unlocked())
		with self.assertRaises(vault.VaultLockedError):
			vault.require_unlocked()
		with self.assertRaises(frappe.ValidationError):
			vault.unlock("wrong")
		self.assertFalse(vault.is_unlocked())
		self.assertTrue(vault.unlock(ACCOUNT_PWD)["unlocked"])
		vault.require_unlocked()
		vault.lock()
		self.assertFalse(vault.is_unlocked())

	# ------------------------------------------------------------------ isolation
	def test_other_users_cannot_see_or_touch(self):
		item = self.add(title="Vault-Alice-Only")
		frappe.set_user(BOB)
		self.assertNotIn("Vault-Alice-Only", [i["title"] for i in vault.list_items(BOB)])
		for fn in (lambda: vault.reveal(BOB, item["name"]), lambda: vault.save(BOB, {"title": "x"}, item["name"]), lambda: vault.delete(BOB, item["name"])):
			with self.assertRaises(frappe.DoesNotExistError):
				fn()

	def test_delete_removes_encrypted_password(self):
		item = self.add()
		vault.delete(ALICE, item["name"])
		self.assertFalse(frappe.db.exists(VAULT_ITEM, item["name"]))
		self.assertFalse(auth_rows(item["name"]))

	def test_deleting_user_removes_vault_and_passwords(self):
		email = f"dave@{DOMAIN}"
		make_user(email)
		frappe.set_user(email)
		item = vault.save(email, {"title": "Vault-Dave", "password": "pw"})
		frappe.set_user("Administrator")
		frappe.delete_doc("User", email)
		self.assertFalse(frappe.db.exists(VAULT_ITEM, item["name"]))
		self.assertFalse(auth_rows(item["name"]))
