<script setup lang="ts">
/** Mon to Sun toggle buttons. `single` allows at most one day. */
import { WEEKDAYS } from "@/lib/workout"

const model = defineModel<string[]>({ required: true })
const props = defineProps<{ label: string; single?: boolean }>()

function toggle(day: string) {
	if (model.value.includes(day)) model.value = model.value.filter((d) => d !== day)
	else model.value = props.single ? [day] : WEEKDAYS.filter((d) => d === day || model.value.includes(d))
}
</script>

<template>
	<div role="group" :aria-label="label" class="grid grid-cols-7 gap-1.5">
		<button
			v-for="d in WEEKDAYS"
			:key="d"
			type="button"
			class="h-11 rounded-xl text-[13px] font-bold transition"
			:class="model.includes(d) ? 'bg-grape-500 text-white' : 'bg-ink-100 text-ink-700 hover:bg-ink-200 dark:bg-night-800 dark:text-ink-200'"
			:aria-label="d"
			:aria-pressed="model.includes(d)"
			@click="toggle(d)"
		>
			{{ d.slice(0, 3) }}
		</button>
	</div>
</template>
