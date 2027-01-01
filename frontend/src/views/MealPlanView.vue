<script setup lang="ts">
/** The meals that repeat: what shows up on the Meals page each day. */
import { ChevronRight, Plus, RefreshCw, Salad, Trash2 } from "lucide-vue-next"
import { onMounted, ref } from "vue"

import { deletePlannedMeal, getMealPlan, savePlannedMeal, type MealInput, type PlannedMeal } from "@/api/meal"
import MealFields from "@/components/fitness/MealFields.vue"
import WeekdayChips from "@/components/fitness/WeekdayChips.vue"
import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import PageHeader from "@/components/ui/PageHeader.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { formatTime } from "@/lib/dates"
import { useConfirm } from "@/stores/confirm"
import { useToast } from "@/stores/toast"

const toast = useToast()
const confirm = useConfirm()
const meals = ref<PlannedMeal[] | null>(null)
const error = ref("")

async function load() {
	error.value = ""
	try {
		meals.value = await getMealPlan()
	} catch (e) {
		error.value = (e as Error).message
	}
}
onMounted(load)

const daysText = (m: PlannedMeal) => (m.weekdays.length ? m.weekdays.map((d) => d.slice(0, 3)).join(", ") : "Every day")

const editing = ref<{ name?: string; data: MealInput; weekdays: string[] } | null>(null)
const saving = ref(false)
function openMeal(m?: PlannedMeal) {
	const { title, meal_time, foods, protein, calories } = m ?? { title: "", meal_time: null, foods: "", protein: 0, calories: 0 }
	editing.value = { name: m?.name, data: { title, meal_time, foods, protein, calories }, weekdays: [...(m?.weekdays ?? [])] }
}
async function save() {
	const e = editing.value!
	if (!e.data.title.trim()) return toast.error("Give the meal a name.")
	saving.value = true
	try {
		meals.value = await savePlannedMeal({ ...e.data, weekdays: e.weekdays }, e.name)
		editing.value = null
	} catch (err) {
		toast.error((err as Error).message)
	} finally {
		saving.value = false
	}
}
async function remove() {
	const e = editing.value!
	const ok = await confirm.ask({ title: `Delete "${e.data.title}"?`, body: "Days you already logged are kept.", confirmLabel: "Delete", danger: true })
	if (!ok) return
	try {
		meals.value = await deletePlannedMeal(e.name!)
		editing.value = null
	} catch (err) {
		toast.error((err as Error).message)
	}
}
</script>

<template>
	<div>
		<PageHeader title="Meal plan" subtitle="These show up on your Meals page" :back="{ name: 'meals' }" />

		<EmptyState v-if="error && !meals" :icon="RefreshCw" title="Couldn't load your meal plan" :body="error"><AppButton @click="load">Try again</AppButton></EmptyState>
		<div v-else-if="!meals" class="space-y-3" aria-busy="true"><SkeletonBlock v-for="i in 4" :key="i" class="h-20 rounded-3xl" /></div>

		<template v-else>
			<div v-if="!meals.length" class="mb-3 rounded-4xl bg-white shadow-soft dark:bg-night-900">
				<EmptyState :icon="Salad" title="No meals yet" body="Add each meal you eat in a normal day. Pick days for the ones that change, like fish on one day." />
			</div>
			<ul class="space-y-2.5">
				<li v-for="m in meals" :key="m.name">
					<button type="button" class="flex w-full items-center gap-3 rounded-3xl bg-white p-4 text-left shadow-soft dark:bg-night-900" @click="openMeal(m)">
						<span class="min-w-0 flex-1">
							<span class="block break-words text-[16px] font-bold">{{ m.title }}</span>
							<span class="block text-[13px] font-semibold text-ink-500 dark:text-ink-400">{{ [formatTime(m.meal_time), daysText(m)].filter(Boolean).join(" · ") }}</span>
							<span v-if="m.foods" class="mt-1 block break-words text-[14px] leading-snug text-ink-700 dark:text-ink-200">{{ m.foods }}</span>
						</span>
						<ChevronRight class="h-5 w-5 shrink-0 text-ink-400" />
					</button>
				</li>
			</ul>
			<AppButton class="mt-3" variant="secondary" size="lg" block @click="openMeal()"><Plus class="h-5 w-5" /> Add meal</AppButton>
		</template>

		<BottomSheet :open="!!editing" :title="editing?.name ? 'Edit meal' : 'Add meal'" @close="editing = null">
			<form v-if="editing" class="space-y-5" @submit.prevent="save">
				<MealFields id="plan" v-model="editing.data" />
				<div>
					<span class="field-label">Which days? (none picked means every day)</span>
					<WeekdayChips v-model="editing.weekdays" label="Which days?" />
				</div>
				<div class="flex gap-3">
					<AppButton v-if="editing.name" variant="ghost" size="lg" aria-label="Delete meal" @click="remove"><Trash2 class="h-5 w-5" /></AppButton>
					<AppButton type="submit" size="lg" block :loading="saving">Save</AppButton>
				</div>
			</form>
		</BottomSheet>
	</div>
</template>
