/** Workout tracking: reusable workouts and the sets done in each session. */
import { call } from "./client"
import type { FitnessStreak } from "./fitness"

export type Measure = "Weight and reps" | "Reps" | "Time"
export type WeightUnit = "kg" | "lbs"

export interface PlanExercise {
	exercise: string
	sets: number
	target: string
	measure: Measure
	unit: WeightUnit
	/** planned weight; 0 = start from last time */
	weight: number
}

export interface WorkoutPlanInput {
	title: string
	weekday: string
	warmup: string
	rest_seconds: number
	exercises: PlanExercise[]
}

export interface WorkoutPlan extends WorkoutPlanInput {
	name: string
}

export interface DoneSet {
	measure: Measure
	unit: WeightUnit
	weight: number
	/** repetitions, or seconds when the measure is Time */
	reps: number
}

export interface WorkoutSet extends DoneSet {
	exercise: string
	target: string
	is_done: 0 | 1
}

export interface PastSets {
	date: string
	sets: DoneSet[]
}

export interface WorkoutSession {
	name: string
	date: string
	title: string
	workout_plan: string | null
	warmup: string
	rest_seconds: number
	is_finished: 0 | 1
	notes: string
	sets: WorkoutSet[]
	/** the previous time each exercise was done */
	last: Record<string, PastSets>
}

export interface SessionSummary {
	name: string
	date: string
	title: string
	workout_plan: string | null
	is_finished: 0 | 1
	sets_done: number
	sets_total: number
}

export interface WorkoutOverview {
	today: string
	weekday: string
	plans: WorkoutPlan[]
	sessions: SessionSummary[]
	/** missing only in a copy saved by an older version of the app */
	streak?: FitnessStreak
}

export interface WorkoutToday {
	planned: string | null
	has_plans: boolean
	sessions: SessionSummary[]
	streak?: FitnessStreak
}

export type SessionChanges = Pick<WorkoutSession, "title" | "notes" | "is_finished" | "sets">

const post = { method: "POST" } as const

export const getWorkoutOverview = () => call<WorkoutOverview>("workout.get_overview")
export const getWorkoutToday = () => call<WorkoutToday>("workout.get_today")
export const getWorkoutSession = (name: string) => call<WorkoutSession>("workout.get_session", { name })
export const getExerciseHistory = (exercise: string) => call<PastSets[]>("workout.get_exercise_history", { exercise })
export const startWorkout = (plan?: string) => call<WorkoutSession>("workout.start_session", { plan }, post)
export const saveWorkoutSession = (name: string, data: SessionChanges) => call<WorkoutSession>("workout.save_session", { name, data }, post)
export const deleteWorkoutSession = (name: string) => call<{ ok: boolean }>("workout.delete_session", { name }, post)
export const saveWorkoutPlan = (data: WorkoutPlanInput, name?: string) => call<WorkoutPlan>("workout.save_plan", { data, name }, post)
export const deleteWorkoutPlan = (name: string) => call<{ ok: boolean }>("workout.delete_plan", { name }, post)
export const addStarterWorkouts = () => call<WorkoutPlan[]>("workout.add_starter_plans", {}, post)
