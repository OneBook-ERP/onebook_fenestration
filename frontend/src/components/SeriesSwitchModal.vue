<template>
	<div
		v-if="open && candidates.length"
		data-testid="series-switch-modal"
		role="dialog"
		aria-modal="true"
		aria-labelledby="series-switch-modal-title"
		class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/35 px-4 backdrop-blur-[2px]"
		@click.self="emit('cancel')"
	>
		<div
			class="w-full max-w-[440px] overflow-hidden rounded-[8px] border border-[#dcdfe4] bg-white shadow-[0_14px_36px_rgba(15,23,42,0.18)]"
		>
			<div class="border-b border-[#f0f1f3] px-5 py-4">
				<div class="flex items-start gap-3">
					<div
						class="flex size-9 shrink-0 items-center justify-center rounded-full bg-amber-50 text-amber-600"
					>
						<span class="lucide-arrow-left-right size-4" aria-hidden="true" />
					</div>
					<div class="min-w-0 flex-1">
						<h3
							id="series-switch-modal-title"
							class="text-[15px] font-semibold text-[#1e293b]"
						>
							<template v-if="candidates.length === 1">
								Switch series to {{ candidates[0].series }}?
							</template>
							<template v-else> Select a series for {{ targetProduct }} </template>
						</h3>
						<p class="mt-1 text-[12.5px] leading-relaxed text-[#64748b]">
							Series <b class="text-[#0f172a]">{{ currentSeries }}</b> does not offer
							<b class="text-[#0f172a]">{{ targetProduct }}</b> profiles.
							<template v-if="candidates.length === 1">
								<b class="text-[#0f172a]">{{ candidates[0].series }}</b> supports
								{{ candidates[0].supported_products.join(", ") }}. Switch this
								design to <b class="text-[#0f172a]">{{ candidates[0].series }}</b
								>?
							</template>
							<template v-else>
								Choose which compatible series to switch this design to:
							</template>
						</p>
					</div>
				</div>
			</div>

			<div
				v-if="candidates.length > 1"
				class="max-h-[260px] space-y-2 overflow-y-auto px-5 py-3.5"
			>
				<label
					v-for="cand in candidates"
					:key="cand.series"
					:data-testid="`series-switch-option-${cand.series}`"
					class="flex cursor-pointer items-center gap-3 rounded-[6px] border px-3 py-2.5 text-[13px] transition"
					:class="
						selectedSeries === cand.series
							? 'border-[#1a6fd4] bg-[#eef5ff]/60'
							: 'border-[#e2e8f0] bg-white hover:bg-[#f8fafc]'
					"
				>
					<input
						v-model="selectedSeries"
						type="radio"
						name="eva-target-series"
						:value="cand.series"
						class="size-4 accent-[#1a6fd4]"
					/>
					<div class="min-w-0 flex-1">
						<div class="flex items-center gap-2 font-semibold text-[#0f172a]">
							<span>{{ cand.series }}</span>
							<span class="font-mono text-[11px] font-normal text-[#64748b]">
								{{ cand.version }}
							</span>
						</div>
						<div v-if="cand.title" class="truncate text-[11.5px] text-[#475569]">
							{{ cand.title }}
						</div>
						<div class="mt-1 flex flex-wrap gap-1">
							<span
								v-for="prod in cand.supported_products"
								:key="prod"
								class="rounded px-1.5 py-0.5 text-[10px] font-semibold"
								:class="
									prod === targetProduct
										? 'bg-[#e6effb] text-[#1a6fd4]'
										: 'bg-[#f1f5f9] text-[#475569]'
								"
							>
								{{ prod }}
							</span>
						</div>
					</div>
				</label>
			</div>

			<div
				class="flex items-center justify-end gap-2 border-t border-[#f0f1f3] bg-[#f8fafc] px-5 py-3"
			>
				<button
					type="button"
					data-testid="cancel-series-switch-btn"
					class="h-8 rounded-[4px] border border-[#d1d5db] bg-white px-3.5 text-[13px] font-medium text-[#374151] hover:bg-[#f3f4f6]"
					@click="emit('cancel')"
				>
					Cancel
				</button>
				<button
					type="button"
					data-testid="confirm-series-switch-btn"
					:disabled="!selectedEntry"
					class="h-8 rounded-[4px] bg-[#1a6fd4] px-3.5 text-[13px] font-semibold text-white hover:bg-[#155db3] disabled:cursor-not-allowed disabled:opacity-50"
					@click="onConfirm"
				>
					<template v-if="candidates.length === 1">
						Switch to {{ candidates[0].series }}
					</template>
					<template v-else> Switch to {{ selectedEntry?.series || "Series" }} </template>
				</button>
			</div>
		</div>
	</div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { SeriesCatalogEntry, SupportedProduct } from "@/design/seriesSwitch";

const props = defineProps<{
	open: boolean;
	currentSeries: string;
	targetProduct: SupportedProduct;
	candidates: SeriesCatalogEntry[];
}>();

const emit = defineEmits<{
	confirm: [entry: SeriesCatalogEntry];
	cancel: [];
}>();

const selectedSeries = ref("");

watch(
	[() => props.open, () => props.candidates],
	([isOpen, cands]) => {
		if (isOpen && cands.length) {
			selectedSeries.value = cands[0].series;
		}
	},
	{ immediate: true }
);

const selectedEntry = computed(
	() => props.candidates.find((c) => c.series === selectedSeries.value) ?? props.candidates[0]
);

function onConfirm() {
	if (selectedEntry.value) emit("confirm", selectedEntry.value);
}
</script>
