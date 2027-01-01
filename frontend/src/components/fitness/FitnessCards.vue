<script setup lang="ts">
/** Home shortcuts: today's workout and meals at a glance. */
import { Dumbbell, Flame, Salad } from "lucide-vue-next"
import { computed, onMounted, ref } from "vue"

import { getMealDay, type MealDay } from "@/api/meal"
import { getWorkoutToday, type WorkoutToday } from "@/api/workout"

const workout = ref<WorkoutToday | null>(null)
const meals = ref<MealDay | null>(null)
onMounted(() => {
	// without an answer the cards still work as links
	getWorkoutToday()
		.then((w) => (workout.value = w))
		.catch(() => undefined)
	getMealDay()
		.then((m) => (meals.value = m))
		.catch(() => undefined)
})

const workoutText = computed(() => {
	const w = workout.value
	if (!w) return "Log your sets"
	const open = w.sessions.find((s) => !s.is_finished)
	if (open) return `${open.title}: ${open.sets_done} of ${open.sets_total} sets`
	if (w.sessions.length) return `${w.sessions[0]!.title} done`
	if (w.planned) return `Today: ${w.planned}`
	return w.has_plans ? "Rest day" : "Set up your week"
})
const mealText = computed(() => {
	const m = meals.value
	if (!m) return "Log what you eat"
	if (!m.meals.length) return m.has_plan ? "Nothing planned today" : "Set up your meals"
	const eaten = m.meals.filter((x) => x.log)
	return `${eaten.length} of ${m.meals.length} · ${Math.round(eaten.reduce((n, x) => n + x.protein, 0))} g protein`
})
</script>

<template>
	<nav aria-label="Workout and meals" class="grid grid-cols-2 gap-3">
		<RouterLink :to="{ name: 'workout' }" class="flex min-w-0 flex-col gap-3 rounded-3xl bg-tangerine-50 p-4 dark:bg-tangerine-500/10">
			<span class="flex items-start justify-between">
				<span class="flex h-11 w-11 items-center justify-center rounded-2xl bg-tangerine-500 text-white"><Dumbbell class="h-5 w-5" /></span>
				<span v-if="workout?.streak?.current" class="inline-flex items-center gap-1 text-[16px] font-extrabold tabular-nums text-tangerine-700 dark:text-tangerine-400">
					<Flame class="h-5 w-5" /> {{ workout.streak.current }}<span class="sr-only"> day streak</span>
				</span>
			</span>
			<span>
				<span class="block text-[16px] font-bold text-ink-900 dark:text-white">Workout</span>
				<span class="block text-[13px] leading-snug text-ink-600 dark:text-ink-300">{{ workoutText }}</span>
			</span>
		</RouterLink>
		<RouterLink :to="{ name: 'meals' }" class="flex min-w-0 flex-col gap-3 rounded-3xl bg-mint-50 p-4 dark:bg-mint-500/10">
			<span class="flex items-start justify-between">
				<span class="flex h-11 w-11 items-center justify-center rounded-2xl bg-mint-500 text-white"><Salad class="h-5 w-5" /></span>
				<span v-if="meals?.streak?.current" class="inline-flex items-center gap-1 text-[16px] font-extrabold tabular-nums text-tangerine-700 dark:text-tangerine-400">
					<Flame class="h-5 w-5" /> {{ meals.streak.current }}<span class="sr-only"> day streak</span>
				</span>
			</span>
			<span>
				<span class="block text-[16px] font-bold text-ink-900 dark:text-white">Meals</span>
				<span class="block text-[13px] leading-snug text-ink-600 dark:text-ink-300">{{ mealText }}</span>
			</span>
		</RouterLink>
	</nav>
</template>
