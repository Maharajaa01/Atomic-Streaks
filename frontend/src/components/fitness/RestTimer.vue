<script setup lang="ts">
/** Counts down the rest after a set. Uses the clock, so it stays right when the phone was locked. */
import { Timer } from "lucide-vue-next"
import { computed, onBeforeUnmount, ref } from "vue"

import { formatSeconds } from "@/lib/workout"

const props = defineProps<{ seconds: number }>()
const emit = defineEmits<{ done: [] }>()

const end = ref(Date.now() + props.seconds * 1000)
const now = ref(Date.now())
const left = computed(() => Math.max(0, Math.ceil((end.value - now.value) / 1000)))

const tick = setInterval(() => {
	now.value = Date.now()
	if (left.value > 0) return
	clearInterval(tick)
	navigator.vibrate?.([200, 100, 200])
	emit("done")
}, 250)
onBeforeUnmount(() => clearInterval(tick))
</script>

<template>
	<div class="flex items-center gap-2 rounded-2xl bg-ink-900 py-1.5 pl-4 pr-1.5 text-white dark:bg-night-700">
		<Timer class="h-5 w-5 shrink-0 text-sun-500" />
		<span class="flex-1 text-[15px] font-bold">Rest <span role="timer" class="font-display text-[20px] font-extrabold tabular-nums">{{ formatSeconds(left) }}</span></span>
		<button type="button" class="h-11 rounded-xl px-3 text-[14px] font-bold hover:bg-white/10" aria-label="Add 30 seconds of rest" @click="end += 30000">+30 s</button>
		<button type="button" class="h-11 rounded-xl bg-white/15 px-4 text-[14px] font-bold hover:bg-white/25" @click="emit('done')">Skip</button>
	</div>
</template>
