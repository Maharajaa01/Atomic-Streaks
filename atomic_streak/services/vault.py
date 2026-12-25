"""My Vault: saved sign-in details (site, username, password, notes) for one user.

Security model:
* Passwords are stored by Frappe's Password field: encrypted (Fernet) with the site's
  encryption_key in the __Auth table. The vault row itself only holds asterisks.
* The vault is locked by default. Opening it needs the account password again; that unlocks it
  for this browser session only (keyed by session id) for UNLOCK_MINUTES, extended while in use.
* Lists never contain passwords. A password is only sent when the user asks to see/copy one
  (a POST, so the app's offline read cache never stores it).
"""

import frappe
from frappe import _
from frappe.utils.password import check_password, get_decrypted_password

from atomic_streak.constants import VAULT_ITEM

UNLOCK_MINUTES = 10
MAX_ITEMS = 1000
FIELDS = ("title", "site_url", "username", "notes", "is_favorite")
OUT_FIELDS = ["name", "title", "site_url", "username", "notes", "is_favorite", "password", "modified", "last_revealed"]


class VaultLockedError(frappe.PermissionError):
	pass


# ------------------------------------------------------------------ lock / unlock
def _lock_key() -> str:
	sid = getattr(frappe.session, "sid", None) or frappe.session.user
	return f"atomic:vault:unlocked:{sid}"


def unlock(account_password: str) -> dict:
	"""Re-check the signed-in account's own password (the real session user, so Administrator
	acting as another user still proves it is Administrator)."""
	if not account_password:
		frappe.throw(_("Enter your account password to open the vault."))
	try:
		check_password(frappe.session.user, account_password, delete_tracker_cache=False)
	except frappe.AuthenticationError:
		frappe.throw(_("That password isn't right."))
	frappe.cache.set_value(_lock_key(), 1, expires_in_sec=UNLOCK_MINUTES * 60)
	_debug("unlock", is_unlocked())
	return status()


def lock() -> dict:
	frappe.cache.delete_value(_lock_key())
	return {"unlocked": False, "minutes": UNLOCK_MINUTES}


def is_unlocked() -> bool:
	# expires=True: never memoise in frappe.local, the lock can change within one request
	return bool(frappe.cache.get_value(_lock_key(), expires=True))


def status() -> dict:
	return {"unlocked": is_unlocked(), "minutes": UNLOCK_MINUTES}


def _debug(where: str, found) -> None:  # TEMP diagnostics
	import hashlib

	sid = getattr(frappe.session, "sid", None) or ""
	path = frappe.request.path if getattr(frappe, "request", None) else "-"
	frappe.logger("atomic_vault_debug").info(
		f"{where} path={path} pid={__import__('os').getpid()} sid#={hashlib.sha256(sid.encode()).hexdigest()[:8]} sidlen={len(sid)} found={found}"
	)


def require_unlocked() -> None:
	_debug("require", is_unlocked())
	if not is_unlocked():
		raise VaultLockedError(_("Your vault is locked. Enter your account password to open it."))
	# still in use: keep it open for another UNLOCK_MINUTES
	frappe.cache.set_value(_lock_key(), 1, expires_in_sec=UNLOCK_MINUTES * 60)


# ------------------------------------------------------------------ items
def _owned(user: str, name: str):
	if not name or frappe.db.get_value(VAULT_ITEM, name, "user") != user:
		frappe.throw(_("Saved login not found."), frappe.DoesNotExistError)
	return frappe.get_doc(VAULT_ITEM, name)


def serialize(row) -> dict:
	return {
		"name": row.get("name"),
		"title": row.get("title"),
		"site_url": row.get("site_url") or "",
		"username": row.get("username") or "",
		"notes": row.get("notes") or "",
		"is_favorite": 1 if row.get("is_favorite") else 0,
		"has_password": bool(row.get("password")),
		"modified": str(row.get("modified")) if row.get("modified") else None,
	}


def list_items(user: str) -> list[dict]:
	rows = frappe.get_all(
		VAULT_ITEM,
		filters={"user": user},
		fields=OUT_FIELDS,
		order_by="is_favorite desc, title asc",
		limit_page_length=MAX_ITEMS,
	)
	return [serialize(r) for r in rows]


def save(user: str, data: dict, name: str | None = None) -> dict:
	doc = _owned(user, name) if name else frappe.new_doc(VAULT_ITEM)
	if doc.is_new() and frappe.db.count(VAULT_ITEM, {"user": user}) >= MAX_ITEMS:
		frappe.throw(_("The vault can hold up to {0} logins.").format(MAX_ITEMS))
	doc.user = user
	for f in FIELDS:
		if f in data:
			doc.set(f, data[f])
	doc.is_favorite = 1 if doc.is_favorite else 0
	if "password" in data:
		pwd = data.get("password") or ""
		if not isinstance(pwd, str):
			frappe.throw(_("Invalid password."))
		if pwd and doc.is_dummy_password(pwd):
			frappe.throw(_("A password made only of * characters can't be saved."))
		doc.password = pwd  # empty removes the saved password
	if doc.is_new():
		doc.insert(ignore_permissions=True)
	else:
		doc.save(ignore_permissions=True)
	return serialize(doc.as_dict())


def reveal(user: str, name: str) -> dict:
	doc = _owned(user, name)
	password = get_decrypted_password(VAULT_ITEM, doc.name, "password", raise_exception=False) or ""
	frappe.db.set_value(VAULT_ITEM, doc.name, "last_revealed", frappe.utils.now_datetime(), update_modified=False)
	return {"name": doc.name, "password": password}


def delete(user: str, name: str) -> None:
	_owned(user, name)
	frappe.delete_doc(VAULT_ITEM, name, ignore_permissions=True)  # also drops its __Auth row
