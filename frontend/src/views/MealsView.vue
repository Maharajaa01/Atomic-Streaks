<script setup lang="ts">
import { Check, ChevronLeft, ChevronRight, ListChecks, Plus, RefreshCw, Salad, Trash2 } from "lucide-vue-next"
import { computed, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"

import { addStarterMeals, deleteMealLog, getMealDay, saveMealLog, setMealEaten, type DayMeal, type MealDay, type MealInput } from "@/api/meal"
import { saveToCache } from "@/api/client"
import MealFields from "@/components/fitness/MealFields.vue"
import StreakCard from "@/components/fitness/StreakCard.vue"
import StreakSheet from "@/components/fitness/StreakSheet.vue"
import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import PageHeader from "@/components/ui/PageHeader.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { addDays, formatDay, formatTime } from "@/lib/dates"
import { online } from "@/lib/pwa"
import { useToast } from "@/stores/toast"

const route = useRoute()
const router = useRouter()
const toast = useToast()

const view = ref<MealDay | null>(null)
const error = ref("")
const loading = ref(false)
const requested = computed(() => {
	const d = route.query.date
	return typeof d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(d) ? d : undefined
})

let seq = 0
async function load() {
	const mine = ++seq
	error.value = ""
	loading.value = true
	try {
		const res = await getMealDay(requested.value)
		if (mine === seq) view.value = res
	} catch (e) {
		if (mine === seq) error.value = (e as Error).message
	} finally {
		if (mine === seq) loading.value = false
	}
}
watch(requested, load, { immediate: true })

const isToday = computed(() => !!view.value && view.value.date === view.value.today)
const isFuture = computed(() => !!view.value && view.value.date > view.value.today)
const dayLabel = computed(() => {
	const v = view.value
	if (!v) return ""
	if (isToday.value) return "Today"
	if (v.date === addDays(v.today, -1)) return "Yesterday"
	if (v.date === addDays(v.today, 1)) return "Tomorrow"
	return formatDay(v.date, { weekday: "short", day: "numeric", month: "short" })
})
function goTo(date: string) {
	void router.replace({ query: date !== view.value?.today ? { date } : {} })
}

const eaten = computed(() => view.value?.meals.filter((m) => m.log) ?? [])
const sum = (key: "protein" | "calories") => Math.round(eaten.value.reduce((n, m) => n + m[key], 0))
const totals = computed(() => [
	{ label: "Protein", unit: "g", value: sum("protein"), target: Math.round(view.value?.target.protein ?? 0), bar: "bg-mint-500" },
	{ label: "Calories", unit: "kcal", value: sum("calories"), target: view.value?.target.calories ?? 0, bar: "bg-tangerine-500" },
])

const celebrate = ref(false)
const busy = ref("")
/** Run a change that answers with the whole day, and show that day. */
async function apply(key: string, action: () => Promise<MealDay>): Promise<boolean> {
	if (busy.value) return false
	if (!online.value) {
		toast.error("You're offline. Connect to log meals.")
		return false
	}
	busy.value = key
	const mine = ++seq
	try {
		const day = await action()
		saveToCache("meal.get_day", { date: requested.value }, day)
		const before = view.value?.streak
		if (mine === seq) view.value = day
		if (isToday.value && before && !before.done_today && day.streak?.done_today) celebrate.value = true
		return true
	} catch (e) {
		toast.error((e as Error).message)
		return false
	} finally {
		busy.value = ""
	}
}

const keyOf = (m: DayMeal) => m.log ?? m.plan ?? ""
async function toggle(m: DayMeal) {
	const date = view.value!.date
	if (m.plan) {
		await apply(keyOf(m), () => setMealEaten(m.plan!, date, !m.log))
	} else if (await apply(keyOf(m), () => deleteMealLog(m.log!))) {
		// an extra only exists once eaten, so unticking removes it: offer a way back
		const { plan: _plan, log: _log, ...data } = m
		toast.show(`${m.title} removed`, "info", { label: "Undo", run: () => void apply("undo", () => saveMealLog(data, date)) })
	}
}

// ------------------------------------------------------------------ editor
const editing = ref<{ meal: DayMeal | null; data: MealInput } | null>(null)
function openMeal(meal: DayMeal | null) {
	if (isFuture.value) return
	const { title, meal_time, foods, protein, calories } = meal ?? { title: "", meal_time: null, foods: "", protein: 0, calories: 0 }
	editing.value = { meal, data: { title, meal_time, foods, protein, calories } }
}
async function save() {
	const e = editing.value!
	if (!e.data.title.trim()) return toast.error("Give the meal a name.")
	if (await apply("save", () => saveMealLog(e.data, view.value!.date, { name: e.meal?.log, plan: e.meal?.plan }))) editing.value = null
}
async function removeExtra() {
	const meal = editing.value!.meal!
	editing.value = null
	await toggle(meal)
}

async function useStarter() {
	await apply("starter", async () => {
		await addStarterMeals()
		return getMealDay(requested.value)
	})
}
</script>

<template>
	<div>
		<PageHeader title="Meals" :subtitle="view ? formatDay(view.date) : undefined" :back="{ name: 'home' }">
			<template v-if="view?.has_plan" #actions>
				<RouterLink :to="{ name: 'meal-plan' }" class="inline-flex h-11 items-center gap-1.5 rounded-2xl px-3 text-[14px] font-bold text-grape-600 hover:bg-grape-50 dark:text-grape-300 dark:hover:bg-night-800">
					<ListChecks class="h-5 w-5" /> Meal plan
				</RouterLink>
			</template>
		</PageHeader>

		<EmptyState v-if="error && !view" :icon="RefreshCw" title="Couldn't load your meals" :body="error"><AppButton @click="load">Try again</AppButton></EmptyState>

		<div v-else-if="!view" class="space-y-3" aria-busy="true">
			<SkeletonBlock class="h-36 rounded-4xl" />
			<SkeletonBlock v-for="i in 4" :key="i" class="h-20 rounded-3xl" />
		</div>

		<div v-else :class="loading ? 'opacity-70 transition-opacity' : ''">
			<div class="mb-4 flex items-center rounded-2xl bg-white shadow-soft dark:bg-night-900">
				<button type="button" class="flex h-12 w-12 items-center justify-center rounded-2xl text-ink-600 dark:text-ink-300" aria-label="Previous day" @click="goTo(addDays(view.date, -1))"><ChevronLeft class="h-5 w-5" /></button>
				<label class="relative flex h-12 flex-1 cursor-pointer items-center justify-center text-[16px] font-bold">
					{{ dayLabel }}
					<input type="date" class="absolute inset-0 h-full w-full cursor-pointer opacity-0" aria-label="Pick a date" :value="view.date" @change="($event.target as HTMLInputElement).value && goTo(($event.target as HTMLInputElement).value)" />
				</label>
				<button type="button" class="flex h-12 w-12 items-center justify-center rounded-2xl text-ink-600 dark:text-ink-300" aria-label="Next day" @click="goTo(addDays(view.date, 1))"><ChevronRight class="h-5 w-5" /></button>
			</div>

			<div v-if="!view.has_plan && !view.meals.length" class="rounded-4xl bg-white shadow-soft dark:bg-night-900">
				<EmptyState :icon="Salad" title="Plan your meals once" body="Then each day is just ticking them off. Start with a simple 6-meal day and change anything, or add your own.">
					<div class="flex flex-col gap-3">
						<AppButton size="lg" :loading="busy === 'starter'" @click="useStarter">Use the 6-meal day</AppButton>
						<AppButton size="lg" variant="secondary" @click="router.push({ name: 'meal-plan' })">Add my own meals</AppButton>
					</div>
				</EmptyState>
			</div>

			<template v-else>
				<section class="mb-5 grid grid-cols-2 gap-5 rounded-4xl bg-white p-5 shadow-soft dark:bg-night-900" aria-label="Eaten so far">
					<div v-for="t in totals" :key="t.label">
						<h2 class="font-sans text-[13px] font-bold tracking-normal text-ink-500 dark:text-ink-400">{{ t.label }}</h2>
						<p class="mt-0.5 whitespace-nowrap">
							<span class="font-display text-[26px] font-extrabold tabular-nums">{{ t.value }}</span>
							<span class="text-[13px] font-semibold text-ink-500 dark:text-ink-400">{{ t.target ? ` / ${t.target}` : "" }} {{ t.unit }}</span>
						</p>
						<div v-if="t.target" class="mt-2 h-2 overflow-hidden rounded-full bg-ink-100 dark:bg-night-800" aria-hidden="true">
							<div class="h-full rounded-full transition-all duration-500" :class="t.bar" :style="{ width: `${Math.min(100, (t.value / t.target) * 100)}%` }" />
						</div>
					</div>
				</section>

				<StreakCard v-if="isToday && view.streak" class="mb-5" :streak="view.streak" kind="meal" />

				<p v-if="isFuture" class="mb-3 px-1 text-[14px] text-ink-500 dark:text-ink-400">This is what's planned. You can tick meals when the day comes.</p>
				<ul class="space-y-2.5">
					<li v-for="m in view.meals" :key="m.plan ?? m.log!" class="flex items-center gap-3 rounded-3xl p-3 pr-4 shadow-soft transition-colors" :class="m.log ? 'bg-mint-50 dark:bg-mint-500/10' : 'bg-white dark:bg-night-900'">
						<button
							v-if="!isFuture"
							type="button"
							class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl border-2 transition active:scale-95"
							:class="m.log ? 'border-mint-500 bg-mint-500 text-white' : 'border-ink-300 text-ink-300 hover:border-mint-500 dark:border-night-600 dark:text-night-600'"
							:aria-label="`${m.title} eaten`"
							:aria-pressed="!!m.log"
							:disabled="!!busy"
							@click="toggle(m)"
						>
							<Check class="h-6 w-6" :stroke-width="3" />
						</button>
						<component :is="isFuture ? 'div' : 'button'" :type="isFuture ? undefined : 'button'" class="min-w-0 flex-1 py-1 text-left" @click="openMeal(m)">
							<span class="flex items-baseline justify-between gap-2">
								<span class="min-w-0 break-words text-[16px] font-bold">{{ m.title }}</span>
								<span v-if="m.meal_time" class="shrink-0 text-[13px] font-semibold text-ink-500 dark:text-ink-400">{{ formatTime(m.meal_time) }}</span>
							</span>
							<span v-if="m.foods" class="mt-0.5 block whitespace-pre-line break-words text-[14px] leading-snug text-ink-700 dark:text-ink-200">{{ m.foods }}</span>
							<span v-if="m.protein || m.calories" class="mt-1 block text-[13px] text-ink-500 dark:text-ink-400">{{ [m.protein && `${m.protein} g protein`, m.calories && `${m.calories} kcal`].filter(Boolean).join(" · ") }}</span>
						</component>
					</li>
				</ul>
				<AppButton v-if="!isFuture" class="mt-3" variant="secondary" size="lg" block @click="openMeal(null)"><Plus class="h-5 w-5" /> Add something else</AppButton>
			</template>
		</div>

		<StreakSheet :open="celebrate" :days="view?.streak?.current ?? 0" title="Streak kept" @close="celebrate = false" />

		<BottomSheet :open="!!editing" :title="editing?.meal ? 'What did you eat?' : 'Add a meal'" @close="editing = null">
			<form v-if="editing" class="space-y-5" @submit.prevent="save">
				<p v-if="editing.meal?.plan" class="text-[14px] text-ink-500 dark:text-ink-400">Changes here are only for this day. Your meal plan stays the same.</p>
				<MealFields id="meal" v-model="editing.data" />
				<div class="flex gap-3">
					<AppButton v-if="editing.meal && !editing.meal.plan" variant="ghost" size="lg" aria-label="Delete meal" @click="removeExtra"><Trash2 class="h-5 w-5" /></AppButton>
					<AppButton type="submit" size="lg" block :loading="busy === 'save'">{{ editing.meal?.log ? "Save" : "Save as eaten" }}</AppButton>
				</div>
			</form>
		</BottomSheet>
	</div>
</template>
