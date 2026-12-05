<template>
	<Dialog v-model="open" title="Edit project details">
		<div class="space-y-3">
			<FormControl v-model="form.project_title" label="Title" />
			<Combobox
				v-model="form.crm_deal"
				:label="project?.crm_deal ? 'Deal *' : 'Deal'"
				placeholder="Select a CRM deal"
				:options="dealOptions"
			/>
			<div class="space-y-1.5">
				<label class="block text-xs text-ink-gray-5">Customer</label>
				<div
					data-testid="edit-customer-field"
					class="flex h-8 w-full items-center justify-between gap-2 rounded-lg border border-outline-gray-2 bg-surface-gray-1 px-2.5 text-[13px]"
				>
					<span
						class="truncate"
						:class="form.customer ? 'font-medium text-ink-gray-9' : 'text-ink-gray-4'"
					>
						{{ form.customer || "Auto-filled when Deal is Won" }}
					</span>
					<a
						v-if="form.customer"
						:href="customerDeskUrl"
						target="_blank"
						rel="noopener noreferrer"
						data-testid="customer-erp-link"
						title="Open Customer details in ERPNext"
						aria-label="Open Customer details in ERPNext"
						class="flex size-5 shrink-0 items-center justify-center rounded text-ink-gray-6 transition hover:bg-surface-gray-2 hover:text-ink-gray-9"
					>
						<span class="lucide-arrow-up-right size-3.5" aria-hidden="true" />
					</a>
				</div>
			</div>
			<FormControl
				v-model="form.fen_partner_type"
				type="select"
				label="Customer Type"
				:options="[
					{ label: 'Dealer', value: 'Dealer' },
					{ label: 'Fabrication Partner', value: 'Fabrication Partner' },
					{ label: 'Own Client', value: 'Own Client' },
				]"
			/>
			<FormControl
				v-model="form.site_address"
				type="textarea"
				label="Site address (optional)"
				placeholder="Project delivery or installation site address"
			/>
			<FormControl
				v-model="form.transport_charges"
				type="number"
				label="Transport charges (₹)"
			/>
			<FormControl
				v-model="form.terms"
				type="textarea"
				label="Terms & conditions (optional)"
				placeholder="Optional commercial terms for quotations"
			/>
			<Alert v-if="error" theme="red" :title="error" />
		</div>
		<template #actions>
			<div class="flex w-full items-center justify-end gap-2">
				<Button variant="subtle" label="Cancel" @click="open = false" />
				<Button
					variant="solid"
					:loading="saving"
					:disabled="!canSave"
					data-testid="save-project-btn"
					@click="save"
				>
					Save changes
				</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { Alert, Button, Combobox, Dialog, FormControl, toast, useList } from "frappe-ui";
import { computed, reactive, ref, watch } from "vue";
import { getDealProjectPrefill, updateProject, type PartnerType } from "@/api";

export interface EditableProject {
	name: string;
	project_title?: string | null;
	crm_deal?: string | null;
	customer?: string | null;
	default_series_version?: string | null;
	site_address?: string | null;
	transport_charges?: number | null;
	terms?: string | null;
	fen_partner_type?: PartnerType | null;
}

const props = defineProps<{
	modelValue: boolean;
	project: EditableProject | null;
}>();

const emit = defineEmits<{
	"update:modelValue": [value: boolean];
	saved: [name: string];
}>();

const open = computed({
	get: () => props.modelValue,
	set: (v: boolean) => emit("update:modelValue", v),
});

const saving = ref(false);
const error = ref("");
let dealLookupSeq = 0;
let initializing = false;
const form = reactive({
	project_title: "",
	crm_deal: null as string | null,
	customer: null as string | null,
	fen_partner_type: "Dealer" as PartnerType,
	site_address: "",
	transport_charges: "0",
	terms: "",
});

const deals = useList<{
	name: string;
	organization?: string;
	lead_name?: string;
	status?: string;
}>({
	doctype: "CRM Deal",
	fields: ["name", "organization", "lead_name", "status"],
	orderBy: "modified desc",
	limit: 500,
});

const dealOptions = computed(() =>
	(deals.data ?? []).map((d) => {
		const title = d.organization || d.lead_name || d.name;
		const details = [d.name, d.status].filter(Boolean).join(" · ");
		return {
			label: title && title !== d.name ? `${title} (${details})` : details || d.name,
			value: d.name,
		};
	})
);

const customerDeskUrl = computed(() =>
	form.customer ? `/app/customer/${encodeURIComponent(form.customer)}` : ""
);

async function syncCustomerFromDeal(dealName: string | null) {
	const seq = ++dealLookupSeq;
	if (!dealName) {
		form.customer = null;
		return;
	}
	if (typeof getDealProjectPrefill !== "function") return;
	try {
		const prefill = await getDealProjectPrefill(dealName);
		if (seq !== dealLookupSeq) return;
		form.customer = prefill?.customer?.trim() || null;
	} catch {
		// Leave existing display unchanged if prefill lookup fails
	}
}

watch(
	() => [props.modelValue, props.project] as const,
	([isOpen, proj]) => {
		if (!isOpen || !proj) return;
		initializing = true;
		error.value = "";
		form.project_title = proj.project_title || "";
		form.crm_deal = proj.crm_deal || null;
		form.customer = proj.customer || null;
		form.fen_partner_type = (proj.fen_partner_type as PartnerType) || "Dealer";
		form.site_address = proj.site_address || "";
		form.transport_charges = String(proj.transport_charges ?? 0);
		form.terms = proj.terms || "";
		initializing = false;
		if (form.crm_deal && !form.customer) {
			void syncCustomerFromDeal(form.crm_deal);
		}
	},
	{ immediate: true }
);

watch(
	() => form.crm_deal,
	(dealName, prevDeal) => {
		if (initializing || !props.modelValue || dealName === prevDeal) return;
		void syncCustomerFromDeal(dealName);
	}
);

const canSave = computed(
	() => !!form.project_title.trim() && (!props.project?.crm_deal || !!form.crm_deal)
);

async function save() {
	if (!props.project || !canSave.value) return;
	saving.value = true;
	error.value = "";
	try {
		await updateProject({
			project: props.project.name,
			project_title: form.project_title.trim(),
			crm_deal: form.crm_deal || (props.project.crm_deal ? "" : undefined),
			fen_partner_type: form.fen_partner_type,
			site_address: form.site_address.trim(),
			transport_charges: Number(form.transport_charges) || 0,
			terms: form.terms.trim(),
		});
		toast.success("Project details updated");
		emit("saved", props.project.name);
		open.value = false;
	} catch (e) {
		error.value = e instanceof Error ? e.message : "Could not update project details.";
	} finally {
		saving.value = false;
	}
}
</script>
