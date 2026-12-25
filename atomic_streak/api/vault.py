"""My Vault endpoints (signed-in app user, own logins only, vault must be unlocked)."""

import frappe

from atomic_streak.api.habit import _data, _user
from atomic_streak.rate_limits import per_user
from atomic_streak.services import vault


@frappe.whitelist(methods=["GET"])
def get_status() -> dict:
	_user()
	return vault.status()


@frappe.whitelist(methods=["POST"])
@per_user(10, 15 * 60)  # password guessing is capped per person
def unlock(password: str) -> dict:
	_user()
	return vault.unlock(password)


@frappe.whitelist(methods=["POST"])
def lock() -> dict:
	_user()
	return vault.lock()


@frappe.whitelist(methods=["GET"])
def get_items() -> list[dict]:
	user = _user()
	vault.require_unlocked()
	return vault.list_items(user)


@frappe.whitelist(methods=["POST"])
@per_user(300)
def save_item(data, name: str | None = None) -> dict:
	user = _user()
	vault.require_unlocked()
	return vault.save(user, _data(data), name or None)


@frappe.whitelist(methods=["POST"])
@per_user(300)
def reveal(name: str) -> dict:
	user = _user()
	vault.require_unlocked()
	return vault.reveal(user, name)


@frappe.whitelist(methods=["POST"])
@per_user(300)
def delete_item(name: str) -> dict:
	user = _user()
	vault.require_unlocked()
	vault.delete(user, name)
	return {"ok": True}
