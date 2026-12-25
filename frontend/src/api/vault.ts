/**
 * My Vault: saved sign-in details. Passwords are only ever fetched one at a time with a POST
 * (never a GET), so they are never written to the offline read cache.
 */
import { call } from "./client"
import type { VaultItem, VaultStatus } from "./types"

export interface VaultItemInput {
	title: string
	site_url: string
	username: string
	/** omit to keep the saved password; "" removes it */
	password?: string
	notes: string
	is_favorite: boolean
}

export const getVaultStatus = () => call<VaultStatus>("vault.get_status")
export const unlockVault = (password: string) => call<VaultStatus>("vault.unlock", { password }, { method: "POST" })
export const lockVault = () => call<VaultStatus>("vault.lock", {}, { method: "POST" })
export const getVaultItems = () => call<VaultItem[]>("vault.get_items")
export const saveVaultItem = (data: Partial<VaultItemInput>, name?: string) =>
	call<VaultItem>("vault.save_item", { data, name }, { method: "POST" })
export const revealVaultPassword = (name: string) => call<{ name: string; password: string }>("vault.reveal", { name }, { method: "POST" })
export const deleteVaultItem = (name: string) => call<{ ok: boolean }>("vault.delete_item", { name }, { method: "POST" })

/** A random password from the browser's cryptographic generator. */
export function generatePassword(length = 20): string {
	const sets = ["ABCDEFGHJKLMNPQRSTUVWXYZ", "abcdefghijkmnopqrstuvwxyz", "23456789", "!@#$%^&*-_=+?"]
	const all = sets.join("")
	const pick = (chars: string) => {
		// rejection sampling keeps every character equally likely
		const limit = 256 - (256 % chars.length)
		const buf = new Uint8Array(1)
		do crypto.getRandomValues(buf)
		while (buf[0]! >= limit)
		return chars[buf[0]! % chars.length]!
	}
	const out = sets.map(pick) // at least one of each kind
	while (out.length < length) out.push(pick(all))
	// Fisher–Yates shuffle with unbiased indices
	for (let i = out.length - 1; i > 0; i--) {
		const range = i + 1
		const limit = Math.floor(0x100000000 / range) * range
		const buf = new Uint32Array(1)
		do crypto.getRandomValues(buf)
		while (buf[0]! >= limit)
		const j = buf[0]! % range
		;[out[i], out[j]] = [out[j]!, out[i]!]
	}
	return out.join("")
}
