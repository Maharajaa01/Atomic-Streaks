import { beforeEach, describe, expect, it, vi } from "vitest"

vi.mock("@/api/workout", () => ({ saveWorkoutSession: vi.fn() }))

import { ApiError } from "@/api/client"
import { saveWorkoutSession, type DoneSet, type WorkoutSession } from "@/api/workout"
import { formatSeconds, formatSet, parseAmount, readyForMore, targetTop } from "@/lib/workout"
import { dropDraft, readDraft, sendAllDrafts, sendDraft, writeDraft } from "@/lib/workoutDrafts"

const set = (over: Partial<DoneSet> = {}): DoneSet => ({ measure: "Weight and reps", unit: "kg", weight: 15, reps: 10, ...over })
const session = (over: Partial<WorkoutSession> = {}): WorkoutSession => ({
	name: "s1", date: "2027-01-01", title: "Push", workout_plan: null, warmup: "", rest_seconds: 90, is_finished: 0, notes: "", sets: [], last: {}, ...over,
})
const save = vi.mocked(saveWorkoutSession)

describe("workout helpers", () => {
	it("describes sets by what was counted", () => {
		expect(formatSet(set())).toBe("15 kg × 10")
		expect(formatSet(set({ weight: 0 }))).toBe("10 reps")
		expect(formatSet(set({ measure: "Time", reps: 45 }))).toBe("45 sec")
	})
	it("suggests more weight only when one weight hit the top every time", () => {
		expect(targetTop("8-10")).toBe(10)
		expect(targetTop("")).toBeNull()
		expect(readyForMore([set(), set()], "8-10")).toBe(true)
		expect(readyForMore([set(), set({ reps: 9 })], "8-10")).toBe(false)
		expect(readyForMore([set({ weight: 10 }), set()], "8-10")).toBe(false) // still ramping up
	})
	it("reads typed numbers safely", () => {
		expect(parseAmount("12,5", 2)).toBe(12.5)
		expect(parseAmount("abc", 0)).toBe(0)
		expect(parseAmount("-3", 0)).toBe(0)
		expect(formatSeconds(95)).toBe("1:35")
	})
})

describe("workout drafts", () => {
	beforeEach(async () => {
		document.cookie = "user_id=amy%40example.com"
		save.mockReset()
		await dropDraft("s1")
	})

	it("keeps the workout on the device until the server has it", async () => {
		await writeDraft(session({ notes: "strong" }))
		save.mockRejectedValueOnce(new ApiError("offline", 0))
		expect(await sendAllDrafts()).toBe(1)
		expect((await readDraft("s1"))?.notes).toBe("strong")
		save.mockResolvedValueOnce(session())
		expect(await sendAllDrafts()).toBe(0)
		expect(await readDraft("s1")).toBeUndefined()
	})

	it("sends again when something changed while it was sending", async () => {
		await writeDraft(session({ notes: "one" }))
		save.mockImplementationOnce(async () => {
			await writeDraft(session({ notes: "two" }))
			return session()
		})
		save.mockResolvedValueOnce(session())
		await sendDraft("s1")
		expect(save.mock.calls.map(([, d]) => d.notes)).toEqual(["one", "two"])
		expect(await readDraft("s1")).toBeUndefined()
	})

	it("forgets a workout that was deleted elsewhere", async () => {
		await writeDraft(session())
		save.mockRejectedValueOnce(new ApiError("gone", 404))
		expect(await sendAllDrafts()).toBe(0)
		expect(await readDraft("s1")).toBeUndefined()
	})
})
