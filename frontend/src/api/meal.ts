/** Meal tracking: the planned meals of each day and what was eaten. */
import { call } from "./client"
import type { FitnessStreak } from "./fitness"

export interface MealInput {
	title: string
	meal_time: string | null
	foods: string
	/** grams */
	protein: number
	/** kcal */
	calories: number
}

export interface DayMeal extends MealInput {
	/** the planned meal this came from (null for extras) */
	plan: string | null
	/** set once the meal has been eaten */
	log: string | null
}

export interface MealDay {
	date: string
	today: string
	has_plan: boolean
	meals: DayMeal[]
	/** what the day's planned meals add up to */
	target: { protein: number; calories: number }
	/** missing only in a copy saved by an older version of the app */
	streak?: FitnessStreak
}

export interface PlannedMeal extends MealInput {
	name: string
	/** empty = every day */
	weekdays: string[]
}

const post = { method: "POST" } as const

export const getMealDay = (date?: string) => call<MealDay>("meal.get_day", { date })
export const getMealPlan = () => call<PlannedMeal[]>("meal.get_plan")
export const setMealEaten = (plan: string, date: string, eaten: boolean) =>
	call<MealDay>("meal.set_eaten", { plan, date, eaten: eaten ? 1 : 0 }, post)
export const saveMealLog = (data: MealInput, date: string, ref: { name?: string | null; plan?: string | null } = {}) =>
	call<MealDay>("meal.save_log", { data, date, ...ref }, post)
export const deleteMealLog = (name: string) => call<MealDay>("meal.delete_log", { name }, post)
export const savePlannedMeal = (data: MealInput & { weekdays: string[] }, name?: string) =>
	call<PlannedMeal[]>("meal.save_planned_meal", { data, name }, post)
export const deletePlannedMeal = (name: string) => call<PlannedMeal[]>("meal.delete_planned_meal", { name }, post)
export const addStarterMeals = () => call<PlannedMeal[]>("meal.add_starter_plan", {}, post)
