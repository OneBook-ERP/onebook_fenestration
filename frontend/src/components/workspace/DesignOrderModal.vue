<template>
	<Dialog
		v-model="open"
		title="Design orders"
		icon="lucide-arrow-up-down"
		size="lg"
		:dismissible="!saving"
		:show-close-button="!saving"
	>
		<div data-testid="design-order-modal" class="space-y-3">
			<p class="text-[12.5px] leading-relaxed text-ink-gray-6">
				Drag designs or enter sequence numbers to set how they appear in the project grid,
				quotations, and PDF schedules.
			</p>

			<div class="flex flex-wrap items-center gap-2">
				<div class="min-w-0 flex-1">
					<FormControl
						v-model="search"
						type="search"
						size="sm"
						:disabled="saving"
						placeholder="Search designs"
						aria-label="Search design orders"
					>
						<template #prefix>
							<span
								class="lucide-search size-3.5 text-ink-gray-4"
								aria-hidden="true"
							/>
						</template>
					</FormControl>
				</div>
				<Dropdown :options="sortOptions">
					<Button
						size="sm"
						variant="outline"
						icon-left="lucide-arrow-up-down"
						icon-right="lucide-chevron-down"
						label="Sort by"
						:disabled="saving"
						data-testid="design-order-sort-btn"
					/>
				</Dropdown>
			</div>

			<div class="max-h-[50vh] overflow-y-auto pr-0.5">
				<div
					v-if="visibleRows.length"
					class="divide-y divide-outline-gray-1 overflow-hidden rounded-lg border border-outline-gray-2 bg-white"
				>
					<div
						v-for="row in visibleRows"
						:key="row.name"
						:data-testid="`order-row-${row.name}`"
						:draggable="!saving"
						class="flex items-center gap-2.5 px-3 py-2 text-[13px] transition-colors"
						:class="
							dragOverName === row.name && draggingName !== row.name
								? 'bg-blue-50/70 ring-1 ring-inset ring-blue-300'
								: draggingName === row.name
								? 'bg-surface-gray-2 opacity-60'
								: 'hover:bg-surface-gray-1'
						"
						@dragstart="onDragStart(row.name, $event)"
						@dragover.prevent="onDragOver(row.name)"
						@dragleave="onDragLeave(row.name, $event)"
						@drop.prevent="onDrop(row.name)"
						@dragend="onDragEnd"
					>
						<span
							class="lucide-grip-vertical size-4 shrink-0 cursor-grab text-ink-gray-4 active:cursor-grabbing"
							aria-hidden="true"
						/>
						<div class="min-w-0 flex-1">
							<div class="truncate font-medium text-ink-gray-9">
								{{ row.design_ref }}
								<span v-if="row.typology" class="font-normal text-ink-gray-5">
									· {{ row.typology }}</span
								>
							</div>
							<div
								v-if="row.design_name || row.location"
								class="truncate text-[11.5px] text-ink-gray-5"
							>
								{{ [row.design_name, row.location].filter(Boolean).join(" · ") }}
							</div>
						</div>
						<div class="flex shrink-0 items-center gap-1">
							<button
								type="button"
								:aria-label="`Move ${row.design_ref} up`"
								:data-testid="`order-up-${row.name}`"
								:disabled="saving || visibleIndexOfRow(row.name) <= 0"
								class="flex size-6 items-center justify-center rounded border border-outline-gray-2 text-ink-gray-6 hover:bg-surface-gray-2 disabled:cursor-not-allowed disabled:opacity-35"
								@click="moveStep(row.name, -1)"
							>
								<span class="lucide-chevron-up size-3.5" />
							</button>
							<button
								type="button"
								:aria-label="`Move ${row.design_ref} down`"
								:data-testid="`order-down-${row.name}`"
								:disabled="saving || visibleIndexOfRow(row.name) >= visibleRows.length - 1"
								class="flex size-6 items-center justify-center rounded border border-outline-gray-2 text-ink-gray-6 hover:bg-surface-gray-2 disabled:cursor-not-allowed disabled:opacity-35"
								@click="moveStep(row.name, 1)"
							>
								<span class="lucide-chevron-down size-3.5" />
							</button>
							<input
								type="number"
								min="1"
								:max="orderedRows.length"
								:aria-label="`Order for ${row.design_ref}`"
								:data-testid="`order-input-${row.name}`"
								:value="draftInputs[row.name] ?? String(indexOfRow(row.name) + 1)"
								:disabled="saving"
								class="h-7 w-14 rounded-md border border-outline-gray-2 bg-surface-gray-1 px-2 text-right text-[12.5px] font-medium text-ink-gray-9 tabular-nums [appearance:textfield] focus:border-outline-gray-4 focus:bg-white focus:outline-none [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"
								@input="onNumberInput(row.name, $event)"
								@change="onNumberChange(row.name, $event)"
							/>
						</div>
					</div>
				</div>
				<p
					v-else
					class="rounded-lg border border-dashed border-outline-gray-2 py-8 text-center text-xs text-ink-gray-5"
				>
					No matching designs.
				</p>
			</div>

			<Alert v-if="errorMsg" theme="red" :title="errorMsg" />
		</div>

		<template #actions>
			<div class="flex w-full items-center justify-end gap-2">
				<Button
					variant="subtle"
					label="Cancel"
					:disabled="saving"
					@click="open = false"
				/>
				<Button
					variant="solid"
					label="Save"
					data-testid="save-design-order-btn"
					:loading="saving"
					:disabled="!hasChanges"
					@click="saveOrder"
				/>
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { Alert, Button, Dialog, Dropdown, FormControl, toast } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { saveDesignOrder } from "@/api";

export interface OrderDesignItem {
	name: string;
	design_ref: string;
	design_name?: string;
	location?: string;
	typology?: string;
	qty: number;
	design_order?: number;
}

const props = defineProps<{
	modelValue: boolean;
	project: string;
	designs: OrderDesignItem[];
}>();

const emit = defineEmits<{
	"update:modelValue": [value: boolean];
	saved: [];
}>();

const search = ref("");
const orderedRows = ref<OrderDesignItem[]>([]);
const initialOrderNames = ref<string[]>([]);
const draftInputs = ref<Record<string, string>>({});
const draggingName = ref<string | null>(null);
const dragOverName = ref<string | null>(null);
const saving = ref(false);
const errorMsg = ref("");

const open = computed({
	get: () => props.modelValue,
	set: (v: boolean) => {
		if (!saving.value) emit("update:modelValue", v);
	},
});

watch(
	() => props.modelValue,
	(isOpen) => {
		if (!isOpen) return;
		search.value = "";
		errorMsg.value = "";
		draftInputs.value = {};
		draggingName.value = null;
		dragOverName.value = null;
		orderedRows.value = [...props.designs];
		initialOrderNames.value = props.designs.map((d) => d.name);
	},
	{ immediate: true }
);

const visibleRows = computed(() => {
	const q = search.value.trim().toLowerCase();
	if (!q) return orderedRows.value;
	return orderedRows.value.filter((d) =>
		[d.design_ref, d.design_name, d.location, d.typology].some((v) =>
			(v ?? "").toLowerCase().includes(q)
		)
	);
});

const hasChanges = computed(() => {
	if (orderedRows.value.length !== initialOrderNames.value.length) return false;
	if (orderedRows.value.some((d, i) => d.name !== initialOrderNames.value[i])) return true;
	return Object.entries(draftInputs.value).some(([name, raw]) => {
		const idx = indexOfRow(name);
		const parsed = Math.trunc(Number(raw));
		if (!Number.isFinite(parsed) || parsed < 1) return false;
		const clamped = Math.min(orderedRows.value.length, parsed);
		return clamped !== idx + 1;
	});
});

function indexOfRow(name: string): number {
	return orderedRows.value.findIndex((d) => d.name === name);
}

function visibleIndexOfRow(name: string): number {
	return visibleRows.value.findIndex((d) => d.name === name);
}

function moveToIndex(name: string, targetIndex: number) {
	const from = indexOfRow(name);
	if (from < 0) return;
	const clamped = Math.max(0, Math.min(orderedRows.value.length - 1, targetIndex));
	if (clamped === from) return;
	const next = [...orderedRows.value];
	const [moved] = next.splice(from, 1);
	next.splice(clamped, 0, moved);
	orderedRows.value = next;
	draftInputs.value = {};
}

function moveStep(name: string, delta: -1 | 1) {
	const visIdx = visibleIndexOfRow(name);
	const neighbor = visibleRows.value[visIdx + delta];
	if (!neighbor) return;
	const targetIdx = indexOfRow(neighbor.name);
	if (targetIdx >= 0) moveToIndex(name, targetIdx);
}

function onNumberInput(name: string, ev: Event) {
	const input = ev.target as HTMLInputElement;
	draftInputs.value = { ...draftInputs.value, [name]: input.value };
}

function onNumberChange(name: string, ev: Event) {
	const input = ev.target as HTMLInputElement;
	const parsed = Math.trunc(Number(input.value));
	const nextInputs = { ...draftInputs.value };
	delete nextInputs[name];
	draftInputs.value = nextInputs;
	if (!Number.isFinite(parsed) || parsed < 1) {
		input.value = String(indexOfRow(name) + 1);
		return;
	}
	moveToIndex(name, parsed - 1);
	input.value = String(indexOfRow(name) + 1);
}

function onDragStart(name: string, ev: DragEvent) {
	if (saving.value || (ev.target as HTMLElement | null)?.closest("input, button")) {
		ev.preventDefault();
		return;
	}
	draggingName.value = name;
	if (ev.dataTransfer) {
		ev.dataTransfer.effectAllowed = "move";
		ev.dataTransfer.setData("text/plain", name);
	}
}

function onDragOver(name: string) {
	if (!draggingName.value || draggingName.value === name) return;
	dragOverName.value = name;
}

function onDragLeave(name: string, ev?: DragEvent) {
	const container = ev?.currentTarget as HTMLElement | null;
	const related = ev?.relatedTarget as Node | null;
	if (container && related && container.contains(related)) return;
	if (dragOverName.value === name) dragOverName.value = null;
}

function onDrop(targetName: string) {
	const sourceName = draggingName.value;
	draggingName.value = null;
	dragOverName.value = null;
	if (!sourceName || sourceName === targetName) return;
	const targetIdx = indexOfRow(targetName);
	if (targetIdx >= 0) moveToIndex(sourceName, targetIdx);
}

function onDragEnd() {
	draggingName.value = null;
	dragOverName.value = null;
}

const sortOptions = computed(() => [
	{
		label: "Design Ref (A → Z)",
		onClick: () => {
			draftInputs.value = {};
			orderedRows.value = [...orderedRows.value].sort((a, b) =>
				(a.design_ref || "").localeCompare(b.design_ref || "", undefined, {
					numeric: true,
					sensitivity: "base",
				})
			);
		},
	},
	{
		label: "Design Ref (Z → A)",
		onClick: () => {
			draftInputs.value = {};
			orderedRows.value = [...orderedRows.value].sort((a, b) =>
				(b.design_ref || "").localeCompare(a.design_ref || "", undefined, {
					numeric: true,
					sensitivity: "base",
				})
			);
		},
	},
	{
		label: "Reset to saved order",
		onClick: () => {
			draftInputs.value = {};
			orderedRows.value = [...props.designs];
		},
	},
]);

async function saveOrder() {
	if (saving.value || !hasChanges.value) return;
	for (const [name, raw] of Object.entries(draftInputs.value)) {
		const parsed = Math.trunc(Number(raw));
		if (Number.isFinite(parsed) && parsed >= 1) {
			moveToIndex(name, parsed - 1);
		}
	}
	draftInputs.value = {};
	saving.value = true;
	errorMsg.value = "";
	try {
		const payload = orderedRows.value.map((d, idx) => ({
			name: d.name,
			design_order: idx + 1,
		}));
		await saveDesignOrder(props.project, payload);
		toast.success("Design order updated");
		emit("saved");
		emit("update:modelValue", false);
	} catch (e) {
		errorMsg.value = e instanceof Error ? e.message : "Could not save design order";
	} finally {
		saving.value = false;
	}
}
</script>
