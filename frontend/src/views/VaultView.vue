<script setup lang="ts">
/**
 * My Vault: saved sites, usernames and passwords.
 *
 * Locked until the account password is entered again. Passwords are fetched one at a time only
 * when shown or copied, hidden again after a short while, and everything is dropped from memory
 * when the vault is locked or this page is left.
 */
import { Copy, ExternalLink, Eye, EyeOff, KeyRound, Lock, Plus, RefreshCw, Search, ShieldCheck, Sparkles, Star, Trash2, UserRound } from "lucide-vue-next"
import { computed, onBeforeUnmount, onMounted, ref } from "vue"

import { ApiError } from "@/api/client"
import type { VaultItem } from "@/api/types"
import {
	deleteVaultItem,
	generatePassword,
	getVaultItems,
	getVaultStatus,
	lockVault,
	revealVaultPassword,
	saveVaultItem,
	unlockVault,
} from "@/api/vault"
import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import PageHeader from "@/components/ui/PageHeader.vue"
import PasswordField from "@/components/ui/PasswordField.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import TextField from "@/components/ui/TextField.vue"
import { useConfirm } from "@/stores/confirm"
import { useToast } from "@/stores/toast"

const toast = useToast()
const confirm = useConfirm()

const REVEAL_SECONDS = 30
const state = ref<"loading" | "locked" | "open" | "error">("loading")
const minutes = ref(10)
const error = ref("")
const items = ref<VaultItem[]>([])
const query = ref("")

const isLocked = (e: unknown) => e instanceof ApiError && /VaultLockedError/.test(e.excType)

/** Forget everything secret held by this page. */
function wipe() {
	items.value = []
	for (const t of hideTimers.values()) clearTimeout(t)
	hideTimers.clear()
	shown.value = {}
	editing.value = null
}

function handle(e: unknown) {
	if (isLocked(e)) {
		wipe()
		state.value = "locked"
		toast.error("Your vault locked itself. Enter your password to open it again.")
	} else toast.error((e as Error).message)
}

async function load() {
	error.value = ""
	try {
		items.value = await getVaultItems()
		state.value = "open"
	} catch (e) {
		if (isLocked(e)) state.value = "locked"
		else {
			error.value = (e as Error).message
			state.value = "error"
		}
	}
}

onMounted(async () => {
	try {
		const s = await getVaultStatus()
		minutes.value = s.minutes
		if (s.unlocked) await load()
		else state.value = "locked"
	} catch (e) {
		error.value = (e as Error).message
		state.value = "error"
	}
})
onBeforeUnmount(wipe)

// ------------------------------------------------------------------ lock / unlock
const accountPassword = ref("")
const unlocking = ref(false)
const unlockError = ref("")

async function unlock() {
	if (!accountPassword.value) return
	unlocking.value = true
	unlockError.value = ""
	try {
		const s = await unlockVault(accountPassword.value)
		minutes.value = s.minutes
		accountPassword.value = ""
		await load()
	} catch (e) {
		unlockError.value = (e as Error).message
	} finally {
		unlocking.value = false
	}
}

async function lock() {
	wipe()
	state.value = "locked"
	try {
		await lockVault()
	} catch {
		/* the server lock also runs out on its own */
	}
}

// ------------------------------------------------------------------ list
const filtered = computed(() => {
	const q = query.value.trim().toLowerCase()
	if (!q) return items.value
	return items.value.filter((i) => [i.title, i.site_url, i.username, i.notes].some((v) => v.toLowerCase().includes(q)))
})

function host(url: string): string {
	try {
		return new URL(url).host
	} catch {
		return url
	}
}

async function copy(text: string, what: string) {
	try {
		await navigator.clipboard.writeText(text)
		toast.success(`${what} copied`)
	} catch {
		toast.error("Couldn't copy on this device.")
	}
}

/** Passwords currently on screen, by item name. */
const shown = ref<Record<string, string>>({})
const hideTimers = new Map<string, ReturnType<typeof setTimeout>>()
const revealing = ref(new Set<string>())

function hide(name: string) {
	const { [name]: _gone, ...rest } = shown.value
	shown.value = rest
	clearTimeout(hideTimers.get(name))
	hideTimers.delete(name)
}

async function fetchPassword(item: VaultItem): Promise<string | null> {
	if (shown.value[item.name] !== undefined) return shown.value[item.name]!
	revealing.value.add(item.name)
	try {
		return (await revealVaultPassword(item.name)).password
	} catch (e) {
		handle(e)
		return null
	} finally {
		revealing.value.delete(item.name)
	}
}

async function toggleShow(item: VaultItem) {
	if (shown.value[item.name] !== undefined) return hide(item.name)
	const pwd = await fetchPassword(item)
	if (pwd === null) return
	shown.value = { ...shown.value, [item.name]: pwd }
	hideTimers.set(
		item.name,
		setTimeout(() => hide(item.name), REVEAL_SECONDS * 1000),
	)
}

async function copyPassword(item: VaultItem) {
	const pwd = await fetchPassword(item)
	if (pwd !== null) await copy(pwd, "Password")
}

async function toggleFavorite(item: VaultItem) {
	const next = item.is_favorite ? 0 : 1
	item.is_favorite = next
	try {
		await saveVaultItem({ is_favorite: !!next }, item.name)
		items.value = [...items.value].sort((a, b) => b.is_favorite - a.is_favorite || a.title.localeCompare(b.title))
	} catch (e) {
		item.is_favorite = next ? 0 : 1
		handle(e)
	}
}

// ------------------------------------------------------------------ editor
interface Draft {
	name: string | null
	title: string
	site_url: string
	username: string
	password: string
	/** editing: the password box starts empty; only a typed value replaces the saved one */
	passwordTouched: boolean
	hadPassword: boolean
	removePassword: boolean
	notes: string
	is_favorite: boolean
}
const editing = ref<Draft | null>(null)
const saving = ref(false)

function openNew() {
	editing.value = {
		name: null,
		title: query.value.trim(),
		site_url: "",
		username: "",
		password: "",
		passwordTouched: false,
		hadPassword: false,
		removePassword: false,
		notes: "",
		is_favorite: false,
	}
}

function openEdit(i: VaultItem) {
	editing.value = {
		name: i.name,
		title: i.title,
		site_url: i.site_url,
		username: i.username,
		password: "",
		passwordTouched: false,
		hadPassword: i.has_password,
		removePassword: false,
		notes: i.notes,
		is_favorite: !!i.is_favorite,
	}
}

function suggest() {
	if (!editing.value) return
	editing.value.password = generatePassword()
	editing.value.passwordTouched = true
	editing.value.removePassword = false
}

async function save() {
	const d = editing.value
	if (!d) return
	if (!d.title.trim()) return toast.error("Give this login a name, e.g. the site's name.")
	saving.value = true
	try {
		const data: Parameters<typeof saveVaultItem>[0] = {
			title: d.title.trim(),
			site_url: d.site_url.trim(),
			username: d.username.trim(),
			notes: d.notes.trim(),
			is_favorite: d.is_favorite,
		}
		if (d.removePassword) data.password = ""
		else if (!d.name || d.password) data.password = d.password
		await saveVaultItem(data, d.name ?? undefined)
		if (d.name) hide(d.name)
		editing.value = null
		await load()
		toast.success("Saved to your vault")
	} catch (e) {
		handle(e)
	} finally {
		saving.value = false
	}
}

async function remove() {
	const d = editing.value
	if (!d?.name) return
	const ok = await confirm.ask({ title: `Delete "${d.title}"?`, body: "The saved password is deleted too. This can't be undone.", confirmLabel: "Delete", danger: true })
	if (!ok) return
	try {
		await deleteVaultItem(d.name)
		hide(d.name)
		editing.value = null
		await load()
	} catch (e) {
		handle(e)
	}
}
</script>

<template>
	<div>
		<PageHeader title="My Vault" subtitle="Your sites, usernames and passwords in one safe place" />

		<div v-if="state === 'loading'" class="space-y-3" aria-busy="true">
			<SkeletonBlock v-for="i in 3" :key="i" class="h-20 rounded-3xl" />
		</div>

		<EmptyState v-else-if="state === 'error'" :icon="RefreshCw" title="Couldn't open your vault" :body="error">
			<AppButton @click="load">Try again</AppButton>
		</EmptyState>

		<!-- locked -->
		<form v-else-if="state === 'locked'" class="mx-auto max-w-md rounded-4xl bg-white p-6 shadow-soft dark:bg-night-900" @submit.prevent="unlock">
			<div class="mb-5 flex flex-col items-center text-center">
				<span class="mb-3 flex h-14 w-14 items-center justify-center rounded-3xl bg-grape-500 text-white"><Lock class="h-7 w-7" /></span>
				<h2 class="text-[20px] font-extrabold">Your vault is locked</h2>
				<p class="mt-1 text-[14px] text-ink-500 dark:text-ink-400">
					Enter the password you sign in with. The vault stays open while you use it and locks after {{ minutes }} minutes without use.
				</p>
			</div>
			<!-- username field helps password managers know which account this is -->
			<input type="text" autocomplete="username" class="hidden" tabindex="-1" aria-hidden="true" />
			<PasswordField id="vault-unlock" v-model="accountPassword" label="Account password" :error="unlockError" autocomplete="current-password" />
			<AppButton class="mt-4" type="submit" size="lg" block :loading="unlocking" :disabled="!accountPassword">Open vault</AppButton>
		</form>

		<!-- open -->
		<div v-else>
			<div class="mb-4 flex gap-2">
				<div class="relative min-w-0 flex-1">
					<Search class="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-ink-400" />
					<label for="vault-search" class="sr-only">Search the vault</label>
					<input id="vault-search" v-model="query" type="search" class="field pl-11" placeholder="Search sites, usernames, notes…" autocomplete="off" />
				</div>
				<AppButton aria-label="Add a login" @click="openNew"><Plus class="h-5 w-5" :stroke-width="2.6" /><span class="hidden sm:inline">Add</span></AppButton>
				<AppButton variant="secondary" aria-label="Lock vault" title="Lock vault" @click="lock"><Lock class="h-5 w-5" /></AppButton>
			</div>

			<div v-if="!items.length" class="rounded-4xl bg-white shadow-soft dark:bg-night-900">
				<EmptyState :icon="KeyRound" title="Nothing saved yet" body="Add a site with its username and password so you never have to remember them.">
					<AppButton @click="openNew"><Plus class="h-5 w-5" /> Add your first login</AppButton>
				</EmptyState>
			</div>
			<p v-else-if="!filtered.length" class="rounded-4xl bg-white px-5 py-6 text-center text-[14px] text-ink-500 shadow-soft dark:bg-night-900 dark:text-ink-400">
				Nothing matches "{{ query }}".
				<button type="button" class="font-bold text-grape-600 dark:text-grape-300" @click="openNew">Add it</button>
			</p>

			<ul v-else class="grid gap-3 md:grid-cols-2">
				<li v-for="i in filtered" :key="i.name" class="rounded-3xl bg-white p-4 shadow-soft dark:bg-night-900">
					<div class="flex items-start gap-3">
						<span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-sky-500 text-[17px] font-extrabold uppercase text-white" aria-hidden="true">
							{{ i.title.charAt(0) }}
						</span>
						<button type="button" class="min-w-0 flex-1 text-left" :aria-label="`Edit ${i.title}`" @click="openEdit(i)">
							<span class="block truncate text-[16px] font-bold text-ink-900 dark:text-white">{{ i.title }}</span>
							<span v-if="i.site_url" class="block truncate text-[13px] text-ink-500 dark:text-ink-400">{{ host(i.site_url) }}</span>
						</button>
						<button
							type="button"
							class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl hover:bg-ink-100 dark:hover:bg-night-800"
							:aria-label="i.is_favorite ? 'Remove from favourites' : 'Add to favourites'"
							:aria-pressed="!!i.is_favorite"
							@click="toggleFavorite(i)"
						>
							<Star class="h-5 w-5" :class="i.is_favorite ? 'fill-sun-400 text-sun-500' : 'text-ink-300 dark:text-ink-600'" />
						</button>
						<a
							v-if="i.site_url"
							:href="i.site_url"
							target="_blank"
							rel="noopener noreferrer"
							class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-ink-500 hover:bg-ink-100 dark:hover:bg-night-800"
							:aria-label="`Open ${i.title}`"
						>
							<ExternalLink class="h-5 w-5" />
						</a>
					</div>

					<dl class="mt-3 space-y-1.5">
						<div v-if="i.username" class="flex items-center gap-2 rounded-2xl bg-ink-50 px-3 py-2 dark:bg-night-800">
							<dt class="sr-only">Username</dt>
							<UserRound class="h-4 w-4 shrink-0 text-ink-400" />
							<dd class="min-w-0 flex-1 truncate font-mono text-[14px]">{{ i.username }}</dd>
							<button type="button" class="rounded-lg p-1.5 text-ink-500 hover:text-ink-900 dark:hover:text-white" aria-label="Copy username" @click="copy(i.username, 'Username')">
								<Copy class="h-4 w-4" />
							</button>
						</div>
						<div v-if="i.has_password" class="flex items-center gap-2 rounded-2xl bg-ink-50 px-3 py-2 dark:bg-night-800">
							<dt class="sr-only">Password</dt>
							<KeyRound class="h-4 w-4 shrink-0 text-ink-400" />
							<dd class="min-w-0 flex-1 truncate font-mono text-[14px]">
								<span v-if="shown[i.name] !== undefined" class="select-all">{{ shown[i.name] }}</span>
								<span v-else aria-label="hidden">••••••••••</span>
							</dd>
							<button
								type="button"
								class="rounded-lg p-1.5 text-ink-500 hover:text-ink-900 disabled:opacity-50 dark:hover:text-white"
								:aria-label="shown[i.name] !== undefined ? 'Hide password' : 'Show password'"
								:disabled="revealing.has(i.name)"
								@click="toggleShow(i)"
							>
								<EyeOff v-if="shown[i.name] !== undefined" class="h-4 w-4" />
								<Eye v-else class="h-4 w-4" />
							</button>
							<button
								type="button"
								class="rounded-lg p-1.5 text-ink-500 hover:text-ink-900 disabled:opacity-50 dark:hover:text-white"
								aria-label="Copy password"
								:disabled="revealing.has(i.name)"
								@click="copyPassword(i)"
							>
								<Copy class="h-4 w-4" />
							</button>
						</div>
					</dl>
					<p v-if="i.notes" class="mt-2 line-clamp-2 whitespace-pre-line break-words text-[13px] text-ink-500 dark:text-ink-400">{{ i.notes }}</p>
				</li>
			</ul>

			<p class="mt-5 flex items-start gap-2 px-1 text-[12.5px] text-ink-500 dark:text-ink-400">
				<ShieldCheck class="mt-0.5 h-4 w-4 shrink-0 text-mint-600" />
				Passwords are stored encrypted, shown only after you unlock, and hidden again after {{ REVEAL_SECONDS }} seconds. Nothing from the vault is saved on this device.
			</p>
		</div>

		<!-- editor -->
		<BottomSheet :open="!!editing" :title="editing?.name ? 'Edit login' : 'Add a login'" @close="editing = null">
			<form v-if="editing" class="space-y-4" autocomplete="off" @submit.prevent="save">
				<TextField id="v-title" v-model="editing.title" label="Name" placeholder="e.g. Gmail, Bank, Office ERP" maxlength="140" required />
				<TextField id="v-url" v-model="editing.site_url" label="Site URL (optional)" placeholder="https://example.com" inputmode="url" autocapitalize="none" spellcheck="false" maxlength="500" />
				<TextField id="v-user" v-model="editing.username" label="Username / email (optional)" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="254" />
				<div>
					<PasswordField
						id="v-pass"
						v-model="editing.password"
						:label="editing.name && editing.hadPassword ? 'New password (leave empty to keep the saved one)' : 'Password'"
						autocomplete="new-password"
						:disabled="editing.removePassword"
						meter
					/>
					<div class="mt-2 flex flex-wrap items-center gap-3">
						<button type="button" class="inline-flex items-center gap-1.5 text-[13px] font-bold text-grape-600 dark:text-grape-300" @click="suggest">
							<Sparkles class="h-4 w-4" /> Suggest a strong password
						</button>
						<label v-if="editing.name && editing.hadPassword" class="inline-flex items-center gap-2 text-[13px] font-semibold text-ink-600 dark:text-ink-300">
							<input v-model="editing.removePassword" type="checkbox" class="h-4 w-4 accent-blush-500" /> Remove saved password
						</label>
					</div>
				</div>
				<div>
					<label for="v-notes" class="field-label">Notes (optional)</label>
					<textarea id="v-notes" v-model="editing.notes" rows="2" maxlength="2000" class="field h-auto py-3" placeholder="Security question hints, PIN location, account number…" />
				</div>
				<label class="inline-flex items-center gap-2 text-[14px] font-semibold">
					<input v-model="editing.is_favorite" type="checkbox" class="h-5 w-5 accent-sun-500" /> Favourite (shown first)
				</label>
				<div class="grid gap-3" :class="editing.name ? 'grid-cols-[auto_1fr]' : ''">
					<AppButton v-if="editing.name" variant="ghost" size="lg" aria-label="Delete login" @click="remove"><Trash2 class="h-5 w-5" /></AppButton>
					<AppButton type="submit" size="lg" block :loading="saving">Save</AppButton>
				</div>
			</form>
		</BottomSheet>
	</div>
</template>
