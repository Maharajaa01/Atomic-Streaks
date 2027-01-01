/** Small, pure helpers for showing and comparing sets. */
import type { DoneSet, WorkoutSet } from "@/api/workout"

export const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

export interface ExerciseGroup {
	exercise: string
	sets: WorkoutSet[]
}

/** The session's sets grouped by exercise, in the order the exercises first appear. */
export function groupSets(sets: WorkoutSet[]): ExerciseGroup[] {
	const groups = new Map<string, ExerciseGroup>()
	for (const s of sets) {
		const group = groups.get(s.exercise)
		if (group) group.sets.push(s)
		else groups.set(s.exercise, { exercise: s.exercise, sets: [s] })
	}
	return [...groups.values()]
}

/** "15 kg × 10", "8 reps" or "45 sec" */
export function formatSet(s: DoneSet): string {
	if (s.measure === "Time") return `${s.reps} sec`
	if (s.measure === "Reps" || !s.weight) return `${s.reps} reps`
	return `${s.weight} ${s.unit} × ${s.reps}`
}

export const formatSets = (sets: DoneSet[]) => sets.map(formatSet).join(", ")

/** The top of a target such as "8-10" (10) or "12" (12); null when it has no number. */
export function targetTop(target: string): number | null {
	const numbers = target.match(/\d+/g)
	return numbers ? Math.max(...numbers.map(Number)) : null
}

/** True when every set last time used one weight and reached the top of the target: time for more weight. */
export function readyForMore(last: DoneSet[], target: string): boolean {
	const top = targetTop(target)
	const weight = last[0]?.weight
	return (
		top !== null && !!weight && last.length > 1 && last.every((s) => s.measure === "Weight and reps" && s.weight === weight && s.reps >= top)
	)
}

/** A typed number ("12,5" works too), never negative; empty or unreadable is 0. */
export function parseAmount(raw: string, decimals: 0 | 2): number {
	const n = Number(raw.trim().replace(",", "."))
	if (!Number.isFinite(n) || n < 0) return 0
	const f = 10 ** decimals
	return Math.round(n * f) / f
}

/** 95 -> "1:35" */
export function formatSeconds(total: number): string {
	return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`
}
