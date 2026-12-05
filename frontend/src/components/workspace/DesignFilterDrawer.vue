<template>
	<Dialog v-model="open" size="md">
		<template #title>
			<div class="flex items-center gap-2">
				<h3 class="text-2xl-semibold leading-6 text-ink-gray-8">Filter</h3>
				<Badge
					v-if="draftActiveCount"
					data-testid="filter-draft-count"
					size="sm"
					theme="blue"
					:label="`${draftActiveCount} active`"
				/>
			</div>
		</template>

		<div data-testid="design-filter-modal" class="space-y-4">
			<FormControl
				v-model="draft.systemType"
				type="select"
				label="System type"
				:options="withAll(options.systemTypes, draft.systemType, 'All system types')"
				data-testid="filter-system-type"
			/>

			<FormControl
				v-model="draft.seriesVersion"
				type="select"
				label="System / Series"
				:options="withAll(options.seriesVersions, draft.seriesVersion, 'All series')"
				data-testid="filter-series-version"
			/>

			<FormControl
				v-model="draft.designType"
				type="select"
				label="Design type"
				:options="withAll(options.designTypes, draft.designType, 'All design types')"
				data-testid="filter-design-type"
			/>

			<FormControl
				v-model="draft.finish"
				type="select"
				label="Surface finish"
				:options="withAll(options.finishes, draft.finish, 'All finishes')"
				data-testid="filter-finish"
			/>

			<FormControl
				v-model="draft.glass"
				type="select"
				label="Glass"
				:options="withAll(options.glasses, draft.glass, 'All glasses')"
				data-testid="filter-glass"
			/>

			<FormControl
				v-if="options.floors.length || draft.floor"
				v-model="draft.floor"
				type="select"
				label="Floor"
				:options="withAll(options.floors, draft.floor, 'All floors')"
				data-testid="filter-floor"
			/>

			<FormControl
				v-model="draft.status"
				type="select"
				label="Design status"
				:options="[
					{ label: 'All statuses', value: '' },
					{ label: 'OK (No issues)', value: 'ok' },
					{ label: 'Has Warnings', value: 'warn' },
					{ label: 'Has Errors', value: 'error' },
				]"
				data-testid="filter-status"
			/>
		</div>

		<template #actions>
			<div class="flex w-full items-center justify-end gap-2">
				<Button
					variant="subtle"
					label="Clear"
					data-testid="filter-clear-btn"
					:disabled="!canClear"
					@click="clearDraft"
				/>
				<Button
					variant="solid"
					label="Apply"
					data-testid="filter-apply-btn"
					@click="applyDraft"
				/>
			</div>
		</template>
	</Dialog>
</template>

<script lang="ts">
export interface DesignFilters {
	systemType: string;
	seriesVersion: string;
	designType: string;
	finish: string;
	glass: string;
	floor: string;
	status: string;
}

export interface SelectOption {
	label: string;
	value: string;
}

export interface DesignFilterOptions {
	systemTypes: SelectOption[];
	seriesVersions: SelectOption[];
	designTypes: SelectOption[];
	finishes: SelectOption[];
	glasses: SelectOption[];
	floors: SelectOption[];
}

export function emptyDesignFilters(): DesignFilters {
	return {
		systemType: "",
		seriesVersion: "",
		designType: "",
		finish: "",
		glass: "",
		floor: "",
		status: "",
	};
}
</script>

<script setup lang="ts">
import { Badge, Button, Dialog, FormControl } from "frappe-ui";
import { computed, reactive, watch } from "vue";

const props = defineProps<{
	modelValue: boolean;
	filters: DesignFilters;
	options: DesignFilterOptions;
}>();

const emit = defineEmits<{
	"update:modelValue": [value: boolean];
	apply: [filters: DesignFilters];
}>();

const open = computed({
	get: () => props.modelValue,
	set: (v: boolean) => emit("update:modelValue", v),
});

const draft = reactive<DesignFilters>(emptyDesignFilters());

watch(
	() => props.modelValue,
	(isOpen) => {
		if (isOpen) Object.assign(draft, props.filters);
	},
	{ immediate: true }
);

const draftActiveCount = computed(
	() => Object.values(draft).filter((v) => Boolean(v && String(v).trim())).length
);

const canClear = computed(
	() =>
		draftActiveCount.value > 0 ||
		Object.values(props.filters).some((v) => Boolean(v && String(v).trim()))
);

function withAll(opts: SelectOption[], currentVal: string, allLabel: string): SelectOption[] {
	const list = [{ label: allLabel, value: "" }, ...opts];
	if (currentVal && !list.some((o) => o.value === currentVal)) {
		list.push({ label: currentVal, value: currentVal });
	}
	return list;
}

function clearDraft() {
	Object.assign(draft, emptyDesignFilters());
	emit("apply", { ...draft });
	open.value = false;
}

function applyDraft() {
	emit("apply", { ...draft });
	open.value = false;
}
</script>
