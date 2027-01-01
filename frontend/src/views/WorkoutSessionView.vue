<script setup lang="ts">
/** Logging a workout in the gym: type a number, tap the tick, rest, repeat. Saves itself. */
import { CloudOff, History, Minus, Plus, RefreshCw, Trash2, TrendingUp } from "lucide-vue-next"
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue"
import { useRouter } from "vue-router"

import { ApiError } from "@/api/client"
import { deleteWorkoutSession, getExerciseHistory, getWorkoutSession, type PastSets, type PlanExercise, type WorkoutSession, type WorkoutSet } from "@/api/workout"
import ExerciseFields from "@/components/fitness/ExerciseFields.vue"
import RestTimer from "@/components/fitness/RestTimer.vue"
import SetRow from "@/components/fitness/SetRow.vue"
import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import PageHeader from "@/components/ui/PageHeader.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { formatDay } from "@/lib/dates"
import { online } from "@/lib/pwa"
import { formatSet, formatSets, groupSets, readyForMore, type ExerciseGroup } from "@/lib/workout"
import { dropDraft, readDraft, sendDraft, writeDraft } from "@/lib/workoutDrafts"
import { useConfirm } from "@/stores/confirm"
import { useToast } from "@/stores/toast"

const props = defineProps<{ name: string }>()
const router = useRouter()
const toast = useToast()
const confirm = useConfirm()

const session = ref<WorkoutSession | null>(null)
const error = ref("")

async function load() {
	error.value = ""
	try {
		const draft = await readDraft(props.name)
		session.value = draft ?? (await getWorkoutSession(props.name))
		if (draft) void flush()
	} catch (e) {
		error.value = (e as Error).message
	}
}
onMounted(load)

// ------------------------------------------------------------------ saving
const unsent = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined
let writing: Promise<void> = Promise.resolve()

function changed() {
	writing = writeDraft(session.value!)
	clearTimeout(timer)
	timer = setTimeout(flush, 700)
}
/** True once the server has everything; otherwise it stays on this device and is sent later. */
async function flush(): Promise<boolean> {
	clearTimeout(timer)
	await writing
	try {
		await sendDraft(props.name)
		unsent.value = false
		return true
	} catch (e) {
		unsent.value = true
		if (!(e instanceof ApiError && e.isNetwork)) toast.error((e as Error).message)
		return false
	}
}
watch(online, (now) => now && unsent.value && flush())
onBeforeUnmount(() => void flush())

// ------------------------------------------------------------------ sets
const groups = computed(() => groupSets(session.value?.sets ?? []))
const total = computed(() => session.value?.sets.length ?? 0)
const done = computed(() => session.value?.sets.filter((s) => s.is_done).length ?? 0)
const resting = ref(0) // changes with every new rest, so the timer restarts

function setWeight(group: ExerciseGroup, index: number, weight: number) {
	const before = group.sets[index]!.weight
	// later sets that had the same weight follow along, so it's typed once
	for (const s of group.sets.slice(index)) if (s === group.sets[index] || (!s.is_done && s.weight === before)) s.weight = weight
	changed()
}
function setReps(set: WorkoutSet, reps: number) {
	set.reps = reps
	changed()
}
function toggle(set: WorkoutSet) {
	if (!set.is_done && !set.reps) {
		toast.error(set.measure === "Time" ? "Enter the seconds first." : "Enter your reps first.")
		return
	}
	set.is_done = set.is_done ? 0 : 1
	resting.value = set.is_done && done.value < total.value && session.value!.rest_seconds ? resting.value + 1 : 0
	changed()
}
function addSet(group: ExerciseGroup) {
	const list = session.value!.sets
	const last = group.sets[group.sets.length - 1]!
	list.splice(list.indexOf(last) + 1, 0, { ...last, is_done: 0 })
	changed()
}
async function removeSet(group: ExerciseGroup) {
	const last = group.sets[group.sets.length - 1]!
	if (last.is_done || group.sets.length === 1) {
		const title = group.sets.length === 1 ? `Remove ${group.exercise}?` : `Remove set ${group.sets.length}?`
		if (!(await confirm.ask({ title, body: formatSet(last), confirmLabel: "Remove", danger: true }))) return
	}
	const list = session.value!.sets
	list.splice(list.indexOf(last), 1)
	changed()
}

// ------------------------------------------------------------------ add exercise
const adding = ref<PlanExercise | null>(null)
function openAdd() {
	adding.value = { exercise: "", sets: 3, target: "", measure: "Weight and reps", unit: session.value!.sets[0]?.unit ?? "kg", weight: 0 }
}
function addExercise() {
	const { exercise, sets, ...rest } = adding.value!
	const name = exercise.trim()
	if (!name) return toast.error("Give the exercise a name.")
	if (groups.value.some((g) => g.exercise.toLowerCase() === name.toLowerCase())) return toast.error(`${name} is already in this workout.`)
	for (let i = 0; i < sets; i++) session.value!.sets.push({ ...rest, exercise: name, reps: 0, is_done: 0 })
	adding.value = null
	changed()
}

// ------------------------------------------------------------------ history
const history = ref<{ exercise: string; past: PastSets[] | null; error: string } | null>(null)
async function openHistory(exercise: string) {
	history.value = { exercise, past: null, error: "" }
	try {
		const past = await getExerciseHistory(exercise)
		if (history.value?.exercise === exercise) history.value.past = past
	} catch (e) {
		if (history.value?.exercise === exercise) history.value.error = (e as Error).message
	}
}

// ------------------------------------------------------------------ finish / delete
const finishing = ref(false)
async function finish() {
	const left = total.value - done.value
	if (!done.value) return toast.error("Tick at least one set first.")
	if (left) {
		const ok = await confirm.ask({ title: "Finish workout?", body: `${left} set${left === 1 ? " isn't" : "s aren't"} ticked and won't count.`, confirmLabel: "Finish" })
		if (!ok) return
	}
	finishing.value = true
	session.value!.is_finished = 1
	resting.value = 0
	changed()
	const saved = await flush()
	finishing.value = false
	if (saved) toast.success(`Workout done. ${done.value} sets logged!`)
	else toast.show("Saved on this phone. It will be sent when you're back online.")
	await router.replace({ name: "workout" })
}
async function remove() {
	const ok = await confirm.ask({ title: "Delete this workout?", body: "Its sets are deleted too. This can't be undone.", confirmLabel: "Delete", danger: true })
	if (!ok) return
	try {
		clearTimeout(timer)
		await deleteWorkoutSession(props.name)
		await writing
		await dropDraft(props.name)
		await router.replace({ name: "workout" })
	} catch (e) {
		toast.error((e as Error).message)
	}
}
</script>

<template>
	<div>
		<PageHeader :title="session?.title ?? 'Workout'" :subtitle="session ? `${formatDay(session.date)} · ${done} of ${total} sets` : undefined" :back="{ name: 'workout' }">
			<template v-if="session" #actions>
				<AppButton variant="ghost" aria-label="Delete this workout" @click="remove"><Trash2 class="h-5 w-5" /></AppButton>
			</template>
		</PageHeader>

		<EmptyState v-if="error" :icon="RefreshCw" title="Couldn't open this workout" :body="error"><AppButton @click="load">Try again</AppButton></EmptyState>
		<div v-else-if="!session" class="space-y-4" aria-busy="true"><SkeletonBlock v-for="i in 3" :key="i" class="h-56 rounded-4xl" /></div>

		<div v-else class="space-y-4">
			<div class="h-2 overflow-hidden rounded-full bg-ink-200 dark:bg-night-800" aria-hidden="true">
				<div class="h-full rounded-full bg-mint-500 transition-all duration-500" :style="{ width: `${total ? (done / total) * 100 : 0}%` }" />
			</div>
			<p v-if="unsent" class="flex items-center gap-2 rounded-2xl bg-sun-50 px-4 py-3 text-[14px] font-semibold text-sun-700 dark:bg-sun-500/10 dark:text-sun-400" role="status">
				<CloudOff class="h-5 w-5 shrink-0" /> Saved on this phone. It will be sent when you're back online.
			</p>
			<p v-if="session.warmup && !session.is_finished" class="px-1 text-[14px] text-ink-600 dark:text-ink-300"><strong>Warm-up:</strong> {{ session.warmup }}</p>

			<section v-for="g in groups" :key="g.exercise" class="rounded-4xl bg-white p-4 shadow-soft dark:bg-night-900" :aria-label="g.exercise">
				<div class="flex items-start gap-2 px-1">
					<div class="min-w-0 flex-1">
						<h2 class="text-[18px] font-extrabold leading-snug">{{ g.exercise }}</h2>
						<p v-if="g.sets[0]!.target" class="text-[13px] font-semibold text-ink-500 dark:text-ink-400">Target {{ g.sets[0]!.target }} {{ g.sets[0]!.measure === "Time" ? "sec" : "reps" }}</p>
					</div>
					<button type="button" class="-mr-1 -mt-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl text-ink-500 hover:bg-ink-100 dark:text-ink-300 dark:hover:bg-night-800" :aria-label="`History of ${g.exercise}`" @click="openHistory(g.exercise)">
						<History class="h-5 w-5" />
					</button>
				</div>
				<p v-if="session.last[g.exercise]" class="mt-1 px-1 text-[13px] text-ink-600 dark:text-ink-300">Last time: {{ formatSets(session.last[g.exercise]!.sets) }}</p>
				<p v-if="!session.is_finished && session.last[g.exercise] && readyForMore(session.last[g.exercise]!.sets, g.sets[0]!.target) && g.sets[0]!.weight <= session.last[g.exercise]!.sets[0]!.weight" class="mt-2 flex items-center gap-2 rounded-xl bg-mint-50 px-3 py-2 text-[13px] font-bold text-mint-700 dark:bg-mint-500/10 dark:text-mint-400">
					<TrendingUp class="h-4 w-4 shrink-0" /> You hit every rep last time. Try a little more weight.
				</p>
				<div class="mt-2 space-y-1">
					<SetRow v-for="(s, i) in g.sets" :key="i" :set="s" :number="i + 1" @weight="setWeight(g, i, $event)" @reps="setReps(s, $event)" @toggle="toggle(s)" />
				</div>
				<div class="mt-1 flex gap-1">
					<AppButton variant="ghost" @click="addSet(g)"><Plus class="h-4 w-4" /> Add set</AppButton>
					<AppButton variant="ghost" @click="removeSet(g)"><Minus class="h-4 w-4" /> Remove set</AppButton>
				</div>
			</section>

			<AppButton variant="secondary" size="lg" block @click="openAdd"><Plus class="h-5 w-5" /> Add exercise</AppButton>

			<div class="rounded-4xl bg-white p-4 shadow-soft dark:bg-night-900">
				<label for="s-notes" class="field-label">Notes (optional)</label>
				<textarea id="s-notes" v-model="session.notes" rows="2" maxlength="1000" class="field h-auto py-3" placeholder="How did it feel?" @input="changed" />
			</div>

			<div v-if="!session.is_finished" class="sticky bottom-0 -mx-4 space-y-2 bg-ink-50/90 px-4 py-3 backdrop-blur-lg dark:bg-night-950/90 lg:mx-0 lg:px-0" style="padding-bottom: max(env(safe-area-inset-bottom), 0.75rem)">
				<RestTimer v-if="resting" :key="resting" :seconds="session.rest_seconds" @done="resting = 0" />
				<AppButton size="lg" block :loading="finishing" @click="finish">Finish workout</AppButton>
			</div>
		</div>

		<BottomSheet :open="!!adding" title="Add exercise" @close="adding = null">
			<form v-if="adding" class="space-y-5" @submit.prevent="addExercise">
				<ExerciseFields id="add" v-model="adding" />
				<AppButton type="submit" size="lg" block>Add</AppButton>
			</form>
		</BottomSheet>

		<BottomSheet :open="!!history" :title="history?.exercise ?? ''" @close="history = null">
			<template v-if="history">
				<p v-if="history.error" class="text-[15px] text-ink-600 dark:text-ink-300">{{ history.error }}</p>
				<SkeletonBlock v-else-if="!history.past" class="h-24 rounded-2xl" />
				<p v-else-if="!history.past.length" class="text-[15px] text-ink-600 dark:text-ink-300">Nothing logged yet. Ticked sets show up here.</p>
				<ul v-else class="divide-y divide-ink-100 dark:divide-night-800">
					<li v-for="(p, i) in history.past" :key="i" class="py-3">
						<span class="block text-[13px] font-semibold text-ink-500 dark:text-ink-400">{{ formatDay(p.date, { weekday: "short", day: "numeric", month: "short" }) }}</span>
						<span class="block text-[15px] font-bold tabular-nums">{{ formatSets(p.sets) }}</span>
					</li>
				</ul>
			</template>
		</BottomSheet>
	</div>
</template>
