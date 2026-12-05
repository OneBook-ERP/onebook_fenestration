<template>
	<aside
		data-testid="design-summary-drawer"
		role="region"
		aria-label="Design summary"
		class="absolute top-0 right-0 bottom-0 z-40 flex w-[480px] max-w-[94vw] flex-col border-l border-[#cfd4da] bg-white shadow-[-4px_0_16px_rgba(0,0,0,0.12)]"
	>
		<!-- Header -->
		<div class="flex items-center justify-between border-b border-[#e5e7eb] px-4 py-3">
			<span class="text-[15px] font-semibold text-[#1e293b]">Design summary</span>
			<button
				type="button"
				aria-label="Close design summary"
				data-testid="close-design-summary"
				class="flex size-7 items-center justify-center rounded-[4px] text-[#64748b] transition hover:bg-[#f1f5f9] hover:text-[#0f172a]"
				@click="emit('close')"
			>
				✕
			</button>
		</div>

		<!-- Body -->
		<div class="flex-1 overflow-y-auto p-3.5 text-[12px] text-[#1e293b]">
			<!-- 3-Column KPI Grid -->
			<div class="mb-3.5 grid grid-cols-3 gap-2">
				<div class="rounded-[4px] border border-[#dce1e7] bg-[#f7f9fc] px-2.5 py-2">
					<span class="block text-[11px] text-[#64748b]">Area</span>
					<b class="text-[14px] font-semibold text-[#0f172a]"
						>{{ areaM2.toFixed(3) }} m²</b
					>
				</div>
				<div class="rounded-[4px] border border-[#dce1e7] bg-[#f7f9fc] px-2.5 py-2">
					<span class="block text-[11px] text-[#64748b]">Total Weight</span>
					<b class="text-[14px] font-semibold text-[#0f172a]"
						>{{ weightKg.toFixed(2) }} kg</b
					>
				</div>
				<div class="rounded-[4px] border border-[#dce1e7] bg-[#f7f9fc] px-2.5 py-2">
					<span class="block text-[11px] text-[#64748b]">Est. Value</span>
					<b class="text-[14px] font-semibold text-[#0f172a]">{{ estValueText }}</b>
				</div>
			</div>

			<!-- Design Info Banner -->
			<div
				class="mb-3 rounded-[4px] border border-[#e2e8f0] bg-[#f8fafc] px-2.5 py-1.5 text-[11.5px] text-[#334155]"
			>
				<b>{{ designRef || "Untitled" }}</b>
				<span> · {{ seriesVersion || "—" }}</span>
				<span> · {{ frameConfigLabel }}</span>
				<span> · {{ finishName || "Default Finish" }}</span>
			</div>

			<!-- Profile Cut List -->
			<h4 class="mt-2.5 mb-1.5 text-[12.5px] font-semibold text-[#0f172a]">
				Profile Cut List
			</h4>
			<table class="mb-3.5 w-full border-collapse text-[11.5px]">
				<thead>
					<tr class="bg-[#f4f6f9] text-left font-semibold text-[#334155]">
						<th class="border border-[#dce1e7] px-2 py-1">Part</th>
						<th class="border border-[#dce1e7] px-2 py-1">Code</th>
						<th class="border border-[#dce1e7] px-2 py-1">Cut (mm)</th>
						<th class="border border-[#dce1e7] px-2 py-1">Angle</th>
						<th class="border border-[#dce1e7] px-2 py-1">Qty</th>
						<th class="border border-[#dce1e7] px-2 py-1">Wt</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="row in cutRows" :key="row.key">
						<td class="border border-[#dce1e7] px-2 py-1">{{ row.part }}</td>
						<td class="border border-[#dce1e7] px-2 py-1 font-mono">{{ row.code }}</td>
						<td class="border border-[#dce1e7] px-2 py-1 tabular-nums">
							{{ row.cut }}
						</td>
						<td class="border border-[#dce1e7] px-2 py-1 tabular-nums">
							{{ row.angle }}
						</td>
						<td class="border border-[#dce1e7] px-2 py-1 tabular-nums">
							{{ row.qty }}
						</td>
						<td class="border border-[#dce1e7] px-2 py-1 tabular-nums">
							{{ row.wt }}
						</td>
					</tr>
					<tr v-if="!cutRows.length">
						<td
							colspan="6"
							class="border border-[#dce1e7] px-2 py-2 text-center text-[#64748b]"
						>
							No profile cuts computed yet
						</td>
					</tr>
				</tbody>
			</table>

			<!-- Glazing & Auto Bead / Gasket -->
			<h4 class="mt-2.5 mb-1.5 text-[12.5px] font-semibold text-[#0f172a]">
				Glazing &amp; Auto Bead / Gasket
			</h4>
			<table class="mb-3.5 w-full border-collapse text-[11.5px]">
				<thead>
					<tr class="bg-[#f4f6f9] text-left font-semibold text-[#334155]">
						<th class="border border-[#dce1e7] px-2 py-1">Cell</th>
						<th class="border border-[#dce1e7] px-2 py-1">Item</th>
						<th class="border border-[#dce1e7] px-2 py-1">Size (mm)</th>
						<th class="border border-[#dce1e7] px-2 py-1">Auto Bead / Gasket</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="g in glazingRows" :key="g.key">
						<td class="border border-[#dce1e7] px-2 py-1 font-medium">
							{{ g.cell }}
							<div v-if="g.gridLabel" class="text-[10px] text-[#1a6fd4]">
								{{ g.gridLabel }}
							</div>
						</td>
						<td class="border border-[#dce1e7] px-2 py-1">{{ g.item }}</td>
						<td
							class="border border-[#dce1e7] px-2 py-1 whitespace-nowrap tabular-nums"
						>
							{{ g.size }}
						</td>
						<td class="border border-[#dce1e7] px-2 py-1">{{ g.beadGasket }}</td>
					</tr>
					<tr v-if="!glazingRows.length">
						<td
							colspan="4"
							class="border border-[#dce1e7] px-2 py-2 text-center text-[#64748b]"
						>
							No glazing panes
						</td>
					</tr>
				</tbody>
			</table>

			<!-- Hardware & Hinges -->
			<h4 class="mt-2.5 mb-1.5 text-[12.5px] font-semibold text-[#0f172a]">
				Hardware &amp; Hinges
			</h4>
			<table class="w-full border-collapse text-[11.5px]">
				<thead>
					<tr class="bg-[#f4f6f9] text-left font-semibold text-[#334155]">
						<th class="border border-[#dce1e7] px-2 py-1">Code</th>
						<th class="border border-[#dce1e7] px-2 py-1">Item</th>
						<th class="border border-[#dce1e7] px-2 py-1">Qty</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="h in hardwareRows" :key="h.code">
						<td class="border border-[#dce1e7] px-2 py-1 font-mono">{{ h.code }}</td>
						<td class="border border-[#dce1e7] px-2 py-1">{{ h.name }}</td>
						<td
							class="border border-[#dce1e7] px-2 py-1 whitespace-nowrap tabular-nums"
						>
							{{ h.qtyText }}
						</td>
					</tr>
					<tr v-if="!hardwareRows.length">
						<td colspan="3" class="border border-[#dce1e7] px-2 py-2 text-[#64748b]">
							Fixed design — no moving hardware
						</td>
					</tr>
				</tbody>
			</table>
		</div>
	</aside>
</template>

<script setup lang="ts">
import { useList } from "frappe-ui";
import { computed } from "vue";
import type { ComputeResult, Member } from "@/api";
import type { Design, DesignNode } from "@/design/types";

const props = defineProps<{
	design: Design;
	result: ComputeResult | null;
	designRef?: string;
	seriesVersion?: string;
	finishName?: string;
}>();

const emit = defineEmits<{
	close: [];
}>();

const profileMeta = useList<{
	name: string;
	profile_code?: string;
	profile_name?: string;
	kg_per_m?: number;
}>({
	doctype: "Fenestration Profile",
	fields: ["name", "profile_code", "profile_name", "kg_per_m"],
	limit: 500,
});

const glassMeta = useList<{
	name: string;
	glass_name?: string;
	thickness_mm?: number;
}>({
	doctype: "Fenestration Glass",
	fields: ["name", "glass_name", "thickness_mm"],
	limit: 200,
});

const profileByCode = computed(() => {
	const map: Record<string, { name: string; kg_per_m: number }> = {};
	for (const r of profileMeta.data ?? []) {
		const kg = Number(r.kg_per_m || 0);
		if (r.name) map[r.name] = { name: r.profile_name || r.name, kg_per_m: kg };
		if (r.profile_code)
			map[r.profile_code] = { name: r.profile_name || r.profile_code, kg_per_m: kg };
	}
	return map;
});

const glassByCode = computed(() => {
	const map: Record<string, string> = {};
	for (const g of glassMeta.data ?? []) {
		map[g.name] = g.glass_name || g.name;
	}
	return map;
});

const areaM2 = computed(() => Number(props.result?.area_m2 || 0));
const weightKg = computed(() => Number(props.result?.window_kg || 0));
const estValueText = computed(() => {
	const p = props.result?.pricing?.unit_price;
	if (p == null || !Number.isFinite(Number(p))) return "—";
	return `₹ ${Math.round(Number(p)).toLocaleString("en-IN")}`;
});

const frameConfigLabel = computed(() => {
	const cfg = props.design.frameConfig;
	if (cfg === "3-side-open") return "3-Side Open Frame";
	if (cfg === "3-side-threshold") return "3-Side Low Threshold";
	return "4 SideOuterFrame";
});

function formatRoleLabel(role: string): string {
	const map: Record<string, string> = {
		frame: "Frame",
		sash: "Sash",
		mullion: "Mullion",
		transom: "Transom",
		bead: "Bead",
		glass_adaptor: "Adaptor",
		interlock: "Interlock",
		track: "Track",
		threshold: "Threshold",
		door_sash: "Door Sash",
		door_bottom_adaptor: "Bottom Adaptor",
		grill: "Grill",
		louver: "Louver",
	};
	return map[role] || role.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function formatAngles(angles: Member["angles"] | number[]): string {
	let list: unknown = angles;
	if (typeof angles === "string") {
		try {
			list = JSON.parse(angles);
		} catch {
			return angles || "—";
		}
	}
	if (!Array.isArray(list) || !list.length) return "—";
	return list
		.map((x, idx) => {
			const n = Number(x);
			const val = idx === 1 && n === 45 ? 135 : idx === 0 && n === 135 ? 45 : x;
			return `${val}°`;
		})
		.join(" / ");
}

const cutRows = computed(() => {
	const members = props.result?.members ?? [];
	const grouped = new Map<
		string,
		{ part: string; code: string; cutNum: number; cut: string; angle: string; qty: number }
	>();
	for (const m of members) {
		const part = m.position
			? `${formatRoleLabel(m.role)} ${m.panel} (${m.position})`
			: `${formatRoleLabel(m.role)} ${m.panel}`;
		const angle = formatAngles(m.angles);
		const cutNum = Number(m.length || 0);
		const key = `${part}|${m.profile}|${cutNum}|${angle}`;
		const existing = grouped.get(key);
		if (existing) {
			existing.qty += 1;
		} else {
			grouped.set(key, {
				part,
				code: m.profile,
				cutNum,
				cut: Number.isInteger(cutNum) ? String(cutNum) : cutNum.toFixed(1),
				angle,
				qty: 1,
			});
		}
	}
	return Array.from(grouped.entries()).map(([key, g]) => {
		const kgPerM = profileByCode.value[g.code]?.kg_per_m ?? 0;
		const wt = kgPerM > 0 ? ((g.cutNum / 1000) * kgPerM * g.qty).toFixed(2) : "—";
		return {
			key,
			part: g.part,
			code: g.code,
			cut: g.cut,
			angle: g.angle,
			qty: g.qty,
			wt,
		};
	});
});

function findNodeGrill(
	node: DesignNode,
	path: string,
	curPath = "F1"
): { v: number; h: number } | null {
	if (curPath === path && node.type !== "split" && node.grill) {
		return {
			v: Number(node.grill.cols ?? 1),
			h: Number(node.grill.rows ?? 1),
		};
	}
	if (node.type === "split") {
		for (let i = 0; i < node.children.length; i++) {
			const res = findNodeGrill(node.children[i], path, `${curPath}.${i}`);
			if (res) return res;
		}
	}
	return null;
}

const glazingRows = computed(() => {
	const glassList = props.result?.glass ?? [];
	const members = props.result?.members ?? [];
	const bom = props.result?.bom ?? [];
	const gasketItems = Array.from(
		new Set(
			bom
				.filter(
					(b) =>
						(b.group || "").toLowerCase().includes("gasket") ||
						(b.name || "").toLowerCase().includes("gasket")
				)
				.map((b) => (b.item ? `(${b.item}) ${b.name}` : b.name))
		)
	);
	return glassList.map((g, idx) => {
		const cell = g.number ? `G${g.number}` : g.panel;
		const beadMember = members.find(
			(m) =>
				(m.role === "bead" || m.role === "glass_adaptor") &&
				(m.path === g.path || m.panel === g.panel)
		);
		const beadLabel = beadMember?.profile
			? `${beadMember.profile} ${profileByCode.value[beadMember.profile]?.name || ""}`.trim()
			: "Direct";
		const gasketLabel = gasketItems[0] || "Standard Gasket";
		const grill = g.path ? findNodeGrill(props.design.root, g.path) : null;
		return {
			key: `${g.path || cell}-${idx}`,
			cell,
			gridLabel: grill ? `Grid ${grill.v}V×${grill.h}H` : "",
			item: glassByCode.value[g.glass] || g.glass,
			size: `${Math.round(g.width)} × ${Math.round(g.height)}`,
			beadGasket: `${beadLabel} · ${gasketLabel}`,
		};
	});
});

const hardwareRows = computed(() => {
	const bom = props.result?.bom ?? [];
	const grouped = new Map<string, { code: string; name: string; qty: number; uom: string }>();
	for (const b of bom) {
		const grp = (b.group || "").toLowerCase();
		const nm = (b.name || "").toLowerCase();
		if (
			grp.includes("profile") ||
			grp.includes("glass") ||
			grp.includes("gasket") ||
			grp.includes("bead") ||
			nm.includes("gasket") ||
			nm.includes("beading")
		) {
			continue;
		}
		const code = b.item || b.name;
		const existing = grouped.get(code);
		if (existing) {
			existing.qty += Number(b.qty || 0);
		} else {
			grouped.set(code, {
				code,
				name: b.name || b.item,
				qty: Number(b.qty || 0),
				uom: b.uom || "Pcs",
			});
		}
	}
	return Array.from(grouped.values()).map((h) => ({
		...h,
		qtyText: `${Number.isInteger(h.qty) ? h.qty : h.qty.toFixed(2)} ${h.uom}`,
	}));
});
</script>
