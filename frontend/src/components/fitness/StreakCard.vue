<script setup lang="ts">
/** The streak and this week at a glance. */
import { Check, Flame, Minus, X } from "lucide-vue-next"
import { computed } from "vue"

import type { FitnessStreak } from "@/api/fitness"
import { formatDay } from "@/lib/dates"

const props = defineProps<{ streak: FitnessStreak; kind: "workout" | "meal" }>()

const message = computed(() => {
	const s = props.streak
	if (s.done_today) return "Done for today. Your streak is safe."
	if (!s.due_today) return "Nothing planned today. Your streak is safe."
	const first = props.kind === "workout" ? "Tick a set today" : "Tick a meal today"
	return s.current ? `${first} to keep it going.` : `${first} to start a streak.`
})
const LABEL = { done: "done", missed: "missed", rest: "nothing planned", open: "not done yet" }
const ICON = { done: Check, missed: X, rest: Minus, open: null }
</script>

<template>
	<section class="rounded-4xl bg-white p-4 shadow-soft dark:bg-night-900" :aria-label="`${kind} streak`">
		<div class="flex items-center gap-3">
			<span
				class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl"
				:class="streak.current ? 'bg-gradient-to-br from-tangerine-500 to-[#FF4D1A] text-white' : 'bg-ink-100 text-ink-400 dark:bg-night-800'"
			>
				<Flame class="h-6 w-6" :stroke-width="2.4" />
			</span>
			<div class="min-w-0 flex-1">
				<h2 class="text-[20px] font-extrabold leading-tight tabular-nums">{{ streak.current }} day streak</h2>
				<p class="text-[13px] leading-snug text-ink-500 dark:text-ink-400">{{ message }}</p>
			</div>
			<span v-if="streak.longest" class="shrink-0 self-start rounded-lg bg-ink-100 px-2 py-1 text-[12px] font-bold tabular-nums text-ink-600 dark:bg-night-800 dark:text-ink-300">Best {{ streak.longest }}</span>
		</div>
		<ol class="mt-3 grid grid-cols-7 gap-1">
			<li v-for="(d, i) in streak.week" :key="d.date" class="flex flex-col items-center gap-1" :aria-label="`${formatDay(d.date, { weekday: 'long' })}: ${LABEL[d.state]}`">
				<span class="text-[11px] font-bold text-ink-500 dark:text-ink-400" aria-hidden="true">{{ ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][i] }}</span>
				<span
					class="flex h-7 w-7 items-center justify-center rounded-full"
					:class="{
						'bg-tangerine-500 text-white': d.state === 'done',
						'bg-blush-50 text-blush-600 dark:bg-blush-500/10 dark:text-blush-400': d.state === 'missed',
						'text-ink-300 dark:text-night-600': d.state === 'rest',
						'border-2 border-ink-200 dark:border-night-700': d.state === 'open',
					}"
				>
					<component :is="ICON[d.state]" v-if="ICON[d.state]" class="h-4 w-4" :stroke-width="3" />
				</span>
			</li>
		</ol>
	</section>
</template>
