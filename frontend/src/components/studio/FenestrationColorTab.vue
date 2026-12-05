<template>
	<div>
		<div
			data-testid="colors-toolbar"
			class="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between"
		>
			<div class="text-sm text-ink-gray-6">
				Showing <strong class="text-ink-gray-9">{{ filtered.length }}</strong> of
				{{ colors.length }} surface finish colors
			</div>

			<div class="flex shrink-0 flex-nowrap items-center justify-end gap-2.5">
				<div class="w-60 shrink-0">
					<FormControl
						v-model="search"
						type="search"
						placeholder="Search color name, code, or hex..."
						aria-label="Search colors"
					/>
				</div>
				<div class="w-40 shrink-0">
					<FormControl
						v-model="typeFilter"
						type="select"
						:options="[
							{ label: 'All finish types', value: 'all' },
							{ label: 'Powder Coat', value: 'Powder Coat' },
							{ label: 'Anodized', value: 'Anodized' },
							{ label: 'Wood', value: 'Wood' },
							{ label: 'Mill', value: 'Mill' },
						]"
					/>
				</div>
				<Button
					variant="solid"
					class="shrink-0 whitespace-nowrap"
					data-testid="new-color-btn"
					route="/series-studio/colors/new"
				>
					New color
				</Button>
			</div>
		</div>

		<div class="overflow-hidden rounded-lg border border-outline-gray-2 bg-surface-white">
			<div
				class="grid grid-cols-[72px_150px_1fr_130px_130px_64px] items-center gap-4 border-b border-outline-gray-2 bg-surface-gray-1 px-4 py-2.5 text-xs font-semibold uppercase tracking-wide text-ink-gray-6"
			>
				<span>Preview</span>
				<span>Color Code</span>
				<span>Color Name</span>
				<span>Color Hex</span>
				<span>Finish Type</span>
				<span class="text-right">Action</span>
			</div>

			<ul class="divide-y divide-outline-gray-1">
				<li
					v-for="c in filtered"
					:key="c.name"
					data-testid="color-row"
					class="grid cursor-pointer grid-cols-[72px_150px_1fr_130px_130px_64px] items-center gap-4 px-4 py-3 text-sm transition-colors hover:bg-surface-gray-1"
					@click="openEdit(c)"
				>
					<div>
						<span
							class="inline-block h-7 w-11 rounded border border-outline-gray-3 shadow-xs"
							:style="{ backgroundColor: normalizeHex(c.color) }"
							:title="normalizeHex(c.color)"
						/>
					</div>
					<span class="truncate font-mono font-semibold text-ink-gray-9">
						{{ c.finish_code || c.name }}
					</span>
					<span class="truncate font-medium text-ink-gray-8">
						{{ c.finish_name }}
					</span>
					<span class="font-mono text-xs uppercase text-ink-gray-7">
						{{ normalizeHex(c.color) }}
					</span>
					<div>
						<Badge :theme="finishBadgeTheme(c.finish_type)" :label="c.finish_type" />
					</div>
					<div class="flex items-center justify-end" @click.stop>
						<Dropdown align="end" :options="colorMenuOptions(c)">
							<template #default>
								<Button
									size="sm"
									variant="ghost"
									icon="lucide-more-vertical"
									:loading="duplicatingCode === c.name"
									:aria-label="`Actions for ${c.finish_name || c.name}`"
									:data-testid="`color-actions-${c.name}`"
									@click.stop
								/>
							</template>
						</Dropdown>
					</div>
				</li>

				<li v-if="!filtered.length" class="px-4 py-8 text-center text-sm text-ink-gray-5">
					No fenestration colors found.
				</li>
			</ul>
		</div>

		<!-- Frappe-style Delete Confirmation Dialog -->
		<Dialog
			v-model="showDelete"
			title="Delete Fenestration Color"
			icon="lucide-trash-2"
			theme="red"
			size="md"
		>
			<div class="space-y-3">
				<p class="text-sm leading-relaxed text-ink-gray-7">
					Are you sure you want to delete
					<strong class="font-semibold text-ink-gray-9">{{
						deletingRow?.finish_name || deletingRow?.name
					}}</strong
					>? This surface finish color will be permanently removed.
				</p>
				<Alert v-if="deleteError" theme="red" :title="deleteError" />
			</div>
			<template #actions>
				<div class="flex w-full items-center justify-end gap-2">
					<Button
						variant="subtle"
						label="Cancel"
						:disabled="deleting"
						@click="showDelete = false"
					/>
					<Button
						variant="solid"
						theme="red"
						label="Delete"
						data-testid="confirm-delete-color-btn"
						:loading="deleting"
						@click="executeDelete"
					/>
				</div>
			</template>
		</Dialog>
	</div>
</template>

<script setup lang="ts">
import { Alert, Badge, Button, Dialog, Dropdown, FormControl, toast } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { deleteProfileFinish, saveProfileFinish, type ProfileFinishRow } from "@/studio/api";
import { nextCopyLabel } from "@/utils/duplicateLabel";

const props = defineProps<{
	colors: ProfileFinishRow[];
	autoOpenNew?: boolean;
}>();

const emit = defineEmits<{
	(e: "reload"): void;
}>();

const router = useRouter();
const search = ref("");
const typeFilter = ref("all");
const duplicatingCode = ref<string | null>(null);

const showDelete = ref(false);
const deletingRow = ref<ProfileFinishRow | null>(null);
const deleting = ref(false);
const deleteError = ref("");

function normalizeHex(raw?: string | null): string {
	const v = String(raw || "").trim();
	if (/^#[0-9a-fA-F]{6}$/.test(v)) return v.toUpperCase();
	if (/^[0-9a-fA-F]{6}$/.test(v)) return `#${v.toUpperCase()}`;
	return "#8A8F98";
}

function finishBadgeTheme(t: string): "gray" | "blue" | "orange" | "green" {
	if (t === "Powder Coat") return "blue";
	if (t === "Anodized") return "green";
	if (t === "Wood") return "orange";
	return "gray";
}

const filtered = computed(() => {
	const q = search.value.trim().toLowerCase();
	return props.colors.filter((c) => {
		if (typeFilter.value !== "all" && c.finish_type !== typeFilter.value) return false;
		if (!q) return true;
		const hay = `${c.finish_code || ""} ${c.finish_name || ""} ${c.color || ""} ${
			c.finish_type || ""
		}`.toLowerCase();
		return hay.includes(q);
	});
});

function openEdit(c: ProfileFinishRow) {
	router.push(`/series-studio/colors/${encodeURIComponent(c.name)}`);
}

function colorMenuOptions(c: ProfileFinishRow) {
	return [
		{
			label: "Edit",
			icon: "lucide-pencil",
			onClick: () => openEdit(c),
		},
		{
			label: "Duplicate",
			icon: "lucide-copy",
			disabled: duplicatingCode.value === c.name,
			onClick: () => duplicateColor(c),
		},
		{
			label: "Delete",
			icon: "lucide-trash-2",
			theme: "red" as const,
			onClick: () => confirmDelete(c),
		},
	];
}

async function duplicateColor(c: ProfileFinishRow) {
	if (duplicatingCode.value) return;
	duplicatingCode.value = c.name;
	try {
		const existingNames = props.colors.map((row) => row.finish_name || row.name);
		const existingCodes = props.colors.map((row) => row.finish_code || row.name);
		const nextName = nextCopyLabel(c.finish_name || c.finish_code || c.name, existingNames);
		const nextCode = nextCopyLabel(c.finish_code || c.name, existingCodes);

		await saveProfileFinish({
			finish_code: nextCode,
			finish_name: nextName,
			finish_type: c.finish_type || "Powder Coat",
			color: normalizeHex(c.color),
			surcharge_pct: Number(c.surcharge_pct ?? 0),
		});
		toast.success(`Duplicated as "${nextName}"`);
		emit("reload");
	} catch (e) {
		toast.error(e instanceof Error ? e.message : "Could not duplicate fenestration color.");
	} finally {
		duplicatingCode.value = null;
	}
}

watch(
	() => props.autoOpenNew,
	(v) => {
		if (v) router.replace("/series-studio/colors/new");
	},
	{ immediate: true }
);

function confirmDelete(c: ProfileFinishRow) {
	deletingRow.value = c;
	deleteError.value = "";
	showDelete.value = true;
}

async function executeDelete() {
	if (!deletingRow.value) return;
	deleting.value = true;
	deleteError.value = "";
	try {
		await deleteProfileFinish(deletingRow.value.name);
		toast.success("Color deleted");
		showDelete.value = false;
		deletingRow.value = null;
		emit("reload");
	} catch (e) {
		deleteError.value = e instanceof Error ? e.message : "Could not delete color.";
	} finally {
		deleting.value = false;
	}
}
</script>
