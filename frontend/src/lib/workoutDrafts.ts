/**
 * Keeps a workout safe when the gym has no signal.
 *
 * Every change is written to this device first and then sent. A draft is removed only once the
 * server has that exact version. Drafts sit in the per-user "cache" store, so signing out clears them.
 */
import { ApiError, currentUser, saveToCache } from "@/api/client"
import { saveWorkoutSession, type WorkoutSession } from "@/api/workout"
import { idbDelete, idbEntries, idbGet, idbSet } from "@/lib/idb"

interface Draft {
	id: string
	session: WorkoutSession
}

const prefix = () => `${currentUser()}|workout.draft?`
const sending = new Map<string, Promise<void>>()
let seq = 0

export async function readDraft(name: string): Promise<WorkoutSession | undefined> {
	return (await idbGet<Draft>("cache", prefix() + name))?.session
}

export async function writeDraft(session: WorkoutSession): Promise<void> {
	// a plain copy: IndexedDB can't store Vue's reactive objects
	const copy = JSON.parse(JSON.stringify(session)) as WorkoutSession
	await idbSet("cache", prefix() + session.name, { id: `${Date.now()}-${++seq}`, session: copy } satisfies Draft)
}

export async function dropDraft(name: string): Promise<void> {
	await idbDelete("cache", prefix() + name)
}

async function send(name: string): Promise<void> {
	const key = prefix() + name
	for (;;) {
		const draft = await idbGet<Draft>("cache", key)
		if (!draft) return
		const { title, notes, is_finished, sets } = draft.session
		const saved = await saveWorkoutSession(name, { title, notes, is_finished, sets })
		const now = await idbGet<Draft>("cache", key)
		if (now && now.id !== draft.id) continue // changed while sending: send the newer version
		saveToCache("workout.get_session", { name }, saved)
		await idbDelete("cache", key)
		return
	}
}

/** Send a workout's unsent changes, one request at a time. Rejects when they couldn't be saved. */
export function sendDraft(name: string): Promise<void> {
	const running = sending.get(name)
	if (running) return running.catch(() => undefined).then(() => sendDraft(name))
	const job = send(name).finally(() => sending.delete(name))
	sending.set(name, job)
	return job
}

/** Send everything left from earlier (e.g. finished without signal). Returns how many are still unsent. */
export async function sendAllDrafts(): Promise<number> {
	let left = 0
	for (const [key] of await idbEntries("cache")) {
		if (!key.startsWith(prefix())) continue
		const name = key.slice(prefix().length)
		try {
			await sendDraft(name)
		} catch (e) {
			// the workout was deleted on another device: nothing left to save it to
			if (e instanceof ApiError && e.status === 404) await dropDraft(name)
			else left++
		}
	}
	return left
}
