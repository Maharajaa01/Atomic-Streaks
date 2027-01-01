<script setup lang="ts">
import { Check, ChevronRight, Dumbbell, Pencil, Play, Plus, RefreshCw } from "lucide-vue-next"
import { computed, onMounted, ref, watch } from "vue"
import { useRouter } from "vue-router"

import { addStarterWorkouts, getWorkoutOverview, startWorkout, type WorkoutOverview, type WorkoutPlan } from "@/api/workout"
import StreakCard from "@/components/fitness/StreakCard.vue"
import StreakSheet from "@/components/fitness/StreakSheet.vue"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import PageHeader from "@/components/ui/PageHeader.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { formatDay } from "@/lib/dates"
import { online } from "@/lib/pwa"
import { sendAllDrafts } from "@/lib/workoutDrafts"
import { useToast } from "@/stores/toast"

const router = useRouter()
const toast = useToast()
const view = ref<WorkoutOverview | null>(null)
const error = ref("")
const celebrate = ref(false)

async function load() {
	error.value = ""
	try {
		await sendAllDrafts() // e.g. a workout finished without signal
		view.value = await getWorkoutOverview()
	} catch (e) {
		error.value = (e as Error).message
	}
}
onMounted(async () => {
	// set by the session page when a workout was just finished; cleared so a reload doesn't repeat it
	const finished = !!history.state?.finished
	if (finished) history.replaceState({ ...history.state, finished: false }, "")
	await load()
	celebrate.value = finished && !!view.value?.streak?.done_today
})
watch(online, (now) => now && load())

const todays = computed(() => view.value?.sessions.filter((s) => s.date === view.value?.today) ?? [])
const open = computed(() => view.value?.sessions.find((s) => !s.is_finished))
const planned = computed(() => view.value?.plans.find((p) => p.weekday === view.value?.weekday && !todays.value.some((s) => s.workout_plan === p.name)))
const finishedToday = computed(() => todays.value.find((s) => s.is_finished))

const setCount = (p: WorkoutPlan) => p.exercises.reduce((n, e) => n + e.sets, 0)
const planText = (p: WorkoutPlan) => [p.weekday, `${p.exercises.length} exercise${p.exercises.length === 1 ? "" : "s"}`].filter(Boolean).join(" · ")

const busy = ref("")
async function run(key: string, action: () => Promise<unknown>) {
	if (busy.value) return
	if (!online.value) return toast.error("You're offline. Connect to start a workout. Once it's open, it works without signal.")
	busy.value = key
	try {
		await action()
	} catch (e) {
		toast.error((e as Error).message)
	} finally {
		busy.value = ""
	}
}
const start = (plan?: string) =>
	run(plan ?? "empty", async () => {
		const s = await startWorkout(plan)
		await router.push({ name: "workout-session", params: { name: s.name } })
	})
const useStarter = () =>
	run("starter", async () => {
		await addStarterWorkouts()
		await load()
	})
</script>

<template>
	<div>
		<PageHeader title="Workout" :subtitle="view ? formatDay(view.today) : undefined" :back="{ name: 'home' }" />

		<EmptyState v-if="error && !view" :icon="RefreshCw" title="Couldn't load your workouts" :body="error"><AppButton @click="load">Try again</AppButton></EmptyState>

		<div v-else-if="!view" class="space-y-4" aria-busy="true">
			<SkeletonBlock class="h-48 rounded-4xl" />
			<SkeletonBlock v-for="i in 3" :key="i" class="h-20 rounded-3xl" />
		</div>

		<div v-else class="space-y-6">
			<div v-if="!view.plans.length && !view.sessions.length" class="rounded-4xl bg-white shadow-soft dark:bg-night-900">
				<EmptyState :icon="Dumbbell" title="Set up your training week" body="Start with a ready-made 5-day plan and change anything you like, or build your own.">
					<div class="flex flex-col gap-3">
						<AppButton size="lg" :loading="busy === 'starter'" @click="useStarter">Use the 5-day plan</AppButton>
						<AppButton size="lg" variant="secondary" @click="router.push({ name: 'workout-plan-new' })">Build my own</AppButton>
					</div>
				</EmptyState>
			</div>

			<!-- the one thing to do now -->
			<section v-else-if="open" class="rounded-4xl bg-gradient-to-br from-grape-500 to-grape-700 p-6 text-white shadow-lift">
				<p class="text-[14px] font-semibold text-white/85">{{ open.date === view.today ? "In progress" : `Not finished, ${formatDay(open.date, { weekday: "short", day: "numeric", month: "short" })}` }}</p>
				<h2 class="mt-1 text-[26px] font-extrabold leading-tight">{{ open.title }}</h2>
				<p class="mt-1 text-[15px] text-white/90">{{ open.sets_done }} of {{ open.sets_total }} sets done</p>
				<RouterLink :to="{ name: 'workout-session', params: { name: open.name } }" class="mt-5 flex h-14 items-center justify-center gap-2 rounded-2xl bg-white text-[17px] font-bold text-grape-700">
					<Play class="h-5 w-5" fill="currentColor" /> Continue
				</RouterLink>
			</section>
			<section v-else-if="planned" class="rounded-4xl bg-gradient-to-br from-grape-500 to-grape-700 p-6 text-white shadow-lift">
				<p class="text-[14px] font-semibold text-white/85">Today's workout</p>
				<h2 class="mt-1 text-[26px] font-extrabold leading-tight">{{ planned.title }}</h2>
				<p class="mt-1 text-[15px] text-white/90">{{ planned.exercises.length }} exercises, {{ setCount(planned) }} sets</p>
				<button
					type="button"
					class="mt-5 flex h-14 w-full items-center justify-center gap-2 rounded-2xl bg-white text-[17px] font-bold text-grape-700 active:scale-[.98] disabled:opacity-70"
					:disabled="!!busy"
					@click="start(planned.name)"
				>
					<Play class="h-5 w-5" fill="currentColor" /> Start workout
				</button>
			</section>
			<section v-else-if="finishedToday" class="flex items-center gap-4 rounded-4xl bg-mint-50 p-5 dark:bg-mint-500/10">
				<span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-mint-500 text-white"><Check class="h-6 w-6" :stroke-width="3" /></span>
				<div>
					<h2 class="text-[18px] font-extrabold">{{ finishedToday.title }} done today</h2>
					<p class="text-[14px] text-ink-600 dark:text-ink-300">{{ finishedToday.sets_done }} sets logged. Eat, drink and sleep well.</p>
				</div>
			</section>
			<section v-else class="rounded-4xl bg-white p-5 shadow-soft dark:bg-night-900">
				<h2 class="text-[18px] font-extrabold">Rest day</h2>
				<p class="mt-1 text-[14px] text-ink-500 dark:text-ink-400">Nothing is planned for {{ view.weekday }}. You can still start any workout below.</p>
			</section>

			<StreakCard v-if="view.streak && (view.plans.length || view.sessions.length)" :streak="view.streak" kind="workout" />

			<section v-if="view.plans.length || view.sessions.length" aria-labelledby="plans-title">
				<div class="mb-3 flex items-center justify-between">
					<h2 id="plans-title" class="text-[20px] font-extrabold">My workouts</h2>
					<RouterLink :to="{ name: 'workout-plan-new' }" class="-mr-2 inline-flex h-11 items-center gap-1 rounded-xl px-2 text-[14px] font-bold text-grape-600 dark:text-grape-300">
						<Plus class="h-4 w-4" :stroke-width="2.6" /> New
					</RouterLink>
				</div>
				<ul class="space-y-2.5">
					<li v-for="p in view.plans" :key="p.name" class="flex items-center gap-1 rounded-3xl bg-white p-3 pl-4 shadow-soft dark:bg-night-900">
						<div class="min-w-0 flex-1">
							<h3 class="truncate text-[16px] font-bold">{{ p.title }}</h3>
							<p class="truncate text-[13px] text-ink-500 dark:text-ink-400">{{ planText(p) }}</p>
						</div>
						<RouterLink :to="{ name: 'workout-plan', params: { name: p.name } }" class="flex h-11 w-11 items-center justify-center rounded-2xl text-ink-500 hover:bg-ink-100 dark:text-ink-300 dark:hover:bg-night-800" :aria-label="`Edit ${p.title}`">
							<Pencil class="h-[18px] w-[18px]" />
						</RouterLink>
						<AppButton variant="secondary" :loading="busy === p.name" :disabled="!!busy" :aria-label="`Start ${p.title}`" @click="start(p.name)">Start</AppButton>
					</li>
				</ul>
				<AppButton class="mt-2" variant="ghost" block :loading="busy === 'empty'" @click="start()">Start an empty workout</AppButton>
			</section>

			<section v-if="view.sessions.length" aria-labelledby="recent-title">
				<h2 id="recent-title" class="mb-3 text-[20px] font-extrabold">Recent</h2>
				<ul class="divide-y divide-ink-100 overflow-hidden rounded-3xl bg-white shadow-soft dark:divide-night-800 dark:bg-night-900">
					<li v-for="s in view.sessions" :key="s.name">
						<RouterLink :to="{ name: 'workout-session', params: { name: s.name } }" class="flex min-h-[60px] items-center gap-3 px-4 py-2.5 hover:bg-ink-50 dark:hover:bg-night-800">
							<span class="min-w-0 flex-1">
								<span class="block truncate text-[15px] font-bold">{{ s.title }}</span>
								<span class="block text-[13px] text-ink-500 dark:text-ink-400">{{ formatDay(s.date, { weekday: "short", day: "numeric", month: "short" }) }}</span>
							</span>
							<span class="text-[13px] font-bold tabular-nums text-ink-500 dark:text-ink-400">{{ s.sets_done }}/{{ s.sets_total }} sets</span>
							<ChevronRight class="h-5 w-5 text-ink-400" />
						</RouterLink>
					</li>
				</ul>
			</section>
		</div>
		<StreakSheet :open="celebrate" :days="view?.streak?.current ?? 0" title="Workout done" @close="celebrate = false" />
	</div>
</template>
