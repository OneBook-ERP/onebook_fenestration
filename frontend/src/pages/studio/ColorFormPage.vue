<template>
	<div class="mx-auto max-w-5xl p-6">
		<header
			class="mb-6 flex flex-wrap items-center justify-between gap-4 border-b border-outline-gray-2 pb-4"
		>
			<div>
				<nav
					aria-label="Breadcrumb"
					class="mb-1 flex items-center gap-1.5 text-sm text-ink-gray-5"
				>
					<router-link to="/series-studio?tab=colors" class="hover:text-ink-gray-8">
						Series Studio
					</router-link>
					<span aria-hidden="true">/</span>
					<router-link to="/series-studio?tab=colors" class="hover:text-ink-gray-8">
						Fenestration Color
					</router-link>
					<span aria-hidden="true">/</span>
					<span class="font-medium text-ink-gray-8">{{
						isEdit ? form.finish_code : "New Fenestration Color"
					}}</span>
				</nav>
				<div class="flex flex-wrap items-center gap-3">
					<h1 class="text-xl font-semibold text-ink-gray-9">
						{{
							isEdit
								? `${form.finish_code} · ${form.finish_name || "Color"}`
								: form.finish_name || "New Fenestration Color"
						}}
					</h1>
					<Badge :theme="finishBadgeTheme(form.finish_type)" :label="form.finish_type" />
				</div>
			</div>

			<div class="flex items-center gap-2.5">
				<Button
					variant="outline"
					label="Back to Colors"
					route="/series-studio?tab=colors"
				/>
				<Button
					variant="solid"
					:label="isEdit ? 'Save Changes' : 'Create Color'"
					:loading="saving"
					:disabled="!canSave"
					data-testid="save-color-btn"
					@click="save"
				/>
			</div>
		</header>

		<div v-if="loadingDoc" class="py-12 text-center text-sm text-ink-gray-5">
			Loading fenestration color…
		</div>

		<div v-else class="space-y-6">
			<Alert v-if="error" theme="red" :title="error" />

			<section>
				<h2 class="mb-4 text-base font-semibold text-ink-gray-9">Color Details</h2>
				<div class="grid grid-cols-1 gap-8 lg:grid-cols-[1fr_300px]">
					<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
						<FormControl
							v-model="form.finish_name"
							label="Color Name *"
							placeholder="e.g. Charcoal Grey"
						/>
						<FormControl
							v-model="form.finish_code"
							label="Color Code *"
							placeholder="e.g. RAL7016"
							:disabled="isEdit"
						/>
						<FormControl
							v-model="form.finish_type"
							type="select"
							label="Finish Type *"
							:options="[
								{ label: 'Powder Coat', value: 'Powder Coat' },
								{ label: 'Anodized', value: 'Anodized' },
								{ label: 'Wood', value: 'Wood' },
								{ label: 'Mill', value: 'Mill' },
							]"
						/>
						<div class="space-y-1.5">
							<label class="block text-xs font-medium text-ink-gray-7">
								Color Hex *
							</label>
							<div class="flex items-center gap-2">
								<input
									:value="pickerHex"
									type="color"
									aria-label="Color picker"
									class="h-8 w-11 shrink-0 cursor-pointer rounded border border-outline-gray-3 bg-white p-0.5"
									@input="onColorPickerInput"
								/>
								<div class="min-w-0 flex-1">
									<FormControl
										v-model="form.color"
										placeholder="#8A8F98"
										class="font-mono uppercase"
									/>
								</div>
							</div>
						</div>
					</div>

					<!-- Clean Swatch Preview -->
					<div
						data-testid="color-preview-card"
						class="flex flex-col justify-between rounded-xl border border-outline-gray-2 bg-surface-white p-4"
					>
						<div
							class="h-28 w-full rounded-lg border border-black/10 shadow-inner"
							:style="{ backgroundColor: previewHex }"
						/>
						<div class="mt-3 flex items-center justify-between gap-2">
							<div class="min-w-0">
								<div class="truncate text-sm font-semibold text-ink-gray-9">
									{{ form.finish_name.trim() || "Untitled Color" }}
								</div>
								<div class="mt-0.5 font-mono text-xs text-ink-gray-5">
									{{ form.finish_code.trim() || "CODE" }}
								</div>
							</div>
							<span
								class="shrink-0 font-mono text-xs font-medium uppercase text-ink-gray-7"
							>
								{{ previewHex }}
							</span>
						</div>
					</div>
				</div>
			</section>
		</div>
	</div>
</template>

<script setup lang="ts">
import { Alert, Badge, Button, FormControl, toast } from "frappe-ui";
import { computed, onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { getProfileFinishDoc, saveProfileFinish, type ProfileFinishRow } from "@/studio/api";

const props = defineProps<{
	name?: string;
}>();

const router = useRouter();
const isEdit = computed(() => Boolean(props.name));
const loadingDoc = ref(false);
const saving = ref(false);
const error = ref("");

const form = reactive({
	finish_name: "",
	finish_code: "",
	finish_type: "Powder Coat" as ProfileFinishRow["finish_type"],
	color: "#8A8F98",
});

function normalizeHex(raw?: string | null): string {
	const v = String(raw || "").trim();
	if (/^#[0-9a-fA-F]{6}$/.test(v)) return v.toUpperCase();
	if (/^[0-9a-fA-F]{6}$/.test(v)) return `#${v.toUpperCase()}`;
	return "#8A8F98";
}

const previewHex = computed(() => normalizeHex(form.color));
const pickerHex = computed(() => normalizeHex(form.color).toLowerCase());

function onColorPickerInput(e: Event) {
	form.color = (e.target as HTMLInputElement).value.toUpperCase();
}

function finishBadgeTheme(t: string): "gray" | "blue" | "orange" | "green" {
	if (t === "Powder Coat") return "blue";
	if (t === "Anodized") return "green";
	if (t === "Wood") return "orange";
	return "gray";
}

const canSave = computed(() => Boolean(form.finish_name.trim() && form.finish_code.trim()));

onMounted(async () => {
	if (!props.name) return;
	loadingDoc.value = true;
	try {
		const doc = await getProfileFinishDoc(props.name);
		form.finish_code = doc.finish_code || doc.name;
		form.finish_name = doc.finish_name || "";
		form.finish_type = doc.finish_type || "Powder Coat";
		form.color = normalizeHex(doc.color);
	} catch (e) {
		error.value = e instanceof Error ? e.message : "Could not load fenestration color";
	} finally {
		loadingDoc.value = false;
	}
});

async function save() {
	if (!canSave.value) return;
	saving.value = true;
	error.value = "";
	try {
		const saved = await saveProfileFinish(
			{
				finish_code: form.finish_code.trim(),
				finish_name: form.finish_name.trim(),
				finish_type: form.finish_type,
				color: previewHex.value,
			},
			props.name || null
		);
		const savedName = saved?.name || form.finish_code.trim();
		toast.success(isEdit.value ? "Color updated" : "Color created");
		if (!isEdit.value) {
			router.replace(`/series-studio/colors/${encodeURIComponent(savedName)}`);
		}
	} catch (e) {
		error.value = e instanceof Error ? e.message : "Could not save fenestration color";
	} finally {
		saving.value = false;
	}
}
</script>
