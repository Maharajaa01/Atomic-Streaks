<script setup lang="ts">
import type { MealInput } from "@/api/meal"
import TextField from "@/components/ui/TextField.vue"
import { parseAmount } from "@/lib/workout"

const model = defineModel<MealInput>({ required: true })
defineProps<{ id: string }>()
const amount = (e: Event, decimals: 0 | 2) => parseAmount((e.target as HTMLInputElement).value, decimals)
</script>

<template>
	<div class="space-y-4">
		<div class="grid grid-cols-[minmax(0,1fr)_9.75rem] gap-3">
			<TextField :id="`${id}-title`" v-model="model.title" label="Meal" maxlength="80" autocomplete="off" placeholder="e.g. Breakfast" />
			<div>
				<label :for="`${id}-time`" class="field-label">Time</label>
				<input :id="`${id}-time`" :value="model.meal_time ?? ''" type="time" class="field px-3" @input="model.meal_time = ($event.target as HTMLInputElement).value || null" />
			</div>
		</div>
		<div>
			<label :for="`${id}-foods`" class="field-label">What to eat</label>
			<textarea :id="`${id}-foods`" v-model="model.foods" rows="2" maxlength="500" class="field h-auto py-3" placeholder="e.g. 3 eggs, 50 g oats, 150 ml milk" />
		</div>
		<div class="grid grid-cols-2 gap-3">
			<div>
				<label :for="`${id}-protein`" class="field-label">Protein (g)</label>
				<input :id="`${id}-protein`" :value="model.protein || ''" type="text" inputmode="decimal" maxlength="6" class="field" placeholder="0" @input="model.protein = amount($event, 2)" />
			</div>
			<div>
				<label :for="`${id}-calories`" class="field-label">Calories (kcal)</label>
				<input :id="`${id}-calories`" :value="model.calories || ''" type="text" inputmode="numeric" maxlength="5" class="field" placeholder="0" @input="model.calories = amount($event, 0)" />
			</div>
		</div>
	</div>
</template>
