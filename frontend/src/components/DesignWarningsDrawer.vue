<template>
	<aside
		data-testid="design-warnings-drawer"
		role="region"
		aria-label="Design warnings and errors"
		class="absolute top-0 right-0 bottom-0 z-40 flex w-[420px] max-w-[94vw] flex-col border-l border-[#cfd4da] bg-white shadow-[-4px_0_16px_rgba(0,0,0,0.12)]"
	>
		<!-- Header -->
		<div class="flex items-center justify-between border-b border-[#e5e7eb] px-4 py-3">
			<div class="flex items-center gap-2">
				<span
					class="lucide-alert-triangle size-4 shrink-0"
					:class="
						errorCount > 0
							? 'text-red-600'
							: warningCount > 0
							? 'text-amber-600'
							: 'text-slate-400'
					"
					aria-hidden="true"
				/>
				<span class="text-[15px] font-semibold text-[#1e293b]">Warnings &amp; Issues</span>
			</div>
			<button
				type="button"
				aria-label="Close warnings drawer"
				data-testid="close-design-warnings"
				class="flex size-7 items-center justify-center rounded-[4px] text-[#64748b] transition hover:bg-[#f1f5f9] hover:text-[#0f172a]"
				@click="emit('close')"
			>
				✕
			</button>
		</div>

		<!-- Summary Badges -->
		<div
			v-if="issues.length"
			class="flex items-center gap-2 border-b border-[#f0f1f3] bg-[#f8fafc] px-4 py-2 text-[11.5px] font-medium"
		>
			<span
				v-if="errorCount > 0"
				class="rounded-full border border-red-200 bg-red-50 px-2.5 py-0.5 text-red-700"
			>
				{{ errorCount }} {{ errorCount === 1 ? "error" : "errors" }}
			</span>
			<span
				v-if="warningCount > 0"
				class="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-amber-800"
			>
				{{ warningCount }} {{ warningCount === 1 ? "warning" : "warnings" }}
			</span>
		</div>

		<!-- Body -->
		<div class="flex-1 overflow-y-auto p-3.5 text-[12px] text-[#1e293b]">
			<div v-if="issues.length" class="flex flex-col gap-2.5">
				<button
					v-for="(issue, idx) in issues"
					:key="`${issue.code}-${issue.path}-${idx}`"
					type="button"
					:data-testid="`warning-drawer-item-${idx}`"
					class="w-full rounded-[6px] border p-3 text-left transition hover:shadow-xs"
					:class="
						issue.severity === 'error'
							? 'border-red-200 bg-red-50/80 text-red-900 hover:bg-red-50'
							: 'border-amber-200 bg-amber-50/80 text-amber-900 hover:bg-amber-50'
					"
					@click="onSelectIssue(issue)"
				>
					<div class="flex items-center justify-between gap-2 font-semibold">
						<span>
							{{
								issue.severity === "error"
									? "Engineering Error"
									: "Engineering Warning"
							}}
							<span v-if="issue.panel" class="font-mono text-[11px] opacity-75">
								· {{ issue.panel }}
							</span>
						</span>
						<span
							v-if="issue.path"
							class="rounded bg-white/75 px-1.5 py-0.5 font-mono text-[10.5px] opacity-80"
						>
							{{ issue.path }}
						</span>
					</div>
					<p class="mt-1.5 leading-relaxed opacity-90">
						{{ issue.message }}
						<template v-if="issue.hint"> — {{ issue.hint }}</template>
					</p>
				</button>
			</div>

			<div
				v-else
				class="flex flex-col items-center justify-center rounded-[6px] border border-dashed border-[#dce1e7] bg-[#f8fafc] px-4 py-10 text-center"
			>
				<span
					class="lucide-check-circle-2 mb-2 size-6 text-emerald-600"
					aria-hidden="true"
				/>
				<p class="text-[13px] font-semibold text-[#1e293b]">No warnings or errors</p>
				<p class="mt-1 text-[11.5px] text-[#64748b]">
					All profile, glass, and pricing checks look good.
				</p>
			</div>
		</div>
	</aside>
</template>

<script setup lang="ts">
import { computed } from "vue";
import type { Issue } from "@/api";

const props = defineProps<{
	issues: Issue[];
}>();

const emit = defineEmits<{
	close: [];
	selectPath: [path: string];
}>();

const errorCount = computed(() => props.issues.filter((i) => i.severity === "error").length);
const warningCount = computed(() => props.issues.filter((i) => i.severity !== "error").length);

function onSelectIssue(issue: Issue) {
	if (issue.path) emit("selectPath", issue.path);
}
</script>
