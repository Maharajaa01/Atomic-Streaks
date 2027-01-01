/** Shared by workouts and meals. */
export interface FitnessStreak {
	current: number
	longest: number
	done_today: boolean
	due_today: boolean
	/** Monday to Sunday of this week */
	week: { date: string; state: "done" | "missed" | "rest" | "open" }[]
}
