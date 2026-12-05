<template>
	<div class="mx-auto max-w-6xl p-6">
		<!-- Page Header -->
		<div class="mb-5 flex flex-wrap items-center justify-between gap-3">
			<div>
				<h1 class="text-xl font-semibold text-gray-900">Projects</h1>
				<p class="mt-0.5 text-[13px] text-gray-500">
					Track fenestration projects, window quantities, and pipeline progression.
				</p>
			</div>
			<Button variant="solid" @click="openNewDialog()">New project</Button>
		</div>

		<!-- KPI Summary Cards -->
		<div class="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
			<div
				v-for="card in statCards"
				:key="card.label"
				data-slot="project-stat-card"
				class="flex items-start justify-between rounded-xl border border-gray-200 bg-white p-4"
			>
				<div class="min-w-0">
					<div class="text-[12px] font-medium text-gray-500">{{ card.label }}</div>
					<div class="mt-1 text-2xl font-semibold tracking-tight text-gray-900 tabular-nums">
						{{ card.value }}
					</div>
					<div class="mt-0.5 text-[11px] text-gray-500">{{ card.sublabel }}</div>
				</div>
				<div
					class="flex size-8 shrink-0 items-center justify-center rounded-lg bg-gray-100 text-gray-600"
				>
					<span :class="[card.icon, 'size-4']" />
				</div>
			</div>
		</div>

		<!-- Stage Filter Pills & Search -->
		<div
			data-testid="projects-toolbar"
			class="mb-3 flex flex-col gap-2.5 xl:flex-row xl:items-center xl:justify-between"
		>
			<div class="flex flex-wrap items-center gap-1.5">
				<button
					v-for="pill in stagePills"
					:key="pill.key"
					type="button"
					class="rounded-lg border px-2.5 py-1 text-[12px] font-medium transition-colors"
					:class="
						stageFilter === pill.key
							? 'border-gray-900 bg-gray-900 text-white'
							: 'border-gray-200 bg-white text-gray-600 hover:bg-gray-50 hover:text-gray-900'
					"
					@click="stageFilter = pill.key"
				>
					{{ pill.label }}
					<span
						class="ml-1 tabular-nums"
						:class="stageFilter === pill.key ? 'text-gray-300' : 'text-gray-400'"
					>
						{{ pill.count }}
					</span>
				</button>
			</div>

			<div class="flex shrink-0 flex-nowrap items-center justify-end gap-2">
				<div class="w-44 shrink-0">
					<FormControl
						v-model="partnerFilter"
						type="select"
						:options="[
							{ label: 'All Customers', value: 'all' },
							{ label: 'Shared with Hilux', value: 'shared' },
							{ label: 'Dealers', value: 'Dealer' },
							{ label: 'Fabrication Partners', value: 'Fabrication Partner' },
							{ label: 'Own Clients', value: 'Own Client' },
						]"
					/>
				</div>
				<div class="w-56 shrink-0">
					<FormControl v-model="search" type="search" placeholder="Search projects" />
				</div>
			</div>
		</div>

		<!-- Projects List Table -->
		<div class="overflow-hidden rounded-xl border border-gray-200 bg-white">
			<div
				class="hidden grid-cols-[minmax(220px,2fr)_105px_85px_105px_135px_110px_64px] items-center gap-3 border-b border-gray-200 bg-gray-50/70 px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-gray-500 md:grid"
			>
				<div>Project</div>
				<div>Stage</div>
				<div>Designs</div>
				<div>Windows</div>
				<div>Progress</div>
				<div class="text-right">Series</div>
				<div class="text-right">Action</div>
			</div>

			<ul
				v-if="!allProjects.length && (overviewLoading || projects.list?.loading)"
				class="divide-y divide-gray-100"
			>
				<li
					v-for="n in 4"
					:key="`skel-${n}`"
					data-testid="project-row-skeleton"
					class="grid grid-cols-1 items-center gap-2 px-4 py-3 md:grid-cols-[minmax(220px,2fr)_105px_85px_105px_135px_110px_84px] md:gap-3"
				>
					<div class="space-y-1.5">
						<div class="h-4 w-40 animate-pulse rounded bg-gray-100" />
						<div class="h-3 w-28 animate-pulse rounded bg-gray-100" />
					</div>
					<div class="h-5 w-16 animate-pulse rounded-md bg-gray-100" />
					<div class="h-4 w-14 animate-pulse rounded bg-gray-100" />
					<div class="h-4 w-16 animate-pulse rounded bg-gray-100" />
					<div class="h-1.5 w-full animate-pulse rounded-full bg-gray-100" />
					<div class="ml-auto h-4 w-16 animate-pulse rounded bg-gray-100" />
					<div class="ml-auto h-6 w-6 animate-pulse rounded bg-gray-100" />
				</li>
			</ul>
			<ul v-else class="divide-y divide-gray-100">
				<li
					v-for="p in filtered"
					:key="p.name"
					class="grid grid-cols-1 items-center gap-2 px-4 py-3 transition-colors hover:bg-gray-50/80 md:grid-cols-[minmax(220px,2fr)_105px_85px_105px_135px_110px_84px] md:gap-3"
				>
					<RouterLink :to="`/projects/${p.name}`" class="contents">
						<!-- Project Title, Customer & ID -->
						<div class="min-w-0">
							<div class="flex flex-wrap items-center gap-1.5">
								<span class="truncate text-[13.5px] font-medium text-gray-900">
									{{ p.project_title || p.name }}
								</span>
								<Badge
									size="sm"
									variant="subtle"
									:theme="partnerBadgeTheme(p.fen_partner_type)"
									:label="p.fen_partner_type || 'Dealer'"
								/>
								<Badge
									v-if="p.fen_shared_with_hilux"
									size="sm"
									variant="subtle"
									theme="green"
									:label="p.fen_manufacturing_status || 'Shared with Hilux'"
								/>
							</div>
							<div class="mt-0.5 flex items-center gap-2 text-[12px] text-gray-500">
								<span class="truncate">{{
									p.customer || p.crm_deal_title || p.crm_deal || "No deal"
								}}</span>
								<span class="text-gray-300">·</span>
								<span class="shrink-0 font-mono text-[11px] text-gray-400">{{
									p.name
								}}</span>
							</div>
						</div>

						<!-- Stage Badge -->
						<div>
							<span
								v-if="overviewLoading && !overview"
								class="inline-block h-5 w-16 animate-pulse rounded-md bg-gray-100"
								aria-hidden="true"
							/>
							<span
								v-else
								class="inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-medium"
								:class="stageBadgeClass(p.stage)"
							>
								{{ p.stage }}
							</span>
						</div>

						<!-- Designs Count -->
						<div class="text-[12.5px] text-gray-700 tabular-nums">
							<template v-if="overviewLoading && !overview">—</template>
							<template v-else>
								{{ p.design_count }}
								{{ p.design_count === 1 ? "design" : "designs" }}
							</template>
						</div>

						<!-- Window Quantity & Area -->
						<div class="tabular-nums">
							<div class="text-[12.5px] font-medium text-gray-800">
								<template v-if="overviewLoading && !overview">—</template>
								<template v-else>
									{{ p.window_qty }}
									{{ p.window_qty === 1 ? "window" : "windows" }}
								</template>
							</div>
							<div v-if="p.total_area_sqft > 0" class="text-[11px] text-gray-400">
								{{ p.total_area_sqft }} sq.ft
							</div>
						</div>

						<!-- 4-Step Progression Bar -->
						<div
							class="flex items-center gap-1"
							:title="overviewLoading && !overview ? 'Loading' : `Stage: ${p.stage}`"
						>
							<span
								v-for="(step, idx) in progressSteps"
								:key="step"
								class="h-1.5 flex-1 rounded-full transition-colors"
								:class="
									!(overviewLoading && !overview) && idx < stageStepIndex(p.stage)
										? stageBarClass(p.stage)
										: 'bg-gray-200'
								"
							/>
						</div>

						<!-- Series Version -->
						<div
							class="flex items-center justify-end gap-1.5 text-[12px] text-gray-500"
						>
							<span class="truncate">{{ p.default_series_version || "—" }}</span>
						</div>
					</RouterLink>

					<div class="flex items-center justify-end" @click.stop>
						<Dropdown align="end" :options="projectMenuOptions(p)">
							<template #default>
								<Button
									size="sm"
									variant="ghost"
									icon="lucide-more-vertical"
									:loading="duplicatingProject === p.name"
									:aria-label="`Actions for ${p.project_title || p.name}`"
									:data-testid="`project-actions-${p.name}`"
									@click.stop
								/>
							</template>
						</Dropdown>
					</div>
				</li>
				<li v-if="!filtered.length" class="px-4 py-8 text-center text-sm text-gray-500">
					No projects found.
				</li>
			</ul>
		</div>

		<!-- New Project Dialog -->
		<Dialog v-model="showNew" title="New project">
			<div class="space-y-3">
				<FormControl v-model="form.project_title" label="Title *" />
				<Combobox
					v-model="form.crm_deal"
					label="Deal *"
					placeholder="Select a CRM deal"
					:options="dealOptions"
					@update:model-value="userEditedDeal = true"
				/>
				<div class="space-y-1.5">
					<label class="block text-xs text-ink-gray-5">Customer</label>
					<div
						data-testid="new-customer-field"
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
							:href="`/app/customer/${encodeURIComponent(form.customer)}`"
							target="_blank"
							rel="noopener noreferrer"
							data-testid="new-customer-erp-link"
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
					@update:model-value="userEditedPartner = true"
				/>
				<FormControl
					v-model="form.default_series_version"
					type="select"
					label="Default series version *"
					:options="versionOptions"
				/>
				<FormControl
					v-model="form.site_address"
					type="textarea"
					label="Site address (optional)"
					placeholder="Delivery or installation site address"
					@update:model-value="userEditedAddress = true"
				/>
				<Alert v-if="error" theme="red" :title="error" />
			</div>
			<template #actions>
				<div class="flex w-full items-center justify-end gap-2">
					<Button variant="subtle" label="Cancel" @click="closeNewDialog" />
					<Button
						variant="solid"
						:loading="saving"
						:disabled="!canCreate"
						@click="create"
						>Create project</Button
					>
				</div>
			</template>
		</Dialog>

		<EditProjectDialog
			v-if="showEditProject"
			v-model="showEditProject"
			:project="editingProject"
			@saved="refreshProjects"
		/>

		<!-- Delete Project Dialog -->
		<Dialog
			v-model="showDeleteProject"
			title="Delete Project"
			icon="lucide-trash-2"
			theme="red"
			size="md"
		>
			<div class="space-y-3">
				<p class="text-sm leading-relaxed text-ink-gray-7">
					Are you sure you want to delete
					<strong class="font-semibold text-ink-gray-9">{{
						deletingProject?.project_title || deletingProject?.name
					}}</strong
					>? This will permanently remove the project and all of its unquoted window
					designs.
				</p>
				<Alert v-if="deleteError" theme="red" :title="deleteError" />
			</div>
			<template #actions>
				<div class="flex w-full items-center justify-end gap-2">
					<Button
						variant="subtle"
						label="Cancel"
						:disabled="deletingProjectLoading"
						@click="showDeleteProject = false"
					/>
					<Button
						variant="solid"
						theme="red"
						label="Delete"
						data-testid="confirm-delete-project-btn"
						:loading="deletingProjectLoading"
						@click="executeDeleteProject"
					/>
				</div>
			</template>
		</Dialog>
	</div>
</template>

<script setup lang="ts">
import {
	Alert,
	Badge,
	Button,
	Combobox,
	Dialog,
	Dropdown,
	FormControl,
	toast,
	useList,
} from "frappe-ui";
import { computed, onMounted, reactive, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import {
	createProject,
	deleteProject,
	duplicateProject,
	getDealProjectPrefill,
	getProjectOverview,
	type PartnerType,
	type ProjectOverview,
	type ProjectOverviewRow,
	type ProjectStage,
} from "@/api";
import EditProjectDialog, { type EditableProject } from "@/components/EditProjectDialog.vue";

interface ProjectRow {
	name: string;
	project_title: string;
	crm_deal?: string | null;
	customer: string;
	default_series_version?: string | null;
	modified: string;
}

interface CrmDealRow {
	name: string;
	organization?: string | null;
	lead_name?: string | null;
	status?: string | null;
	fen_partner_type?: PartnerType | null;
	modified?: string;
}

const STAGES: ProjectStage[] = ["Draft", "Designing", "Quotation", "Order", "Production"];
const progressSteps = ["Designing", "Quotation", "Order", "Production"];

const router = useRouter();
const route = useRoute();
const search = ref("");
const stageFilter = ref<"all" | ProjectStage>("all");
const partnerFilter = ref<"all" | "shared" | PartnerType>("all");
const showNew = ref(false);
const showEditProject = ref(false);
const editingProject = ref<EditableProject | null>(null);
const duplicatingProject = ref<string | null>(null);
const showDeleteProject = ref(false);
const deletingProject = ref<ProjectOverviewRow | null>(null);
const deletingProjectLoading = ref(false);
const deleteError = ref("");
const saving = ref(false);
const creatingProject = ref(false);
const error = ref("");
const prefillingDeal = ref(false);
const userEditedDeal = ref(false);
const userEditedPartner = ref(false);
const userEditedAddress = ref(false);
const hadPrefilledAddress = ref(false);
let prefillSeq = 0;
const form = reactive({
	project_title: "",
	crm_deal: null as string | null,
	customer: "",
	default_series_version: "",
	fen_partner_type: "Dealer" as PartnerType,
	site_address: "",
});

const overview = ref<ProjectOverview | null>(null);
const overviewLoading = ref(true);

const projects = useList<ProjectRow>({
	doctype: "Fenestration Project",
	fields: [
		"name",
		"project_title",
		"crm_deal",
		"customer",
		"default_series_version",
		"modified",
	],
	orderBy: "modified desc",
	limit: 100,
});
const deals = useList<CrmDealRow>({
	doctype: "CRM Deal",
	fields: ["name", "organization", "lead_name", "status", "fen_partner_type", "modified"],
	orderBy: "modified desc",
	limit: 500,
});
watch(
	() => form.crm_deal,
	(dealName) => {
		if (!dealName) {
			form.customer = "";
			return;
		}
		if (prefillingDeal.value) return;
		const found = (deals.data ?? []).find((d) => d.name === dealName);
		if (!found) return;
		if (!form.project_title.trim()) {
			form.project_title = found.organization || found.lead_name || found.name;
		}
		if (found.fen_partner_type && !userEditedPartner.value) {
			form.fen_partner_type = found.fen_partner_type;
		}
		if (typeof getDealProjectPrefill === "function") {
			const seq = prefillSeq;
			void Promise.resolve(getDealProjectPrefill(dealName))
				.then((prefill) => {
					if (prefill && seq === prefillSeq && form.crm_deal === dealName) {
						form.customer = prefill.customer || "";
					}
				})
				.catch(() => {});
		}
	}
);
const versions = useList<{ name: string; series: string; creation: string }>({
	doctype: "Series Version",
	fields: ["name", "series", "creation"],
	filters: { docstatus: 1 },
	limit: 100,
});

async function loadOverview() {
	overviewLoading.value = true;
	try {
		if (typeof getProjectOverview === "function") {
			overview.value = await getProjectOverview();
		}
	} catch {
		// Fall back to basic useList data if overview endpoint is unavailable
	} finally {
		overviewLoading.value = false;
	}
}

onMounted(() => {
	void loadOverview();
});

async function openNewDialog(crmDeal?: string) {
	const seq = ++prefillSeq;
	error.value = "";
	form.project_title = "";
	form.crm_deal = crmDeal || null;
	form.customer = "";
	form.fen_partner_type = crmDeal ? "Own Client" : "Dealer";
	form.site_address = "";
	userEditedDeal.value = false;
	userEditedPartner.value = false;
	userEditedAddress.value = false;
	hadPrefilledAddress.value = false;
	if (!form.default_series_version && versionOptions.value.length) {
		form.default_series_version = versionOptions.value[0].value;
	}
	showNew.value = true;

	if (crmDeal && typeof getDealProjectPrefill === "function") {
		prefillingDeal.value = true;
		try {
			const prefill = await getDealProjectPrefill(crmDeal);
			if (prefill && seq === prefillSeq && showNew.value) {
				if (!userEditedDeal.value && prefill.crm_deal) {
					form.crm_deal = prefill.crm_deal;
				}
				if (!form.project_title.trim()) {
					form.project_title = prefill.project_title || "";
				}
				if (!userEditedAddress.value && !form.site_address.trim()) {
					form.site_address = prefill.site_address || "";
					hadPrefilledAddress.value = !!prefill.site_address;
				}
				if (!userEditedPartner.value) {
					form.fen_partner_type = prefill.fen_partner_type || "Own Client";
				}
				form.customer = prefill.customer || "";
			}
		} catch (e) {
			if (seq === prefillSeq) {
				error.value = e instanceof Error ? e.message : "Could not load CRM deal details.";
			}
		} finally {
			if (seq === prefillSeq) {
				prefillingDeal.value = false;
			}
		}
	}
}

function closeNewDialog() {
	showNew.value = false;
	if (route.query.new || route.query.crm_deal) {
		router.replace({ path: "/projects" });
	}
}

function openEditProject(p: EditableProject) {
	editingProject.value = p;
	showEditProject.value = true;
}

function projectMenuOptions(p: ProjectOverviewRow) {
	return [
		{
			label: "Edit",
			icon: "lucide-pencil",
			onClick: () => openEditProject(p),
		},
		{
			label: "Duplicate",
			icon: "lucide-copy",
			disabled: duplicatingProject.value === p.name,
			onClick: () => duplicateRow(p),
		},
		{
			label: "Delete",
			icon: "lucide-trash-2",
			theme: "red" as const,
			onClick: () => confirmDeleteProject(p),
		},
	];
}

async function duplicateRow(p: ProjectOverviewRow) {
	if (duplicatingProject.value) return;
	duplicatingProject.value = p.name;
	try {
		const res = await duplicateProject(p.name);
		toast.success(`Duplicated as "${res.project_title}"`);
		await refreshProjects();
	} catch (e) {
		toast.error(e instanceof Error ? e.message : "Could not duplicate the project.");
	} finally {
		duplicatingProject.value = null;
	}
}

function confirmDeleteProject(p: ProjectOverviewRow) {
	deletingProject.value = p;
	deleteError.value = "";
	showDeleteProject.value = true;
}

async function executeDeleteProject() {
	if (!deletingProject.value) return;
	deletingProjectLoading.value = true;
	deleteError.value = "";
	try {
		const title = deletingProject.value.project_title || deletingProject.value.name;
		await deleteProject(deletingProject.value.name);
		showDeleteProject.value = false;
		deletingProject.value = null;
		toast.success(`Deleted "${title}"`);
		await refreshProjects();
	} catch (e) {
		deleteError.value = e instanceof Error ? e.message : "Could not delete the project.";
	} finally {
		deletingProjectLoading.value = false;
	}
}

async function refreshProjects() {
	projects.reload();
	await loadOverview();
}

const allProjects = computed<ProjectOverviewRow[]>(() => {
	if (overview.value?.projects) return overview.value.projects;
	return (projects.data ?? []).map((p) => ({
		...p,
		design_count: 0,
		window_qty: 0,
		total_area_sqft: 0,
		stage: "Draft" as ProjectStage,
	}));
});

const stats = computed(() => {
	if (overview.value?.stats) return overview.value.stats;
	if (overviewLoading.value) {
		return {
			total_projects: "—",
			total_designs: "—",
			total_windows: "—",
			quoted_or_ordered: "—",
			in_production: "—",
		};
	}
	return {
		total_projects: allProjects.value.length,
		total_designs: 0,
		total_windows: 0,
		quoted_or_ordered: 0,
		in_production: 0,
	};
});

const statCards = computed(() => [
	{
		label: "Total Projects",
		value: stats.value.total_projects,
		sublabel:
			overviewLoading.value && !overview.value
				? "\u00A0"
				: `${allProjects.value.filter((p) => p.stage === "Designing").length} in design`,
		icon: "lucide-folder-kanban",
	},
	{
		label: "Total Designs",
		value: stats.value.total_designs,
		sublabel: "Active window elevations",
		icon: "lucide-panels-top-left",
	},
	{
		label: "Total Windows",
		value: stats.value.total_windows,
		sublabel: "Total unit quantity",
		icon: "lucide-layout-grid",
	},
	{
		label: "Quoted & Orders",
		value: stats.value.quoted_or_ordered,
		sublabel:
			overviewLoading.value && !overview.value
				? "\u00A0"
				: `${stats.value.in_production} in production`,
		icon: "lucide-file-check",
	},
]);

const stagePills = computed(() => {
	const loadingStats = overviewLoading.value && !overview.value;
	return [
		{
			key: "all" as const,
			label: "All",
			count: loadingStats ? "—" : allProjects.value.length,
		},
		...STAGES.map((stage) => ({
			key: stage,
			label: stage,
			count: loadingStats
				? "—"
				: allProjects.value.filter((p) => p.stage === stage).length,
		})),
	];
});

const filtered = computed(() => {
	const q = search.value.trim().toLowerCase();
	return allProjects.value.filter((p) => {
		if (stageFilter.value !== "all" && p.stage !== stageFilter.value) return false;
		if (partnerFilter.value === "shared" && !p.fen_shared_with_hilux) return false;
		if (
			(partnerFilter.value === "Dealer" ||
				partnerFilter.value === "Fabrication Partner" ||
				partnerFilter.value === "Own Client") &&
			(p.fen_partner_type || "Dealer") !== partnerFilter.value
		) {
			return false;
		}
		if (!q) return true;
		return [
			p.name,
			p.project_title,
			p.crm_deal,
			p.crm_deal_title,
			p.customer,
			p.stage,
			p.fen_partner_type,
			p.fen_manufacturing_status,
		].some((v) => (v ?? "").toLowerCase().includes(q));
	});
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
const versionOptions = computed(() => {
	const newestFirst = [...(versions.data ?? [])].sort((a, b) =>
		b.creation.localeCompare(a.creation)
	);
	const latest = new Set<string>();
	return newestFirst.map((v) => {
		const isLatest = !latest.has(v.series);
		latest.add(v.series);
		return { label: isLatest ? `${v.name} (latest)` : v.name, value: v.name };
	});
});
const canCreate = computed(
	() => !!form.project_title.trim() && !!form.crm_deal && !!form.default_series_version
);

watch(versionOptions, (opts) => {
	if (showNew.value && !form.default_series_version && opts.length) {
		form.default_series_version = opts[0].value;
	}
});

watch(showNew, (isOpen) => {
	if (!isOpen) {
		prefillSeq++;
		if (!creatingProject.value && (route.query.new || route.query.crm_deal)) {
			router.replace({ path: "/projects" });
		}
	}
});

watch(
	() => [route.query.new, route.query.crm_deal] as const,
	([isNew, dealParam]) => {
		if (isNew === "1" || dealParam) {
			const dealId =
				typeof dealParam === "string" && dealParam.trim() ? dealParam.trim() : undefined;
			void openNewDialog(dealId);
		}
	},
	{ immediate: true }
);

function partnerBadgeTheme(partnerType?: PartnerType): "gray" | "blue" | "violet" {
	if (partnerType === "Fabrication Partner") return "blue";
	if (partnerType === "Own Client") return "violet";
	return "gray";
}

function stageStepIndex(stage: ProjectStage): number {
	const idx = progressSteps.indexOf(stage);
	return idx === -1 ? 0 : idx + 1;
}

function stageBadgeClass(stage: ProjectStage): string {
	switch (stage) {
		case "Designing":
			return "bg-blue-50 text-blue-700";
		case "Quotation":
			return "bg-amber-50 text-amber-700";
		case "Order":
			return "bg-indigo-50 text-indigo-700";
		case "Production":
			return "bg-emerald-50 text-emerald-700";
		default:
			return "bg-gray-100 text-gray-600";
	}
}

function stageBarClass(stage: ProjectStage): string {
	switch (stage) {
		case "Designing":
			return "bg-blue-500";
		case "Quotation":
			return "bg-amber-500";
		case "Order":
			return "bg-indigo-500";
		case "Production":
			return "bg-emerald-500";
		default:
			return "bg-gray-300";
	}
}

async function create() {
	if (!canCreate.value || !form.crm_deal) return;
	saving.value = true;
	creatingProject.value = true;
	error.value = "";
	const trimmedAddress = form.site_address.trim();
	const siteAddressPayload = trimmedAddress
		? trimmedAddress
		: userEditedAddress.value || hadPrefilledAddress.value
		? ""
		: undefined;
	try {
		const name = await createProject({
			project_title: form.project_title.trim(),
			crm_deal: form.crm_deal,
			default_series_version: form.default_series_version,
			fen_partner_type: form.fen_partner_type,
			site_address: siteAddressPayload,
		});
		showNew.value = false;
		await router.push(`/projects/${name}`);
	} catch (e) {
		error.value = e instanceof Error ? e.message : "Could not create the project.";
	} finally {
		creatingProject.value = false;
		saving.value = false;
	}
}
</script>
