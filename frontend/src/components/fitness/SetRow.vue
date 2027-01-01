<script setup lang="ts">
/** One set: weight, reps (or seconds) and a big tick. Tapping a number selects it, so typing replaces it. */
import { Check } from "lucide-vue-next"

import type { WorkoutSet } from "@/api/workout"
import { parseAmount } from "@/lib/workout"

const props = defineProps<{ set: WorkoutSet; number: number }>()
const emit = defineEmits<{ weight: [value: number]; reps: [value: number]; toggle: [] }>()

const value = (e: Event) => (e.target as HTMLInputElement).value
const select = (e: Event) => (e.target as HTMLInputElement).select()
const label = (what: string) => `${props.set.exercise}, set ${props.number}, ${what}`
</script>

<template>
	<div class="flex items-center gap-2 rounded-2xl p-1.5 transition-colors" :class="set.is_done ? 'bg-mint-50 dark:bg-mint-500/10' : ''">
		<span class="w-5 shrink-0 text-center text-[14px] font-extrabold tabular-nums text-ink-500 dark:text-ink-400" aria-hidden="true">{{ number }}</span>
		<label v-if="set.measure === 'Weight and reps'" class="set-box">
			<input
				:value="set.weight || ''"
				type="text"
				inputmode="decimal"
				maxlength="7"
				placeholder="0"
				class="set-input"
				:aria-label="label(`weight in ${set.unit}`)"
				@focus="select"
				@input="emit('weight', parseAmount(value($event), 2))"
			/>
			<span class="set-unit">{{ set.unit }}</span>
		</label>
		<label class="set-box">
			<input
				:value="set.reps || ''"
				type="text"
				inputmode="numeric"
				maxlength="5"
				:placeholder="set.target || '0'"
				class="set-input"
				:aria-label="label(set.measure === 'Time' ? 'seconds' : 'reps')"
				@focus="select"
				@input="emit('reps', parseAmount(value($event), 0))"
			/>
			<span class="set-unit">{{ set.measure === "Time" ? "sec" : "reps" }}</span>
		</label>
		<button
			type="button"
			class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl border-2 transition active:scale-95"
			:class="set.is_done ? 'border-mint-500 bg-mint-500 text-white' : 'border-ink-300 text-ink-300 hover:border-mint-500 dark:border-night-600 dark:text-night-600'"
			:aria-label="label('done')"
			:aria-pressed="!!set.is_done"
			@click="emit('toggle')"
		>
			<Check class="h-6 w-6" :stroke-width="3" />
		</button>
	</div>
</template>

<style scoped>
.set-box {
	@apply flex h-12 min-w-0 flex-1 items-center rounded-2xl border-2 border-ink-200 bg-white pr-2.5 focus-within:border-grape-500 dark:border-night-700 dark:bg-night-850 dark:focus-within:border-grape-400;
}
.set-input {
	@apply h-full w-full min-w-0 select-text bg-transparent pl-2 text-center font-display text-[19px] font-extrabold tabular-nums text-ink-900 outline-none placeholder:font-semibold placeholder:text-ink-300 focus-visible:ring-0 focus-visible:ring-offset-0 dark:text-white dark:placeholder:text-night-600;
}
.set-unit {
	@apply shrink-0 text-[12px] font-bold text-ink-500 dark:text-ink-400;
}
</style>
