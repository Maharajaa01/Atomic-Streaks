<script setup lang="ts">
/** The details of one exercise: name, how it's counted, sets and target. */
import type { Measure, PlanExercise, WeightUnit } from "@/api/workout"
import NumberStepper from "@/components/ui/NumberStepper.vue"
import SegmentedControl from "@/components/ui/SegmentedControl.vue"
import { parseAmount } from "@/lib/workout"

const model = defineModel<PlanExercise>({ required: true })
defineProps<{ id: string }>()

const MEASURES: { value: Measure; label: string }[] = [
	{ value: "Weight and reps", label: "Weight" },
	{ value: "Reps", label: "Reps only" },
	{ value: "Time", label: "Time" },
]
const UNITS: { value: WeightUnit; label: string }[] = [
	{ value: "kg", label: "kg" },
	{ value: "lbs", label: "lbs" },
]
</script>

<template>
	<div class="space-y-4">
		<div>
			<label :for="`${id}-name`" class="field-label">Exercise</label>
			<input :id="`${id}-name`" v-model="model.exercise" class="field" maxlength="80" autocomplete="off" placeholder="e.g. Shoulder press" />
		</div>
		<div>
			<span class="field-label">What do you count?</span>
			<SegmentedControl v-model="model.measure" :options="MEASURES" label="What do you count?" />
		</div>
		<div class="grid grid-cols-2 gap-3">
			<div>
				<span class="field-label">Sets</span>
				<NumberStepper v-model="model.sets" label="sets" :min="1" :max="10" />
			</div>
			<div>
				<label :for="`${id}-target`" class="field-label">{{ model.measure === "Time" ? "Target seconds" : "Target reps" }}</label>
				<input :id="`${id}-target`" v-model="model.target" class="field" maxlength="20" autocomplete="off" :placeholder="model.measure === 'Time' ? '30-45' : '8-10'" />
			</div>
		</div>
		<div v-if="model.measure === 'Weight and reps'">
			<div class="grid grid-cols-2 items-end gap-3">
				<div>
					<label :for="`${id}-weight`" class="field-label">Weight (optional)</label>
					<input
						:id="`${id}-weight`"
						:value="model.weight || ''"
						type="text"
						inputmode="decimal"
						maxlength="7"
						class="field"
						placeholder="Last time's"
						:aria-describedby="`${id}-weight-hint`"
						@input="model.weight = parseAmount(($event.target as HTMLInputElement).value, 2)"
					/>
				</div>
				<SegmentedControl v-model="model.unit" :options="UNITS" label="Weight in" />
			</div>
			<p :id="`${id}-weight-hint`" class="mt-1.5 text-[13px] text-ink-500 dark:text-ink-400">Leave it empty to start from what you lifted last time.</p>
		</div>
	</div>
</template>
