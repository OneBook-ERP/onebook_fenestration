<template>
	<Dialog v-model="open" title="Project defaults" size="md">
		<div class="space-y-4">
			<FormControl
				v-model="form.default_finish"
				type="select"
				label="Project Default surface finish"
				:options="finishOptions"
				data-testid="project-default-finish-select"
			>
				<template #item-prefix="{ item }">
					<span
						v-if="item.value"
						data-testid="finish-option-swatch"
						aria-hidden="true"
						class="size-3.5 shrink-0 rounded-sm border border-black/15"
						:style="{ backgroundColor: item.color || '#cbd5e1' }"
					/>
				</template>
			</FormControl>

			<FormControl
				v-model="form.default_glass_supplier"
				type="select"
				label="Project glass supplier"
				:options="supplierOptions"
				data-testid="project-default-supplier-select"
			/>

			<FormControl
				v-model="thicknessModel"
				type="select"
				label="Default Glass Thickness"
				:options="thicknessOptions"
				data-testid="project-default-thickness-select"
			/>

			<FormControl
				v-model="glassModel"
				type="select"
				label="Default glass"
				:disabled="!hasSelectedThickness"
				:options="glassOptions"
				data-testid="project-default-glass-select"
			/>

			<Alert v-if="error" theme="red" :title="error" />
		</div>
		<template #actions>
			<div class="flex w-full items-center justify-end gap-2">
				<Button variant="subtle" label="Cancel" :disabled="saving" @click="open = false" />
				<Button
					variant="solid"
					label="Save"
					:loading="saving"
					data-testid="save-project-defaults-btn"
					@click="save"
				/>
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { Alert, Button, Dialog, FormControl, toast, useList } from "frappe-ui";
import { computed, reactive, ref, watch } from "vue";
import { updateProjectDefaults } from "@/api";

export interface ProjectDefaultsSource {
	name: string;
	default_finish?: string | null;
	default_glass_supplier?: string | null;
	default_glass_thickness?: number | null;
	default_glass?: string | null;
}

interface FinishRow {
	name: string;
	finish_name?: string;
	finish_type?: string;
	color?: string;
}

interface SupplierRow {
	name: string;
	supplier_name?: string;
	supplier_group?: string;
}

interface GlassRow {
	name: string;
	glass_code?: string;
	glass_name?: string;
	thickness_mm?: number;
}

const props = defineProps<{
	modelValue: boolean;
	project: ProjectDefaultsSource | null;
}>();

const emit = defineEmits<{
	"update:modelValue": [value: boolean];
	saved: [project: string];
}>();

const open = computed({
	get: () => props.modelValue,
	set: (v: boolean) => emit("update:modelValue", v),
});

const saving = ref(false);
const error = ref("");
const userEditedThickness = ref(false);
const form = reactive({
	default_finish: "",
	default_glass_supplier: "",
	default_glass_thickness: "",
	default_glass: "",
});

const finishes = useList<FinishRow>({
	doctype: "Profile Finish",
	fields: ["name", "finish_name", "finish_type", "color"],
	orderBy: "finish_name asc",
	limit: 200,
});

const suppliers = useList<SupplierRow>({
	doctype: "Supplier",
	fields: ["name", "supplier_name", "supplier_group"],
	orderBy: "supplier_name asc",
	limit: 200,
});

const glasses = useList<GlassRow>({
	doctype: "Fenestration Glass",
	fields: ["name", "glass_code", "glass_name", "thickness_mm"],
	orderBy: "thickness_mm asc, glass_name asc",
	limit: 300,
});

function formatThicknessKey(val: unknown): string {
	const num = Number(val);
	if (!Number.isFinite(num) || num <= 0) return "";
	return String(Number(num.toFixed(2)));
}

const finishOptions = computed(() => {
	const list = (finishes.data ?? []).map((f) => ({
		label: f.finish_type
			? `${f.finish_name || f.name} (${f.finish_type})`
			: f.finish_name || f.name,
		value: f.name,
		color: f.color || "",
	}));
	if (form.default_finish && !list.some((o) => o.value === form.default_finish)) {
		list.push({ label: form.default_finish, value: form.default_finish, color: "" });
	}
	return [{ label: "None", value: "", color: "" }, ...list];
});

const supplierOptions = computed(() => {
	const rows = [...(suppliers.data ?? [])].sort((a, b) => {
		const ag = a.supplier_group === "Glass" ? 0 : 1;
		const bg = b.supplier_group === "Glass" ? 0 : 1;
		if (ag !== bg) return ag - bg;
		return (a.supplier_name || a.name).localeCompare(b.supplier_name || b.name);
	});
	const list = rows.map((s) => ({
		label:
			s.supplier_group && s.supplier_group !== "All Supplier Groups"
				? `${s.supplier_name || s.name} (${s.supplier_group})`
				: s.supplier_name || s.name,
		value: s.name,
	}));
	if (form.default_glass_supplier && !list.some((o) => o.value === form.default_glass_supplier)) {
		list.push({ label: form.default_glass_supplier, value: form.default_glass_supplier });
	}
	return [{ label: "None", value: "" }, ...list];
});

const hasSelectedThickness = computed(() => {
	const thk = Number(form.default_glass_thickness);
	return Boolean(form.default_glass_thickness) && Number.isFinite(thk) && thk > 0;
});

const preserveLegacyGlass = computed(
	() => !userEditedThickness.value && !hasSelectedThickness.value && Boolean(form.default_glass)
);

const thicknessModel = computed({
	get: () => form.default_glass_thickness,
	set: (val: string | number | null) => onThicknessChange(val),
});

const glassModel = computed({
	get: () => form.default_glass,
	set: (val: string | number | null) => {
		if (!hasSelectedThickness.value) return;
		form.default_glass = val != null ? String(val) : "";
	},
});

const thicknessOptions = computed(() => {
	const nums = new Set<number>();
	for (const g of glasses.data ?? []) {
		const n = Number(g.thickness_mm);
		if (Number.isFinite(n) && n > 0) nums.add(Number(n.toFixed(2)));
	}
	const sorted = [...nums].sort((a, b) => a - b);
	const list = sorted.map((n) => ({ label: `${n} mm`, value: String(n) }));
	if (
		form.default_glass_thickness &&
		!list.some((o) => o.value === form.default_glass_thickness)
	) {
		list.push({
			label: `${form.default_glass_thickness} mm`,
			value: form.default_glass_thickness,
		});
	}
	return [{ label: "Select thickness", value: "" }, ...list];
});

const glassOptions = computed(() => {
	if (!hasSelectedThickness.value) {
		const opts = [{ label: "Select glass thickness first", value: "" }];
		if (preserveLegacyGlass.value) {
			opts.push({ label: form.default_glass, value: form.default_glass });
		}
		return opts;
	}
	const selectedThk = Number(form.default_glass_thickness);
	const rows = (glasses.data ?? []).filter((g) => {
		const gThk = Number(g.thickness_mm);
		return Number.isFinite(gThk) && Math.abs(gThk - selectedThk) <= 0.05;
	});
	const list = rows.map((g) => {
		const title = g.glass_name || g.name;
		const code = g.glass_code || g.name;
		const label = code && code !== title ? `${title} (${code})` : title;
		return { label, value: g.name };
	});
	if (form.default_glass && !list.some((o) => o.value === form.default_glass)) {
		const matched = (glasses.data ?? []).find((g) => g.name === form.default_glass);
		if (!matched || Math.abs(Number(matched.thickness_mm) - selectedThk) <= 0.05) {
			list.push({ label: form.default_glass, value: form.default_glass });
		}
	}
	return [{ label: "Select default glass", value: "" }, ...list];
});

function clearMismatchedGlassForThickness(thkNum: number, glassList: GlassRow[] | null | undefined) {
	if (!form.default_glass || !glassList?.length) return;
	const currentGlass = glassList.find((g) => g.name === form.default_glass);
	if (currentGlass && Math.abs(Number(currentGlass.thickness_mm) - thkNum) > 0.05) {
		form.default_glass = "";
	}
}

function onThicknessChange(val: string | number | null) {
	userEditedThickness.value = true;
	const nextThk = val != null ? String(val) : "";
	form.default_glass_thickness = nextThk;
	const thkNum = Number(nextThk);
	if (!nextThk || !Number.isFinite(thkNum) || thkNum <= 0) {
		form.default_glass = "";
		return;
	}
	clearMismatchedGlassForThickness(thkNum, glasses.data);
}

watch(
	() => [props.modelValue, props.project] as const,
	([isOpen, proj]) => {
		if (!isOpen || !proj) return;
		error.value = "";
		userEditedThickness.value = false;
		form.default_finish = proj.default_finish || "";
		form.default_glass_supplier = proj.default_glass_supplier || "";
		const thkKey = formatThicknessKey(proj.default_glass_thickness);
		form.default_glass_thickness = thkKey;
		form.default_glass = proj.default_glass || "";
		if (form.default_glass && !thkKey) {
			const row = (glasses.data ?? []).find((g) => g.name === form.default_glass);
			if (row) form.default_glass_thickness = formatThicknessKey(row.thickness_mm);
		}
	},
	{ immediate: true }
);

watch(
	() => glasses.data,
	(rows) => {
		if (!props.modelValue || !rows?.length || !form.default_glass) return;
		if (!userEditedThickness.value && !form.default_glass_thickness) {
			const row = rows.find((g) => g.name === form.default_glass);
			if (row) form.default_glass_thickness = formatThicknessKey(row.thickness_mm);
			return;
		}
		if (hasSelectedThickness.value) {
			clearMismatchedGlassForThickness(Number(form.default_glass_thickness), rows);
		}
	}
);

async function save() {
	if (!props.project || saving.value) return;
	saving.value = true;
	error.value = "";
	const keepPendingLegacyGlass = preserveLegacyGlass.value;
	try {
		await updateProjectDefaults({
			project: props.project.name,
			default_finish: form.default_finish || "",
			default_glass_supplier: form.default_glass_supplier || "",
			default_glass_thickness: keepPendingLegacyGlass
				? undefined
				: hasSelectedThickness.value
				? form.default_glass_thickness
				: "",
			default_glass: keepPendingLegacyGlass
				? undefined
				: hasSelectedThickness.value
				? form.default_glass || ""
				: "",
		});
		toast.success("Project defaults updated");
		emit("saved", props.project.name);
		open.value = false;
	} catch (e) {
		error.value = e instanceof Error ? e.message : "Could not save project defaults.";
	} finally {
		saving.value = false;
	}
}
</script>
