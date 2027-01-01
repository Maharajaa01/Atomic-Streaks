<script setup lang="ts">
/** Create or edit a reusable workout. */
import { ArrowDown, ArrowUp, ChevronRight, Plus, RefreshCw, Trash2 } from "lucide-vue-next"
import { computed, onMounted, ref } from "vue"
import { useRouter } from "vue-router"

import { deleteWorkoutPlan, getWorkoutOverview, saveWorkoutPlan, type PlanExercise, type WorkoutPlanInput } from "@/api/workout"
import ExerciseFields from "@/components/fitness/ExerciseFields.vue"
import WeekdayChips from "@/components/fitness/WeekdayChips.vue"
import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import NumberStepper from "@/components/ui/NumberStepper.vue"
import PageHeader from "@/components/ui/PageHeader.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import TextField from "@/components/ui/TextField.vue"
import { useConfirm } from "@/stores/confirm"
import { useToast } from "@/stores/toast"

const props = defineProps<{ name?: string }>()
const router = useRouter()
const toast = useToast()
const confirm = useConfirm()

const form = ref<WorkoutPlanInput | null>(null)
const error = ref("")
const saving = ref(false)

async function load() {
	error.value = ""
	if (!props.name) {
		form.value = { title: "", weekday: "", warmup: "", rest_seconds: 90, exercises: [] }
		return
	}
	try {
		const found = (await getWorkoutOverview()).plans.find((p) => p.name === props.name)
		if (found) form.value = found
		else error.value = "This workout doesn't exist any more."
	} catch (e) {
		error.value = (e as Error).message
	}
}
onMounted(load)

const days = computed({
	get: () => (form.value?.weekday ? [form.value.weekday] : []),
	set: (v: string[]) => {
		if (form.value) form.value.weekday = v[0] ?? ""
	},
})

// ------------------------------------------------------------------ one exercise
const editing = ref<{ index: number; data: PlanExercise } | null>(null)

function openExercise(index: number) {
	const list = form.value!.exercises
	const unit = list[list.length - 1]?.unit ?? "kg"
	editing.value = { index, data: { ...(list[index] ?? { exercise: "", sets: 3, target: "8-10", measure: "Weight and reps", unit, weight: 0 }) } }
}
function applyExercise() {
	const e = editing.value
	if (!e || !form.value) return
	const name = e.data.exercise.trim()
	if (!name) return toast.error("Give the exercise a name.")
	if (form.value.exercises.some((x, i) => i !== e.index && x.exercise.toLowerCase() === name.toLowerCase())) return toast.error(`${name} is already in this workout.`)
	form.value.exercises[e.index] = { ...e.data, exercise: name }
	editing.value = null
}
function removeExercise() {
	form.value!.exercises.splice(editing.value!.index, 1)
	editing.value = null
}
function move(by: -1 | 1) {
	const list = form.value!.exercises
	const from = editing.value!.index
	const [item] = list.splice(from, 1)
	list.splice(from + by, 0, item!)
	editing.value!.index = from + by
}
const describe = (e: PlanExercise) => `${e.sets} set${e.sets === 1 ? "" : "s"}${e.target ? ` × ${e.target}` : ""} ${e.measure === "Time" ? "sec" : "reps"}${e.measure === "Weight and reps" && e.weight ? ` · ${e.weight} ${e.unit}` : ""}`

// ------------------------------------------------------------------ save
async function save() {
	const f = form.value
	if (!f) return
	if (!f.title.trim()) return toast.error("Give the workout a name.")
	if (!f.exercises.length) return toast.error("Add at least one exercise.")
	saving.value = true
	try {
		await saveWorkoutPlan(f, props.name)
		toast.success("Workout saved")
		await router.replace({ name: "workout" })
	} catch (e) {
		toast.error((e as Error).message)
	} finally {
		saving.value = false
	}
}
async function remove() {
	const ok = await confirm.ask({ title: `Delete "${form.value!.title}"?`, body: "Workouts you already logged are kept.", confirmLabel: "Delete", danger: true })
	if (!ok) return
	try {
		await deleteWorkoutPlan(props.name!)
		await router.replace({ name: "workout" })
	} catch (e) {
		toast.error((e as Error).message)
	}
}
</script>

<template>
	<div>
		<PageHeader :title="name ? 'Edit workout' : 'New workout'" :back="{ name: 'workout' }">
			<template v-if="name && form" #actions>
				<AppButton variant="ghost" aria-label="Delete workout" @click="remove"><Trash2 class="h-5 w-5" /></AppButton>
			</template>
		</PageHeader>

		<EmptyState v-if="error" :icon="RefreshCw" title="Couldn't open this workout" :body="error"><AppButton @click="load">Try again</AppButton></EmptyState>
		<SkeletonBlock v-else-if="!form" class="h-72 rounded-4xl" />

		<form v-else class="space-y-5" @submit.prevent="save">
			<div class="space-y-5 rounded-4xl bg-white p-5 shadow-soft dark:bg-night-900">
				<TextField id="w-title" v-model="form.title" label="Name" maxlength="80" autocomplete="off" placeholder="e.g. Push day" />
				<div>
					<span class="field-label">Which day? (optional)</span>
					<WeekdayChips v-model="days" label="Which day?" single />
				</div>
			</div>

			<section aria-labelledby="ex-title">
				<h2 id="ex-title" class="mb-3 text-[20px] font-extrabold">Exercises</h2>
				<ol class="space-y-2.5">
					<li v-for="(e, i) in form.exercises" :key="e.exercise">
						<button type="button" class="flex min-h-[64px] w-full items-center gap-3 rounded-3xl bg-white p-3 pl-4 text-left shadow-soft dark:bg-night-900" @click="openExercise(i)">
							<span class="w-5 text-center text-[15px] font-extrabold tabular-nums text-ink-500 dark:text-ink-400">{{ i + 1 }}</span>
							<span class="min-w-0 flex-1">
								<span class="block text-[16px] font-bold">{{ e.exercise }}</span>
								<span class="block text-[13px] text-ink-500 dark:text-ink-400">{{ describe(e) }}</span>
							</span>
							<ChevronRight class="h-5 w-5 text-ink-400" />
						</button>
					</li>
				</ol>
				<AppButton class="mt-3" variant="secondary" size="lg" block @click="openExercise(form.exercises.length)"><Plus class="h-5 w-5" /> Add exercise</AppButton>
			</section>

			<div class="space-y-5 rounded-4xl bg-white p-5 shadow-soft dark:bg-night-900">
				<TextField id="w-warmup" v-model="form.warmup" label="Warm-up (optional)" maxlength="140" autocomplete="off" placeholder="e.g. 5 minutes of cardio" />
				<div>
					<span class="field-label">Rest between sets (seconds)</span>
					<NumberStepper v-model="form.rest_seconds" label="rest" :min="0" :max="600" :step="15" />
				</div>
			</div>

			<div class="sticky bottom-0 -mx-4 bg-ink-50/90 px-4 py-3 backdrop-blur-lg dark:bg-night-950/90 lg:mx-0 lg:px-0" style="padding-bottom: max(env(safe-area-inset-bottom), 0.75rem)">
				<AppButton type="submit" size="lg" block :loading="saving">Save workout</AppButton>
			</div>
		</form>

		<BottomSheet :open="!!editing" :title="editing && form && editing.index < form.exercises.length ? 'Edit exercise' : 'Add exercise'" @close="editing = null">
			<form v-if="editing && form" class="space-y-5" @submit.prevent="applyExercise">
				<ExerciseFields id="ex" v-model="editing.data" />
				<div v-if="editing.index < form.exercises.length" class="flex gap-2">
					<AppButton variant="secondary" class="flex-1" :disabled="editing.index === 0" @click="move(-1)"><ArrowUp class="h-4 w-4" /> Earlier</AppButton>
					<AppButton variant="secondary" class="flex-1" :disabled="editing.index === form.exercises.length - 1" @click="move(1)"><ArrowDown class="h-4 w-4" /> Later</AppButton>
					<AppButton variant="ghost" aria-label="Remove exercise" @click="removeExercise"><Trash2 class="h-5 w-5" /></AppButton>
				</div>
				<AppButton type="submit" size="lg" block>Done</AppButton>
			</form>
		</BottomSheet>
	</div>
</template>
