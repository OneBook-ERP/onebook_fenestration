<template>
	<div class="mx-auto max-w-[1180px] px-6 py-6" data-testid="global-settings-page">
		<!-- Header + Search Bar -->
		<header
			class="mb-6 flex flex-wrap items-center justify-between gap-4 border-b border-outline-gray-2 pb-5"
		>
			<div>
				<h1 class="text-xl font-semibold tracking-tight text-ink-gray-9">Settings</h1>
				<p class="mt-1 text-[13px] text-ink-gray-5">
					Configure global fenestration settings, calculation rules, glazing, and
					production tolerances.
				</p>
			</div>

			<div class="relative w-full sm:w-64">
				<span
					class="lucide-search pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-gray-4"
				/>
				<input
					v-model="searchQuery"
					type="search"
					placeholder="Search settings..."
					aria-label="Search settings"
					data-testid="settings-search-input"
					class="h-9 w-full rounded-lg border border-outline-gray-2 bg-surface-white pl-9 pr-3 text-[13px] text-ink-gray-9 placeholder:text-ink-gray-4 focus:border-outline-gray-4 focus:outline-none"
				/>
			</div>
		</header>

		<div v-if="loading" class="py-16 text-center text-sm text-ink-gray-5">
			Loading global fenestration settings…
		</div>

		<div
			v-else-if="loadError"
			data-testid="settings-load-error"
			class="space-y-3 rounded-xl border border-red-200 bg-red-50/60 p-5"
		>
			<Alert theme="red" :title="loadError" />
			<div>
				<Button variant="outline" label="Retry" @click="loadSettings" />
			</div>
		</div>

		<div v-else class="space-y-6">
			<Alert v-if="saveError" theme="red" :title="saveError" />
			<Alert v-if="saveBanner" theme="green" :title="saveBanner" />

			<!-- Cross-tab indicator if Cutting tolerances have unsaved edits -->
			<div
				v-if="cuttingDirty && !showSection('cutting')"
				data-testid="cutting-dirty-banner"
				class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900"
			>
				<span>You have unsaved changes in Cutting &amp; Production tolerances.</span>
				<div class="flex items-center gap-2">
					<Button
						size="sm"
						variant="outline"
						label="View Cutting"
						@click="router.push('/settings?tab=cutting')"
					/>
					<Button
						size="sm"
						variant="subtle"
						label="Discard"
						data-testid="discard-cutting-dirty-btn"
						@click="discardCuttingChanges"
					/>
				</div>
			</div>

			<!-- Empty Search State -->
			<div
				v-if="!hasSearchResults"
				data-testid="settings-search-empty"
				class="flex flex-col items-center justify-center rounded-xl border border-outline-gray-2 bg-surface-white px-6 py-14 text-center"
			>
				<span class="lucide-search mb-2.5 size-6 text-ink-gray-4" />
				<p class="text-sm font-medium text-ink-gray-9">
					No settings match "{{ searchQuery.trim() }}"
				</p>
				<p class="mt-1 text-xs text-ink-gray-5">
					Try searching for price structure, glazing, bead, kerf, or cutting.
				</p>
				<Button
					class="mt-4"
					variant="outline"
					label="Clear search"
					data-testid="clear-settings-search-btn"
					@click="searchQuery = ''"
				/>
			</div>

			<!-- Section: Price & calculation -->
			<section v-if="showSection('price-calculation')" class="space-y-4">
				<div>
					<h2 class="text-[16px] font-semibold text-ink-gray-9">
						Price &amp; calculation
					</h2>
					<p class="mt-0.5 text-[13px] text-ink-gray-5">
						Configure prices and calculations rules.
					</p>
				</div>

				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<button
						type="button"
						data-testid="price-structure-card"
						class="group flex items-start justify-between gap-3 rounded-xl border border-outline-gray-2 bg-surface-gray-1/60 p-4 text-left transition-all hover:border-outline-gray-3 hover:bg-surface-white hover:shadow-sm"
						@click="router.push('/settings/price-structure')"
					>
						<div class="min-w-0">
							<h3 class="text-[14px] font-semibold text-ink-gray-9">
								Price structure
							</h3>
							<p class="mt-1 text-[12.5px] leading-relaxed text-ink-gray-5">
								Create, update the overall costing structure for the entire project
							</p>
						</div>
						<span
							class="lucide-arrow-up-right mt-0.5 size-4 shrink-0 text-ink-gray-4 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-ink-gray-8"
						/>
					</button>
				</div>
			</section>

			<!-- Section: Glazing & Bead -->
			<section v-if="canReadGlazing && showSection('glazing')" class="space-y-4">
				<div>
					<h2 class="text-[16px] font-semibold text-ink-gray-9">
						Glazing &amp; Bead Configuration
					</h2>
					<p class="mt-0.5 text-[13px] text-ink-gray-5">
						Manage automatic pocket width solvers and global glazing bead/gasket rules.
					</p>
				</div>

				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<button
						type="button"
						data-testid="glazing-rules-card"
						class="group flex items-start justify-between gap-3 rounded-xl border border-outline-gray-2 bg-surface-gray-1/60 p-4 text-left transition-all hover:border-outline-gray-3 hover:bg-surface-white hover:shadow-sm"
						@click="router.push('/series-studio/glazing-config')"
					>
						<div class="min-w-0">
							<div class="flex items-center gap-2">
								<h3 class="text-[14px] font-semibold text-ink-gray-9">
									Bead &amp; Gasket Rules
								</h3>
								<Badge
									theme="gray"
									:label="`${summary.glazing_rules_count} ${summary.glazing_rules_count === 1 ? 'rule' : 'rules'}`"
								/>
							</div>
							<p class="mt-1 text-[12.5px] leading-relaxed text-ink-gray-5">
								Configure BW − GT = R auto-solver widths and thickness mappings per
								series.
							</p>
						</div>
						<span
							class="lucide-arrow-up-right mt-0.5 size-4 shrink-0 text-ink-gray-4 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-ink-gray-8"
						/>
					</button>
				</div>
			</section>

			<!-- Section: Cutting & Production -->
			<section v-if="showSection('cutting')" class="space-y-4">
				<div class="flex flex-wrap items-center gap-2.5">
					<div>
						<h2 class="text-[16px] font-semibold text-ink-gray-9">
							Cutting &amp; Production Tolerances
						</h2>
						<p class="mt-0.5 text-[13px] text-ink-gray-5">
							Control CNC saw blade kerf, stock bar end trim, and reusable rest
							thresholds.
						</p>
					</div>
					<Badge v-if="cuttingDirty" theme="amber" label="Unsaved" />
				</div>

				<div class="rounded-xl border border-outline-gray-2 bg-surface-white p-5">
					<div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
						<div>
							<label
								for="settings-cut-kerf"
								class="mb-1.5 block text-xs font-medium text-ink-gray-7"
							>
								Cutting Kerf (mm)
							</label>
							<input
								id="settings-cut-kerf"
								v-model="form.cut_kerf_mm"
								type="number"
								min="0"
								step="0.5"
								:disabled="!canWrite"
								class="h-9 w-full rounded-lg border border-outline-gray-2 bg-surface-white px-3 text-[13px] text-ink-gray-9 focus:border-outline-gray-4 focus:outline-none disabled:bg-surface-gray-1"
								@input="cuttingDirty = true"
							/>
						</div>

						<div>
							<label
								for="settings-bar-trim"
								class="mb-1.5 block text-xs font-medium text-ink-gray-7"
							>
								Bar End Trim (mm)
							</label>
							<input
								id="settings-bar-trim"
								v-model="form.bar_trim_mm"
								type="number"
								min="0"
								step="1"
								:disabled="!canWrite"
								class="h-9 w-full rounded-lg border border-outline-gray-2 bg-surface-white px-3 text-[13px] text-ink-gray-9 focus:border-outline-gray-4 focus:outline-none disabled:bg-surface-gray-1"
								@input="cuttingDirty = true"
							/>
						</div>

						<div>
							<label
								for="settings-min-rest"
								class="mb-1.5 block text-xs font-medium text-ink-gray-7"
							>
								Minimum Rest Length (mm)
							</label>
							<input
								id="settings-min-rest"
								v-model="form.min_rest_mm"
								type="number"
								min="0"
								step="10"
								:disabled="!canWrite"
								class="h-9 w-full rounded-lg border border-outline-gray-2 bg-surface-white px-3 text-[13px] text-ink-gray-9 focus:border-outline-gray-4 focus:outline-none disabled:bg-surface-gray-1"
								@input="cuttingDirty = true"
							/>
						</div>
					</div>

					<div
						class="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-outline-gray-1 pt-3.5"
					>
						<span class="text-xs text-ink-gray-4">
							{{
								canWrite
									? "Applies globally to cutting optimization."
									: "Read-only: System Manager access needed to edit."
							}}
						</span>
						<Button
							v-if="canWrite"
							variant="solid"
							label="Save Cutting Settings"
							:loading="savingCutting"
							:disabled="!cuttingDirty || savingCutting"
							data-testid="save-cutting-settings-btn"
							@click="saveCuttingSettings"
						/>
					</div>
				</div>
			</section>
		</div>
	</div>
</template>

<script setup lang="ts">
import { Alert, Badge, Button } from "frappe-ui";
import { computed, onMounted, onUnmounted, reactive, ref, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import {
	getGlobalSettings,
	saveGlobalSettings,
	type GlobalSettingsResponse,
} from "@/api";

type SettingsTabKey = "price-calculation" | "glazing" | "cutting";

const route = useRoute();
const router = useRouter();

const loading = ref(true);
const loadError = ref("");
const saveError = ref("");
const saveBanner = ref("");
const searchQuery = ref("");
const cuttingDirty = ref(false);
const savingCutting = ref(false);
const canWrite = ref(false);
const canReadGlazing = ref(true);

const form = reactive<{
	cut_kerf_mm: number | string;
	bar_trim_mm: number | string;
	min_rest_mm: number | string;
}>({
	cut_kerf_mm: 10,
	bar_trim_mm: 20,
	min_rest_mm: 500,
});

const savedCuttingSnapshot = reactive({
	cut_kerf_mm: 10,
	bar_trim_mm: 20,
	min_rest_mm: 500,
});

const summary = reactive<Pick<GlobalSettingsResponse["summary"], "glazing_rules_count">>({
	glazing_rules_count: 0,
});

const activeTab = computed<SettingsTabKey>(() => {
	const t = String(route.query.tab ?? "");
	return t === "glazing" || t === "cutting" ? t : "price-calculation";
});

function matchesSearch(keywords: string): boolean {
	const tokens = searchQuery.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
	if (!tokens.length) return true;
	const haystack = keywords.toLowerCase();
	return tokens.every((tok) => haystack.includes(tok));
}

function showSection(key: SettingsTabKey): boolean {
	if (!searchQuery.value.trim()) return activeTab.value === key;
	if (key === "price-calculation") {
		return matchesSearch(
			"price structure calculation costing overall create update entire project rules"
		);
	}
	if (key === "glazing") {
		return matchesSearch(
			"glazing bead gasket rules thickness bw gt pocket width auto solver configuration"
		);
	}
	return matchesSearch(
		"cutting production tolerances kerf saw blade stock bar end trim minimum rest length"
	);
}

const hasSearchResults = computed(() => {
	if (!searchQuery.value.trim()) return true;
	return (
		showSection("price-calculation") ||
		(canReadGlazing.value && showSection("glazing")) ||
		showSection("cutting")
	);
});

function applyResponse(res: GlobalSettingsResponse) {
	form.cut_kerf_mm = res.settings.cut_kerf_mm;
	form.bar_trim_mm = res.settings.bar_trim_mm;
	form.min_rest_mm = res.settings.min_rest_mm;
	savedCuttingSnapshot.cut_kerf_mm = res.settings.cut_kerf_mm;
	savedCuttingSnapshot.bar_trim_mm = res.settings.bar_trim_mm;
	savedCuttingSnapshot.min_rest_mm = res.settings.min_rest_mm;
	summary.glazing_rules_count = res.summary.glazing_rules_count;
	canWrite.value = res.permissions.can_write_settings;
	canReadGlazing.value = res.permissions.can_read_glazing;
}

function discardCuttingChanges() {
	form.cut_kerf_mm = savedCuttingSnapshot.cut_kerf_mm;
	form.bar_trim_mm = savedCuttingSnapshot.bar_trim_mm;
	form.min_rest_mm = savedCuttingSnapshot.min_rest_mm;
	cuttingDirty.value = false;
	saveError.value = "";
}

async function loadSettings() {
	loading.value = true;
	loadError.value = "";
	saveError.value = "";
	try {
		const res = await getGlobalSettings();
		if (!res.ok) {
			loadError.value = res.message || "Could not load settings";
			return;
		}
		applyResponse(res);
		cuttingDirty.value = false;
	} catch (e) {
		loadError.value = e instanceof Error ? e.message : "Could not load settings";
	} finally {
		loading.value = false;
	}
}

async function saveCuttingSettings() {
	saveError.value = "";
	saveBanner.value = "";

	const fields = [
		["Cutting Kerf (mm)", form.cut_kerf_mm],
		["Bar End Trim (mm)", form.bar_trim_mm],
		["Minimum Rest Length (mm)", form.min_rest_mm],
	] as const;
	for (const [label, raw] of fields) {
		if (raw === "" || raw === null || raw === undefined || Number.isNaN(Number(raw))) {
			saveError.value = `${label} must be a valid number.`;
			return;
		}
		if (Number(raw) < 0) {
			saveError.value = `${label} cannot be negative.`;
			return;
		}
	}

	savingCutting.value = true;
	try {
		const res = await saveGlobalSettings({
			cut_kerf_mm: Number(form.cut_kerf_mm),
			bar_trim_mm: Number(form.bar_trim_mm),
			min_rest_mm: Number(form.min_rest_mm),
		});
		if (!res.ok) {
			saveError.value = res.message || "Could not save cutting settings";
			return;
		}
		applyResponse(res);
		cuttingDirty.value = false;
		saveBanner.value = "Cutting & production settings saved.";
	} catch (e) {
		saveError.value = e instanceof Error ? e.message : "Could not save cutting settings";
	} finally {
		savingCutting.value = false;
	}
}

function onBeforeUnload(e: BeforeUnloadEvent) {
	if (!cuttingDirty.value) return;
	e.preventDefault();
	e.returnValue = "";
}

onBeforeRouteLeave(() => {
	if (!cuttingDirty.value) return true;
	return window.confirm("You have unsaved cutting settings changes. Leave without saving?");
});

watch(
	() => route.query.tab,
	() => {
		saveBanner.value = "";
		saveError.value = "";
	}
);

onMounted(() => {
	window.addEventListener("beforeunload", onBeforeUnload);
	void loadSettings();
});

onUnmounted(() => {
	window.removeEventListener("beforeunload", onBeforeUnload);
});
</script>
