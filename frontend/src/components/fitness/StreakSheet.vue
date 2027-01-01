<script setup lang="ts">
/** The burning flame shown when today's first tick makes the streak grow. */
import { computed } from "vue"

import StreakFlame from "@/components/habits/StreakFlame.vue"
import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"

const props = defineProps<{ open: boolean; days: number; title: string }>()
const emit = defineEmits<{ close: [] }>()
const message = computed(() => (props.days <= 1 ? "The fire is lit! Day one is the hardest." : `${props.days} days in a row. Keep it burning!`))
</script>

<template>
	<BottomSheet :open="open" :title="title" @close="emit('close')">
		<div class="text-center">
			<div class="flex justify-center"><StreakFlame lit :heat="Math.min(days / 30, 1)" :size="140" /></div>
			<p class="-mt-2 font-display text-[60px] font-extrabold leading-none tabular-nums text-tangerine-600 dark:text-tangerine-400">{{ days }}</p>
			<p class="mt-1 text-[16px] font-bold">day streak</p>
			<p class="mt-2 text-[15px] text-ink-600 dark:text-ink-300" role="status">{{ message }}</p>
			<AppButton class="mt-5" size="lg" block @click="emit('close')">Keep going</AppButton>
		</div>
	</BottomSheet>
</template>
