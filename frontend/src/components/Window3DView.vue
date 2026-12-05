<template>
	<div
		ref="stageEl"
		class="relative z-0 h-full w-full overflow-hidden bg-[#f8fafc] select-none"
		data-testid="window-3d-view"
		@click="onStageClick"
		@dragenter.prevent="onDragOver"
		@dragover="onDragOver"
		@dragleave="onDragLeave"
		@drop="onDrop"
	>
		<canvas
			v-show="webGLSupported"
			ref="canvasEl"
			class="h-full w-full block cursor-grab active:cursor-grabbing outline-none window3d-canvas-reveal"
			:class="
				sceneReady
					? 'is-ready'
					: hasCompletedInitialOutlinesRef
					? 'is-loading'
					: 'is-initial-loading'
			"
		/>

		<canvas
			v-if="webGLSupported"
			ref="hudCanvasEl"
			data-testid="window-3d-hud"
			class="window3d-hud-canvas pointer-events-none absolute inset-0 z-[5] block h-full w-full"
			:class="sceneReady ? 'is-ready' : 'is-loading'"
		/>

		<!-- Gradual blur + centered Uiverse loader while 3D preview is calculating -->
		<div
			v-if="webGLSupported"
			data-testid="window-3d-loader"
			class="window3d-loader-overlay absolute inset-0 z-10 flex items-center justify-center"
			:class="sceneReady ? 'is-ready' : 'is-loading'"
			:aria-busy="!sceneReady"
		>
			<StarfishLoader />
		</div>

		<div
			v-if="dragOverEmpty"
			class="pointer-events-none absolute inset-3 z-20 rounded-lg border-2 border-dashed border-[#1a6fd4]/55 bg-[#1a6fd4]/[0.03]"
		/>

		<!-- Drag-and-drop cell / empty-space target badge when dropping palette items onto 3D model -->
		<div
			v-if="dragOverEmpty || dragOverCell"
			data-testid="window-3d-drop-badge"
			class="pointer-events-none absolute top-4 left-1/2 z-30 -translate-x-1/2 rounded-full border border-[#1a6fd4]/40 bg-[#e6effb]/95 px-3.5 py-1 text-xs font-semibold text-[#1a6fd4] shadow-sm backdrop-blur-sm"
		>
			{{
				dragOverEmpty
					? "Drop in empty space to replace design"
					: `Drop onto cell ${dragOverCellLabel}`
			}}
		</div>

		<div
			v-if="!webGLSupported"
			class="flex h-full w-full flex-col items-center justify-center p-8 text-center text-gray-500"
		>
			<p class="font-medium text-sm">WebGL 3D preview</p>
			<p class="mt-1 text-xs text-gray-400">
				Hardware acceleration is not available in this environment.
			</p>
		</div>
	</div>
</template>

<script setup lang="ts">
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { toCreasedNormals } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { computed, onBeforeUnmount, onMounted, onUnmounted, ref, watch } from "vue";
import {
	createCutGlassGeometry,
	createGlassMaterialPair,
	createSteelMaterialPair,
} from "./glass3D";
import { createArchitecturalHandle, measureClosingStilePlacement } from "./handle3D";
import { pickWindowHit } from "./grillPicking";
import { grillMembers } from "@/design/grill";
import { exhaustCut, steelThickness, type ExhaustCut } from "@/design/exhaustCut";
import { fitGlassInDomain, glassDomainFromPiece } from "@/design/glassDomain";
import { createLouverGroup } from "./louver3D";
import { seatAtDepth, splitAtSeatDepths, type ButtSeat } from "./buttJoint";
import StarfishLoader from "./StarfishLoader.vue";
import { createSectionAO, type SectionAO } from "./profileAO";
import {
	createV2Materials,
	disposeV2Textures,
	finishVertexTint,
	identifyFinish,
} from "./materialsV2";
import {
	crossSection,
	windowAssembly,
	type CrossSection,
	type SectionOutline,
	type WindowAssembly,
} from "@/api";
import { layoutGeom } from "@/design/geometry";
import {
	canonicalTransformForPiece,
	defaultTransformForPiece,
	parseSvgRings,
	classifySectionPieceInstances,
} from "@/design/sectionPuzzle";
import type { Design, SashNode, SectionPieceTransform } from "@/design/types";
import type { SectionPiece } from "@/api";
import { useDesignerStore } from "@/stores/designer";
import {
	computeOuterDimOffset,
	extractRootSplit,
	Window3dHudOverlay,
	type HudBarEntry,
	type HudCellEntry,
	type Window3dHudModel,
} from "./window3dHud";

const props = withDefaults(
	defineProps<{
		design: Design;
		selectedPath?: string | null;
		side?: "inside" | "outside";
		sashesOpen?: boolean;
		finishColor?: string;
		outsideFinishColor?: string;
		finishName?: string;
	}>(),
	{
		selectedPath: null,
		side: "inside",
		sashesOpen: false,
		finishColor: "#8A8F98",
		outsideFinishColor: "",
		finishName: "Grey",
	}
);

const emit = defineEmits<{
	select: [path: string];
	"update:side": [side: "inside" | "outside"];
	"drop-tool": [
		payload: { kind: string; id: string; cellPath: string; replaceDesign?: boolean }
	];
}>();

const store = useDesignerStore();

const stageEl = ref<HTMLDivElement | null>(null);
const canvasEl = ref<HTMLCanvasElement | null>(null);
const hudCanvasEl = ref<HTMLCanvasElement | null>(null);
const hudOverlay = new Window3dHudOverlay();
let hudModel: Window3dHudModel | null = null;
const openAngle = ref(props.sashesOpen ? 45 : 0);
const shaderMode = ref<"v2">("v2");
const activeCameraPreset = ref<"iso" | "front" | "exterior" | "mitre">(
	props.side === "outside" ? "exterior" : "front"
);
const webGLSupported = ref(true);
const sceneReady = ref(false);
const hasCompletedInitialOutlinesRef = ref(false);
const dragOverCell = ref<string | null>(null);
const dragOverEmpty = ref(false);
const dragOverCellLabel = computed(() => {
	if (!dragOverCell.value) return "";
	const cells = layoutGeom(props.design).cells;
	const idx = cells.findIndex((c) => c.path === dragOverCell.value);
	return idx >= 0 ? `G${idx + 1}` : dragOverCell.value;
});

watch([shaderMode, () => props.finishName], () => rebuildSceneDebounced());

let renderer: THREE.WebGLRenderer | null = null;
let scene: THREE.Scene | null = null;
let camera: THREE.PerspectiveCamera | null = null;
let controls: OrbitControls | null = null;
let animFrameId: number | null = null;
let resizeObserver: ResizeObserver | null = null;
let resizeTimer: ReturnType<typeof setTimeout> | undefined;
let renderTick: (() => void) | null = null;
let pendingRenderFrames = 0;
let isOrbitInteracting = false;
let isInAnimateTick = false;

function scheduleRender(frames = 2) {
	pendingRenderFrames = Math.max(pendingRenderFrames, frames);
	if (
		!isUnmounted &&
		!isInAnimateTick &&
		animFrameId === null &&
		renderTick &&
		typeof requestAnimationFrame === "function"
	) {
		animFrameId = requestAnimationFrame(renderTick);
	}
}

function markShadowsDirty() {
	if (renderer) {
		renderer.shadowMap.needsUpdate = true;
	}
	scheduleRender(2);
}

const profileOutlines = ref<Record<string, SectionOutline>>({});
/** Cuts through every panel centre.  Their start/end values are the same
 * deductions used by the manufacturing engine, so they are our 3D placement
 * source rather than guessed frame/sash clearances. */
const sectionCuts = ref<CrossSection[]>([]);
const assembly = ref<WindowAssembly | null>(null);
const geometryCache = new Map<string, THREE.BufferGeometry>();
const interactiveMeshes: THREE.Mesh[] = [];
const profileInside = new THREE.Color("#8A8F98");
const profileOutside = new THREE.Color("#8A8F98");
let frameMat: THREE.Material | null = null;
let selectedFrameMat: THREE.Material | null = null;
let glassMat: THREE.Material | null = null;
let selectedGlassMat: THREE.Material | null = null;
let gasketMat: THREE.Material | null = null;
let hardwareMat: THREE.Material | null = null;
let envRenderTarget: THREE.WebGLRenderTarget | null = null;
let roomEnv: RoomEnvironment | null = null;
let dirLight1: THREE.DirectionalLight | null = null;
let isUnmounted = false;
const sashPivots: {
	pivot: THREE.Group;
	hinge: string;
	opening: string;
	initialRotY: number;
	initialRotX: number;
	isSliding?: boolean;
	slideFixed?: boolean;
	slideDir?: "left" | "right";
	slideTravel?: number;
	initialX?: number;
}[] = [];

const raycaster = new THREE.Raycaster();
const mouseVec = new THREE.Vector2();
let pointerDownPos = { x: 0, y: 0 };

const DEFAULT_FRAME_WIDTH = 42;
const DEFAULT_FRAME_DEPTH = 60;
const DEFAULT_SASH_WIDTH = 50;
const DEFAULT_SASH_DEPTH = 55;
const DEFAULT_BAR_WIDTH = 40;
const DEFAULT_BAR_DEPTH = 60;
const GLASS_THICKNESS = 6;
const SECTION_DEPTH_REFERENCE_MM = 140;

function sectionDepthToWorldZ(depth: number) {
	return SECTION_DEPTH_REFERENCE_MM / 2 - depth;
}

function checkWebGL(): boolean {
	try {
		const canvas = document.createElement("canvas");
		return Boolean(
			window.WebGLRenderingContext &&
				(canvas.getContext("webgl") || canvas.getContext("experimental-webgl"))
		);
	} catch {
		return false;
	}
}

let loadStartTs = 0;
let loadMinMs = 220;
let revealTimer: ReturnType<typeof setTimeout> | undefined;
const MIN_LOADER_MS = 220;

function designOutlinesKey(d: Design, sv: string): string {
	return JSON.stringify({
		sv,
		w: d.width,
		h: d.height,
		fc: d.frameConfig ?? "4-side",
		sl: Boolean(d.isSliding),
		tc: d.trackCount ?? null,
		fp: d.frameProfileId ?? null,
		p: d.profiles ?? null,
		r: d.root,
	});
}

let hasCompletedInitialOutlines = false;
let loadedOutlinesKey = "";

function beginModelLoad(force = false, minMs = MIN_LOADER_MS) {
	if (!webGLSupported.value) {
		sceneReady.value = true;
		return;
	}
	clearTimeout(revealTimer);
	if (!force && sceneReady.value && hasCompletedInitialOutlines) {
		return;
	}
	loadMinMs = minMs;
	loadStartTs =
		minMs > 0 ? (typeof performance !== "undefined" ? performance.now() : Date.now()) : 0;
	sceneReady.value = false;
}

function finishModelLoad() {
	clearTimeout(revealTimer);
	if (isUnmounted || sceneReady.value) return;
	if (!webGLSupported.value) {
		sceneReady.value = true;
		return;
	}
	const now = typeof performance !== "undefined" ? performance.now() : Date.now();
	const elapsed = loadStartTs > 0 ? now - loadStartTs : loadMinMs;
	const wait = Math.max(0, loadMinMs - elapsed);
	const reveal = () => {
		if (isUnmounted) return;
		if (typeof requestAnimationFrame === "function") {
			requestAnimationFrame(() => {
				if (!isUnmounted) {
					sceneReady.value = true;
					scheduleRender(2);
				}
			});
		} else {
			sceneReady.value = true;
			scheduleRender(2);
		}
	};
	if (wait > 0) {
		revealTimer = setTimeout(reveal, wait);
	} else {
		reveal();
	}
}

async function loadOutlines(showLoader = false) {
	const keyAtStart = designOutlinesKey(props.design, store.seriesVersion);
	if (showLoader || !hasCompletedInitialOutlines) {
		if (showLoader) {
			hasCompletedInitialOutlines = false;
			hasCompletedInitialOutlinesRef.value = false;
			loadedOutlinesKey = "";
		}
		beginModelLoad(false, MIN_LOADER_MS);
	} else if (loadedOutlinesKey !== keyAtStart) {
		// Prevent showing a stale/disfigured scene while new outlines and assembly compute.
		beginModelLoad(true, 0);
	}
	if (!store.seriesVersion) {
		loadedOutlinesKey = keyAtStart;
		hasCompletedInitialOutlines = true;
		hasCompletedInitialOutlinesRef.value = true;
		clearTimeout(rebuildTimer);
		rebuild3DWindow();
		return;
	}
	const mine = ++outlineRequest;
	try {
		const { cells } = layoutGeom(props.design);
		const requests = cells.flatMap((cell) => [
			crossSection(props.design, store.seriesVersion, "h", cell.y + cell.h / 2),
			crossSection(props.design, store.seriesVersion, "v", cell.x + cell.w / 2),
		]);
		const [complete, responses] = await Promise.all([
			windowAssembly(props.design, store.seriesVersion),
			Promise.all(requests),
		]);
		if (isUnmounted || mine !== outlineRequest) return;
		const outlines: Record<string, SectionOutline> = {};
		const cuts: CrossSection[] = [];
		for (const res of responses) {
			if (!res.ok) continue;
			Object.assign(outlines, res.outlines);
			cuts.push(res.result);
		}
		sectionCuts.value = cuts;
		loadedOutlinesKey = keyAtStart;
		if (complete.ok) {
			assembly.value = complete.result;
			profileOutlines.value = { ...outlines, ...complete.outlines };
			hasCompletedInitialOutlines = true;
			hasCompletedInitialOutlinesRef.value = true;
			clearTimeout(rebuildTimer);
			rebuild3DWindow();
			return;
		}
		// Compatibility while a site has not yet received the assembly endpoint.
		assembly.value = null;
		profileOutlines.value = outlines;
		hasCompletedInitialOutlines = true;
		hasCompletedInitialOutlinesRef.value = true;
		clearTimeout(rebuildTimer);
		rebuild3DWindow();
	} catch (e) {
		console.warn("[3D] could not load section data", e);
		loadedOutlinesKey = keyAtStart;
		hasCompletedInitialOutlines = true;
		hasCompletedInitialOutlinesRef.value = true;
		finishModelLoad();
	}
}

function assemblyMember(path: string, role: string) {
	return assembly.value?.members.find((member) => member.path === path && member.role === role);
}
function assemblyPane(path: string) {
	return assembly.value?.panes.find((pane) => pane.path === path);
}

/** Exact profile instance from the same cut the section workspace displays. */
function sectionPieceFor(
	panel: string,
	role: string,
	position: string,
	profile?: string
): SectionPiece | undefined {
	const axis = position === "B" || position === "T" ? "v" : "h";
	const mirrored = position === "T" || position === "R";
	return sectionCuts.value
		.filter((cut) => cut.axis === axis)
		.flatMap((cut) => cut.pieces)
		.find(
			(piece) =>
				piece.kind === "profile" &&
				matchesSectionOwner(piece, panel) &&
				piece.role === role &&
				(!profile || piece.code === profile) &&
				piece.mirrored === mirrored
		);
}

function getPieceTransform(
	piece: SectionPiece | undefined,
	outline?: SectionOutline | null,
	fallback?: SectionPieceTransform,
	axis?: "h" | "v",
	pieceIndex?: number
): SectionPieceTransform | undefined {
	if (!piece) return fallback;
	const sectionMap = props.design.sectionMap ?? {};
	const canonKey = `${piece.role}:${piece.code}`;

	let effAxis = axis;
	let effIndex = pieceIndex;
	if (!effAxis || effIndex === undefined) {
		for (const cut of sectionCuts.value) {
			const idx = cut.pieces.indexOf(piece);
			if (idx >= 0) {
				effAxis = cut.axis;
				effIndex = idx;
				break;
			}
		}
	}

	if (effAxis && effIndex !== undefined) {
		const cut = sectionCuts.value.find(
			(c) => c.axis === effAxis && c.pieces[effIndex!] === piece
		);
		if (cut) {
			const tags = classifySectionPieceInstances(effAxis, cut.pieces, cut.length);
			const tag = tags[effIndex];
			if (tag && sectionMap[`${effAxis}:${tag}`]) {
				return sectionMap[`${effAxis}:${tag}`];
			}
		}
		if (sectionMap[`${effAxis}:${effIndex}:${canonKey}`]) {
			return sectionMap[`${effAxis}:${effIndex}:${canonKey}`];
		}
	}

	const cfg = piece.config_placement;
	if (cfg && cfg.source === "series_section_template" && piece.kind === "profile") {
		return {
			offsetAlong: typeof cfg.offsetAlong === "number" ? cfg.offsetAlong : 0,
			offsetDepth: typeof cfg.offsetDepth === "number" ? cfg.offsetDepth : 0,
			rotation:
				typeof cfg.rotation === "number"
					? ((((cfg.rotation % 360) + 360) % 360) as 0 | 90 | 180 | 270)
					: 0,
			flipX: Boolean(cfg.flipX),
			flipY: Boolean(cfg.flipY),
			...(typeof cfg.originU === "number" ? { originU: cfg.originU } : {}),
			...(typeof cfg.originDepth === "number" ? { originDepth: cfg.originDepth } : {}),
		};
	}

	if (sectionMap[canonKey]) return canonicalTransformForPiece(piece, sectionMap[canonKey]);
	if (piece.role !== "bead") {
		for (const k of Object.keys(sectionMap)) {
			if (k.endsWith(`:${canonKey}`)) return sectionMap[k];
		}
		if (sectionMap[piece.role]) return sectionMap[piece.role];
	}
	if (fallback) return fallback;
	const base = defaultTransformForPiece(
		piece,
		outline ?? (piece.code ? profileOutlines.value[piece.code] : null)
	);
	if (piece.role === "bead" && props.design.beadOffset) {
		return {
			...base,
			offsetAlong: props.design.beadOffset.along ?? base.offsetAlong,
			offsetDepth: props.design.beadOffset.depth ?? base.offsetDepth,
		};
	}
	return base;
}

function matchesSectionOwner(piece: SectionPiece, owner: string): boolean {
	// Root cells use F1 just like nested cells use F1.0. Their sash members
	// still have manufacturing panel IDs such as F1-S1, so comparing panels
	// here would drop the section instance and all of its placement offsets.
	if (piece.path && (owner === "F1" || owner.startsWith("F1."))) return piece.path === owner;
	return (
		piece.panel === owner || (!piece.path && owner.startsWith("F1.") && piece.panel === "F1")
	);
}

function sectionPieces(panel: string, role?: string) {
	const seen = new Set<string>();
	return sectionCuts.value
		.flatMap((cut) => cut.pieces)
		.filter((piece) => {
			const key = `${piece.path ?? piece.panel}:${piece.kind}:${piece.role}:${piece.code}:${
				piece.start
			}:${piece.end}:${piece.mirrored}`;
			if (
				!matchesSectionOwner(piece, panel) ||
				(role && piece.role !== role) ||
				seen.has(key)
			)
				return false;
			seen.add(key);
			return true;
		});
}

function sectionSpan(
	panel: string,
	role: string,
	axis: "h" | "v"
): { min: number; max: number } | null {
	const matchingCuts = sectionCuts.value.filter((cut) => cut.axis === axis);
	const pieces: SectionPiece[] = [];
	for (const cut of matchingCuts) {
		cut.pieces.forEach((piece) => {
			if (matchesSectionOwner(piece, panel) && piece.role === role) {
				pieces.push(piece);
			}
		});
	}
	if (!pieces.length) return null;

	const allCoords = pieces.flatMap((p) => [p.start, p.end]);
	return {
		min: Math.min(...allCoords),
		max: Math.max(...allCoords),
	};
}

function profileFaceWidth(code: string | undefined, role: string, fallback: number) {
	if (!code) return fallback;
	const pieces = sectionCuts.value
		.flatMap((cut) => cut.pieces)
		.filter((p) => p.role === role && p.code === code);
	return pieces.length
		? Math.max(...pieces.map((p) => p.end - p.start))
		: profileOutlines.value[code]?.width || fallback;
}

// ---------------------------------------------------------------------------
// 3D Geometry Generation (Profile Shape -> Extrusion -> 45° Mitre Offset)
// ---------------------------------------------------------------------------

interface ProfileShapeData {
	/** Section loops in the only renderer convention: (depth, u). */
	loops: THREE.Vector2[][];
	faceWidth: number;
	depth: number;
	depthOffset: number;
	/** Signed local-u translation from the section editor. */
	alongOffset: number;
	cacheId: string;
}

function buildProfileShape(
	outline: SectionOutline | undefined,
	fallbackW: number,
	fallbackD: number,
	transform?: SectionPieceTransform,
	mirrored = false
): ProfileShapeData {
	const rawW = outline?.width && outline.width > 0 ? outline.width : fallbackW;
	const rawD = outline?.depth && outline.depth > 0 ? outline.depth : fallbackD;

	const rings = parseSvgRings(outline?.svg, rawW, rawD);
	// The section editor already puts SVG x = 0 on the outer plan edge and
	// SVG y = 0 (top of the drawing) on the exterior. Rail yaw turns that
	// same section onto T and R. A second 180° flips the rebate outward and
	// measures the mitre from the inner edge, so the corner spikes and the
	// two rails intersect.
	const rot = (((transform?.rotation || 0) % 360) + 360) % 360;
	const flipX = Boolean(transform?.flipX);
	const flipY = Boolean(transform?.flipY);
	const cx = rawW / 2;
	const cy = rawD / 2;

	const transformedRings = rings.map((ring) =>
		ring.map((p) => {
			let x = p.x - cx;
			let y = p.y - cy;
			if (flipX) x = -x;
			if (flipY) y = -y;
			if (rot === 90) [x, y] = [-y, x];
			else if (rot === 180) [x, y] = [-x, -y];
			else if (rot === 270) [x, y] = [y, -x];
			return { u: x + cx, d: y + cy };
		})
	);

	let minU = Infinity;
	let maxU = -Infinity;
	let minD = Infinity;
	let maxD = -Infinity;
	for (const ring of transformedRings) {
		for (const p of ring) {
			if (p.u < minU) minU = p.u;
			if (p.u > maxU) maxU = p.u;
			if (p.d < minD) minD = p.d;
			if (p.d > maxD) maxD = p.d;
		}
	}

	const depthOffset = transform?.offsetDepth || 0;

	let outerIdx = 0;
	let maxArea = -1;
	const areas = transformedRings.map((r) => {
		let a = 0;
		for (let i = 0; i < r.length; i++) {
			const j = (i + 1) % r.length;
			a += r[i].u * r[j].d - r[j].u * r[i].d;
		}
		return Math.abs(a) / 2;
	});
	for (let i = 0; i < areas.length; i++) {
		if (areas[i] > maxArea) {
			maxArea = areas[i];
			outerIdx = i;
		}
	}

	// Shape X is section depth; Shape Y is u from the outer plan edge.  This
	// is intentionally the inverse of stored SVG (x = face/u, y = depth).
	const ordered = [
		transformedRings[outerIdx],
		...transformedRings.filter((_, i) => i !== outerIdx),
	];
	const loops = ordered.map((ring) => ring.map((p) => new THREE.Vector2(p.d, p.u - minU)));

	return {
		loops,
		faceWidth: maxU > minU ? maxU - minU : rawW,
		depth: maxD > minD ? maxD - minD : rawD,
		depthOffset,
		// The section editor negates offsetAlong on a mirrored piece. Do the
		// same here. Do not also mirror the outline; the rail yaw already
		// points +u into the opening.
		// loops are normalized by minU above; restore that origin when placing
		// the rail, otherwise it moves relative to the section and the grill.
		alongOffset: minU + (mirrored ? -1 : 1) * (transform?.offsetAlong || 0),
		cacheId: `${outline?.svg ?? `fallback:${rawW}x${rawD}`}:${rot}:${flipX ? 1 : 0}:${
			flipY ? 1 : 0
		}:${depthOffset}`,
	};
}

function shapeOf(loops: THREE.Vector2[][]): THREE.Shape {
	const [outer, ...holes] = loops;
	const shape = new THREE.Shape(outer);
	for (const hole of holes) shape.holes.push(new THREE.Path(hole));
	return shape;
}

const aoCache = new Map<string, SectionAO>();

function getOrCreateAO(shapeData: ProfileShapeData): SectionAO {
	const cached = aoCache.get(shapeData.cacheId);
	if (cached) return cached;
	const loops = shapeData.loops.map((loop) => loop.map((p) => ({ x: p.x, y: p.y })));
	const ao = createSectionAO(loops, {
		rays: 16,
		maxDist: 14,
		strength: 0.75,
		falloff: 1,
	});
	aoCache.set(shapeData.cacheId, ao);
	return ao;
}

function paintProfileColors(
	geom: THREE.BufferGeometry,
	inside: THREE.Color,
	outside: THREE.Color,
	shapeData?: ProfileShapeData
) {
	const pos = geom.getAttribute("position");
	const norm = geom.getAttribute("normal");
	let zMin = Infinity;
	let zMax = -Infinity;
	for (let i = 0; i < pos.count; i++) {
		const z = pos.getZ(i);
		if (z < zMin) zMin = z;
		if (z > zMax) zMax = z;
	}
	const colors = new Float32Array(pos.count * 3);
	const color = new THREE.Color();
	const span = zMax - zMin || 1;

	let ao: SectionAO | null = null;
	if (shapeData && shapeData.loops && shapeData.loops.length > 0) {
		ao = getOrCreateAO(shapeData);
	}

	const depthTotal = SECTION_DEPTH_REFERENCE_MM;
	const depthOffset = shapeData?.depthOffset ?? 0;

	for (let i = 0; i < pos.count; i++) {
		color.copy(inside).lerp(outside, (pos.getZ(i) - zMin) / span);
		if (ao && norm) {
			const u = pos.getY(i);
			const depth = depthTotal / 2 - depthOffset - pos.getZ(i);
			const nx = -norm.getZ(i);
			const ny = norm.getY(i);
			const factor = ao(depth, u, nx, ny);
			color.multiplyScalar(factor);
		}
		colors[i * 3] = color.r;
		colors[i * 3 + 1] = color.g;
		colors[i * 3 + 2] = color.b;
	}
	geom.setAttribute("color", new THREE.BufferAttribute(colors, 3));
}

function getExtrudedMemberGeometry(
	shapeData: ProfileShapeData,
	length: number,
	isMitred: boolean | { start: boolean; end: boolean } = true,
	cacheKey?: string,
	colors?: { inside: THREE.Color; outside: THREE.Color },
	mitreStart = 0,
	mitreEnd = 0,
	buttSeats?: { start?: ButtSeat; end?: ButtSeat }
): THREE.BufferGeometry {
	const mitreStartOn = typeof isMitred === "boolean" ? isMitred : isMitred.start;
	const mitreEndOn = typeof isMitred === "boolean" ? isMitred : isMitred.end;
	const inside = colors?.inside ?? profileInside;
	const outside = colors?.outside ?? profileOutside;
	const key = cacheKey
		? `${cacheKey}:${shapeData.cacheId}:${length}:${JSON.stringify(buttSeats ?? null)}:${
				mitreStartOn ? "m" : "s"
		  }${mitreEndOn ? "m" : "s"}:${Math.round(mitreStart * 100)}:${Math.round(
				mitreEnd * 100
		  )}:${inside.getHexString()}:${outside.getHexString()}`
		: null;
	if (key && geometryCache.has(key)) {
		return geometryCache.get(key)!;
	}

	const loops = buttSeats
		? splitAtSeatDepths(shapeData.loops, shapeData.depthOffset, [
				buttSeats.start,
				buttSeats.end,
		  ]).map((loop) => loop.map((p) => new THREE.Vector2(p.x, p.y)))
		: shapeData.loops;
	const geom = new THREE.ExtrudeGeometry(shapeOf(loops), {
		depth: length,
		steps: 1,
		bevelEnabled: false,
	});

	// ExtrudeGeometry starts as (depth, u, length).  Move the caps for mitres
	// then remap once to (length, u, global wall depth), exactly as a ring rail
	// is physically oriented before its Z rotation.
	const pos = geom.getAttribute("position");
	const depthTotal = SECTION_DEPTH_REFERENCE_MM;
	let zMin = Infinity;
	let zMax = -Infinity;
	for (let i = 0; i < pos.count; i++) {
		const z = pos.getZ(i);
		if (z < zMin) zMin = z;
		if (z > zMax) zMax = z;
	}
	const zMid = (zMin + zMax) / 2;
	// Past the shared 45° plane just enough that the two caps overlap instead
	// of leaving a hairline crack. The outer corner only grows by this amount.
	const mitreOverlap = 0.8;
	for (let i = 0; i < pos.count; i++) {
		const depth = pos.getX(i);
		const u = pos.getY(i);
		const z = pos.getZ(i);
		let t = z;
		if (mitreStartOn || mitreEndOn) {
			// Anchor each 45° cut to the neighbouring rail's inward offset at
			// that corner. Adjacent rails can have different section transforms.
			if (z <= zMid && mitreStartOn) t = u + mitreStart - mitreOverlap;
			else if (z > zMid && mitreEndOn) t = length - u - mitreEnd + mitreOverlap;
		}
		if (!mitreStartOn && !mitreEndOn && buttSeats) {
			const start = z <= zMid;
			const seat = start ? buttSeats.start : buttSeats.end;
			const surface = seat ? seatAtDepth(seat, depth + shapeData.depthOffset, start) : null;
			// A tiny seating allowance avoids cracks from floating point triangulation.
			if (surface !== null) t = surface + (start ? -0.05 : 0.05);
		}
		pos.setXYZ(i, t, u, depthTotal / 2 - (depth + shapeData.depthOffset));
	}
	pos.needsUpdate = true;

	geom.computeVertexNormals();
	const creased = toCreasedNormals(geom, THREE.MathUtils.degToRad(32));
	paintProfileColors(creased, inside, outside, shapeData);
	if (key) {
		geometryCache.set(key, creased);
	}
	return creased;
}

// ---------------------------------------------------------------------------
// 3D Ring Assembly (Bottom, Top, Left, Right mitred 45° members)
// ---------------------------------------------------------------------------

function createMitredRing(
	box: { x0: number; y0: number; w: number; h: number },
	shapeData: ProfileShapeData,
	material: THREE.Material,
	path = "FRAME",
	cachePrefix = "frame",
	colors?: { inside: THREE.Color; outside: THREE.Color }
): THREE.Group {
	const group = new THREE.Group();
	group.name = path;
	const kind = path.startsWith("GASKET")
		? "gasket"
		: path.startsWith("BEAD")
		? "bead"
		: "member";

	const geomH = getExtrudedMemberGeometry(shapeData, box.w, true, `${cachePrefix}:h`, colors);
	const geomV = getExtrudedMemberGeometry(shapeData, box.h, true, `${cachePrefix}:v`, colors);
	const place = (mesh: THREE.Mesh, x: number, y: number, rotation: number) => {
		mesh.position.set(x, y, 0);
		mesh.rotation.z = rotation;
		mesh.userData = { path, kind };
	};

	// 1. Bottom rail ('B')
	const meshB = new THREE.Mesh(geomH, material);
	place(meshB, box.x0, box.y0, 0);
	meshB.castShadow = true;
	meshB.receiveShadow = true;
	group.add(meshB);
	interactiveMeshes.push(meshB);

	// 2. Top rail ('T')
	const meshT = new THREE.Mesh(geomH, material);
	place(meshT, box.x0 + box.w, box.y0 + box.h, Math.PI);
	meshT.castShadow = true;
	meshT.receiveShadow = true;
	group.add(meshT);
	interactiveMeshes.push(meshT);

	// 3. Left jamb ('L')
	const meshL = new THREE.Mesh(geomV, material);
	place(meshL, box.x0, box.y0 + box.h, -Math.PI / 2);
	meshL.castShadow = true;
	meshL.receiveShadow = true;
	group.add(meshL);
	interactiveMeshes.push(meshL);

	// 4. Right jamb ('R')
	const meshR = new THREE.Mesh(geomV, material);
	place(meshR, box.x0 + box.w, box.y0, Math.PI / 2);
	meshR.castShadow = true;
	meshR.receiveShadow = true;
	group.add(meshR);
	interactiveMeshes.push(meshR);

	return group;
}

/**
 * A ring whose four rails are four real section instances.  B-B supplies the
 * two vertical rails, A-A supplies the horizontal rails.  This is deliberately
 * not a "profile repeated four times": the section editor's mirrored pieces,
 * transforms and offsets are retained for each physical side.
 */
function createSectionRing(
	box: { x0: number; y0: number; w: number; h: number },
	sides: Record<"B" | "R" | "T" | "L", ProfileShapeData>,
	material: THREE.Material,
	path: string,
	cachePrefix: string,
	colors?: { inside: THREE.Color; outside: THREE.Color },
	frameConfig: "4-side" | "3-side" | "3-side-threshold" = "4-side"
): THREE.Group {
	const group = new THREE.Group();
	group.name = path;
	const kind = path.startsWith("GASKET")
		? "gasket"
		: path.startsWith("BEAD")
		? "bead"
		: "member";
	const allDefs: {
		side: "B" | "R" | "T" | "L";
		x: number;
		y: number;
		rotation: number;
		length: number;
		mitre: { start: boolean; end: boolean };
	}[] = [
		{
			side: "B",
			x: box.x0,
			y: box.y0,
			rotation: 0,
			length: box.w,
			mitre: { start: frameConfig === "4-side", end: frameConfig === "4-side" },
		},
		{
			side: "R",
			x: box.x0 + box.w,
			y: box.y0,
			rotation: Math.PI / 2,
			length: box.h,
			mitre: { start: frameConfig === "4-side", end: true },
		},
		{
			side: "T",
			x: box.x0 + box.w,
			y: box.y0 + box.h,
			rotation: Math.PI,
			length: box.w,
			mitre: { start: true, end: true },
		},
		{
			side: "L",
			x: box.x0,
			y: box.y0 + box.h,
			rotation: -Math.PI / 2,
			length: box.h,
			mitre: { start: true, end: frameConfig === "4-side" },
		},
	];
	const definitions = frameConfig === "3-side" ? allDefs.filter((d) => d.side !== "B") : allDefs;
	const neighbours = {
		B: { start: "L", end: "R" },
		R: { start: "B", end: "T" },
		T: { start: "R", end: "L" },
		L: { start: "T", end: "B" },
	} as const;
	for (const def of definitions) {
		const neighbour = neighbours[def.side];
		const mesh = new THREE.Mesh(
			getExtrudedMemberGeometry(
				sides[def.side],
				def.length,
				def.mitre,
				`${cachePrefix}:${def.side}`,
				colors,
				sides[neighbour.start].alongOffset,
				sides[neighbour.end].alongOffset
			),
			material
		);
		// Local +u is the direction into the opening.  Offset it exactly as the
		// B-B/A-A editor does, after each rail's orientation is established.
		const u = sides[def.side].alongOffset;
		mesh.position.set(
			def.x - Math.sin(def.rotation) * u,
			def.y + Math.cos(def.rotation) * u,
			0
		);
		mesh.rotation.z = def.rotation;
		mesh.userData = { path, part: def.side, kind };
		mesh.castShadow = true;
		mesh.receiveShadow = true;
		group.add(mesh);
		interactiveMeshes.push(mesh);
	}
	return group;
}

// ---------------------------------------------------------------------------
// Bars (Mullions & Transoms)
// ---------------------------------------------------------------------------

function createBarMember(
	bar: { id: string; dir: "v" | "h"; x: number; y: number; length: number },
	shapeData: ProfileShapeData,
	material: THREE.Material,
	frameFace: number,
	zOffset = 0,
	colors?: { inside: THREE.Color; outside: THREE.Color },
	buttSeats?: { start?: ButtSeat; end?: ButtSeat }
): THREE.Mesh {
	const geom = getExtrudedMemberGeometry(
		shapeData,
		bar.length,
		false,
		`bar:${bar.id}`,
		colors,
		0,
		0,
		buttSeats
	);
	const mesh = new THREE.Mesh(geom, material);
	mesh.matrixAutoUpdate = false;
	mesh.name = bar.id;
	mesh.userData = { path: bar.id, kind: "bar" };
	mesh.castShadow = true;
	mesh.receiveShadow = true;

	const halfW = shapeData.faceWidth / 2;
	const along = shapeData.alongOffset || 0;
	if (bar.dir === "v") {
		// Local length (+X) rotates into +Y; local u (+Y) faces left.
		mesh.matrixAutoUpdate = true;
		mesh.position.set(bar.x + halfW - along, bar.y, zOffset);
		mesh.rotation.z = Math.PI / 2;
	} else {
		mesh.matrixAutoUpdate = true;
		mesh.position.set(bar.x, bar.y - halfW + along, zOffset);
	}

	interactiveMeshes.push(mesh);
	return mesh;
}

// ---------------------------------------------------------------------------
// Glass Pane Construction
// ---------------------------------------------------------------------------

function createGlassMesh(
	w: number,
	h: number,
	thickness = GLASS_THICKNESS,
	material: THREE.Material,
	path: string,
	cutout: ExhaustCut | null = null,
	steel = false
): THREE.Mesh {
	const geom = cutout
		? createCutGlassGeometry(w, h, thickness, cutout)
		: new THREE.BoxGeometry(Math.max(2, w), Math.max(2, h), thickness);
	const pair = steel
		? createSteelMaterialPair()
		: createGlassMaterialPair(
				material,
				selectedGlassMat ?? material,
				w,
				h,
				thickness,
				Boolean(cutout)
		  );
	const mesh = new THREE.Mesh(geom, pair.normal);
	mesh.userData = {
		path,
		kind: "glass",
		infillMaterial: steel ? "steel" : "glass",
		normalMaterial: pair.normal,
		selectedMaterial: pair.selected,
	};
	mesh.castShadow = false;
	mesh.receiveShadow = true;
	interactiveMeshes.push(mesh);
	return mesh;
}

// ---------------------------------------------------------------------------
// Scene Rebuild
// ---------------------------------------------------------------------------

let rebuildTimer: ReturnType<typeof setTimeout> | undefined;
let outlineTimer: ReturnType<typeof setTimeout> | undefined;
let outlineRequest = 0;
let animatedOpenAngle = 0;
let hasFramedOnce = false;

function rebuildSceneDebounced() {
	clearTimeout(rebuildTimer);
	if (
		store.seriesVersion &&
		loadedOutlinesKey !== designOutlinesKey(props.design, store.seriesVersion)
	) {
		return;
	}
	rebuildTimer = setTimeout(() => rebuild3DWindow(), 24);
}

function loadOutlinesDebounced() {
	clearTimeout(outlineTimer);
	if (
		store.seriesVersion &&
		loadedOutlinesKey !== designOutlinesKey(props.design, store.seriesVersion)
	) {
		clearTimeout(rebuildTimer);
	}
	outlineTimer = setTimeout(() => void loadOutlines(), 16);
}

function disposeWindowObject(object: THREE.Object3D) {
	const cached = new Set(geometryCache.values());
	const disposedMaterials = new Set<THREE.Material>();
	object.traverse((child) => {
		if (!(child instanceof THREE.Mesh)) return;
		if (!cached.has(child.geometry)) child.geometry.dispose();
		const materials = [
			child.material,
			child.userData.normalMaterial,
			child.userData.selectedMaterial,
		].flatMap((value) => (Array.isArray(value) ? value : value ? [value] : []));
		for (const material of materials) {
			if (!disposedMaterials.has(material)) {
				material.dispose();
				disposedMaterials.add(material);
			}
		}
	});
}

function createMaterials() {
	const frame = new THREE.MeshStandardMaterial({
		color: 0xffffff,
		vertexColors: true,
		roughness: 0.58,
		metalness: 0.18,
		side: THREE.DoubleSide,
	});
	const selectedFrame = new THREE.MeshStandardMaterial({
		color: 0xffffff,
		vertexColors: true,
		emissive: new THREE.Color(0x2563eb),
		emissiveIntensity: 0.45,
		roughness: 0.45,
		metalness: 0.2,
		side: THREE.DoubleSide,
	});
	const glass = new THREE.MeshStandardMaterial({
		color: new THREE.Color(0xbae6fd),
		roughness: 0.1,
		metalness: 0.05,
		transparent: true,
		opacity: 0.45,
		depthWrite: false,
		side: THREE.DoubleSide,
	});
	const selectedGlass = new THREE.MeshStandardMaterial({
		color: new THREE.Color(0x93c5fd),
		emissive: new THREE.Color(0x3b82f6),
		emissiveIntensity: 0.35,
		roughness: 0.1,
		transparent: true,
		opacity: 0.6,
		depthWrite: false,
		side: THREE.DoubleSide,
	});
	const gasket = new THREE.MeshStandardMaterial({
		color: 0x20252b,
		roughness: 0.85,
		metalness: 0,
		side: THREE.DoubleSide,
	});
	const hardware = new THREE.MeshStandardMaterial({
		color: new THREE.Color(0x1e293b),
		roughness: 0.4,
		metalness: 0.5,
	});
	return { frame, selectedFrame, glass, selectedGlass, gasket, hardware };
}

function rebuild3DWindow() {
	if (!scene) return;
	if (
		store.seriesVersion &&
		loadedOutlinesKey !== designOutlinesKey(props.design, store.seriesVersion)
	) {
		hudModel = null;
		return;
	}

	// Clear previous model objects
	const toRemove = scene.children.filter((c) => c.name === "window-root");
	for (const obj of toRemove) {
		disposeWindowObject(obj);
		scene.remove(obj);
	}
	for (const material of [
		frameMat,
		selectedFrameMat,
		glassMat,
		selectedGlassMat,
		gasketMat,
		hardwareMat,
	])
		material?.dispose();
	interactiveMeshes.length = 0;
	sashPivots.length = 0;
	const hudBars: HudBarEntry[] = [];
	const hudCells: HudCellEntry[] = [];
	let hudSashCounter = 0;

	const rootGroup = new THREE.Group();
	rootGroup.name = "window-root";
	// The plan is drawn from inside (+X to the right).  Mirror the assembled
	// exterior-space model once, rather than mirroring individual rails.
	rootGroup.scale.x = -1;
	rootGroup.position.x = props.design.width;
	scene.add(rootGroup);

	const design = props.design;
	const geom = layoutGeom(design);
	const sectionMap = design.sectionMap ?? {};
	const transformFor = (
		piece: SectionPiece | undefined,
		outline: SectionOutline | undefined,
		fallback: SectionPieceTransform | undefined
	) => {
		return getPieceTransform(piece, outline, fallback);
	};
	const sideShape = (
		panel: string,
		role: string,
		position: "B" | "R" | "T" | "L",
		profile: string | undefined,
		outline: SectionOutline | undefined,
		fallbackW: number,
		fallbackD: number,
		fallback?: SectionPieceTransform
	) => {
		const piece = profile ? sectionPieceFor(panel, role, position, profile) : undefined;
		const posAxis = position === "B" || position === "T" ? "v" : "h";
		const transform = getPieceTransform(piece, outline, fallback, posAxis);
		return buildProfileShape(
			outline,
			fallbackW,
			fallbackD,
			transform,
			Boolean(piece?.mirrored ?? (position === "T" || position === "R"))
		);
	};

	const frameHex = /^#[0-9a-f]{6}$/i.test(props.finishColor ?? "")
		? props.finishColor!
		: "#8A8F98";
	const outsideHex = /^#[0-9a-f]{6}$/i.test(props.outsideFinishColor ?? "")
		? props.outsideFinishColor!
		: frameHex;

	const v2 = shaderMode.value === "v2";
	const finish = identifyFinish(props.finishName);
	// V2: wood and mill carry their own colour; grey/generic still use the swatch.
	profileInside.set(v2 ? finishVertexTint(finish, frameHex) : frameHex);
	profileOutside.set(v2 ? finishVertexTint(finish, outsideHex) : outsideHex);
	const profileColors = { inside: profileInside, outside: profileOutside };

	const mats = v2 ? createV2Materials(props.finishName) : createMaterials();
	frameMat = mats.frame;
	selectedFrameMat = mats.selectedFrame;
	glassMat = mats.glass;
	selectedGlassMat = mats.selectedGlass;
	gasketMat = mats.gasket;
	const currentHardwareMat = mats.hardware;
	hardwareMat = currentHardwareMat;

	// 1. Resolve Frame Profile & Build Outer Frame Ring
	const frameCode =
		design.frameProfileId ||
		design.profiles?.frame ||
		sectionPieces("F1", "frame")[0]?.code ||
		assemblyMember("F1", "frame")?.profile ||
		store.seriesInfo?.role_defaults?.frame;
	const frameOutline = frameCode ? profileOutlines.value[frameCode] : undefined;
	const frameFaceWidth = profileFaceWidth(
		frameCode,
		"frame",
		frameOutline?.width || DEFAULT_FRAME_WIDTH
	);
	const frameSides = {
		B: sideShape(
			"F1",
			"frame",
			"B",
			frameCode,
			frameOutline,
			frameFaceWidth,
			DEFAULT_FRAME_DEPTH
		),
		R: sideShape(
			"F1",
			"frame",
			"R",
			frameCode,
			frameOutline,
			frameFaceWidth,
			DEFAULT_FRAME_DEPTH
		),
		T: sideShape(
			"F1",
			"frame",
			"T",
			frameCode,
			frameOutline,
			frameFaceWidth,
			DEFAULT_FRAME_DEPTH
		),
		L: sideShape(
			"F1",
			"frame",
			"L",
			frameCode,
			frameOutline,
			frameFaceWidth,
			DEFAULT_FRAME_DEPTH
		),
	};
	const frameShape = frameSides.B;
	const frameCfg = design.frameConfig ?? "4-side";
	const outerRingGroup = createSectionRing(
		{ x0: 0, y0: 0, w: design.width, h: design.height },
		frameSides,
		frameMat!,
		"FRAME",
		`frame:${frameCode || "default"}:${frameCfg}`,
		profileColors,
		frameCfg
	);
	rootGroup.add(outerRingGroup);

	// Resolve all bar profiles before fitting the ends to their neighbours.
	const barShapes = new Map<string, ProfileShapeData>();
	for (const bar of geom.bars) {
		if (design.isSliding && bar.dir === "v") continue;
		const barRole = bar.dir === "v" ? "mullion" : "transom";
		const barCode =
			design.profiles?.[bar.id] ||
			sectionPieces(bar.id, barRole)[0]?.code ||
			assemblyMember(bar.id, barRole)?.profile ||
			store.seriesInfo?.role_defaults?.[barRole];
		const barOutline = barCode ? profileOutlines.value[barCode] : undefined;
		const barFaceWidth = profileFaceWidth(
			barCode,
			barRole,
			barOutline?.width || DEFAULT_BAR_WIDTH
		);
		const barPiece = sectionPieces(bar.id, barRole)[0];
		const barTransform = transformFor(
			barPiece,
			barOutline,
			sectionMap[`${barRole}:${barCode}`] || sectionMap[bar.id] || sectionMap[barRole]
		);

		const effectiveBarTransform = {
			...(barTransform || {
				offsetAlong: 0,
				offsetDepth: 0,
				rotation: 0,
				flipX: false,
				flipY: false,
			}),
			offsetDepth: barTransform?.offsetDepth || 0,
		};
		const barShape = buildProfileShape(
			barOutline,
			barFaceWidth,
			DEFAULT_BAR_DEPTH,
			effectiveBarTransform
		);
		barShapes.set(bar.id, barShape);
	}
	for (const bar of geom.bars) {
		if (design.isSliding && bar.dir === "v") continue;
		const barRole = bar.dir === "v" ? "mullion" : "transom";
		const barShape = barShapes.get(bar.id)!;
		// Keep the manufacturing span as the datum; fit each rendered cap to
		// the actual frame or bar contour at that endpoint.
		const placedBar = assemblyMember(bar.id, barRole);
		const innerBar =
			bar.dir === "v"
				? {
						...bar,
						y: placedBar?.y ?? bar.y + frameShape.faceWidth,
						length:
							placedBar?.length ??
							Math.max(1, bar.length - 2 * frameShape.faceWidth),
				  }
				: {
						...bar,
						x: placedBar?.x ?? bar.x + frameShape.faceWidth,
						length:
							placedBar?.length ??
							Math.max(1, bar.length - 2 * frameShape.faceWidth),
				  };
		const lengthOrigin = bar.dir === "v" ? innerBar.y : innerBar.x;
		const seatFor = (start: boolean): ButtSeat | undefined => {
			const along = (bar.dir === "v" ? bar.y : bar.x) + (start ? 0 : bar.length);
			const across = bar.dir === "v" ? bar.x : bar.y;
			const mate = geom.bars.find(
				(other) =>
					other.dir !== bar.dir &&
					Math.abs((bar.dir === "v" ? other.y : other.x) - along) < 1e-6 &&
					across > (bar.dir === "v" ? other.x : other.y) &&
					across < (bar.dir === "v" ? other.x : other.y) + other.length
			);
			let shape: ProfileShapeData;
			let origin: number;
			let direction: number;
			if (mate) {
				shape = barShapes.get(mate.id)!;
				direction = mate.dir === "v" ? -1 : 1;
				origin =
					along +
					(mate.dir === "v" ? 1 : -1) * (shape.faceWidth / 2 - shape.alongOffset);
			} else {
				const extent = bar.dir === "v" ? design.height : design.width;
				if (Math.abs(along - (start ? 0 : extent)) > 1e-6) return undefined;
				shape = frameSides[bar.dir === "v" ? (start ? "B" : "T") : start ? "L" : "R"];
				direction = start ? 1 : -1;
				origin = along + direction * shape.alongOffset;
			}
			return {
				contour: shape.loops[0],
				depthOffset: shape.depthOffset,
				origin: origin - lengthOrigin,
				direction,
			};
		};
		const barMesh = createBarMember(
			innerBar,
			barShape,
			frameMat!,
			frameShape.faceWidth,
			0,
			profileColors,
			{ start: seatFor(true), end: seatFor(false) }
		);
		rootGroup.add(barMesh);
		hudBars.push({
			id: bar.id,
			dir: bar.dir,
			x:
				bar.dir === "v"
					? innerBar.x - (barShape.alongOffset || 0)
					: innerBar.x + innerBar.length / 2,
			y:
				bar.dir === "v"
					? innerBar.y + innerBar.length / 2
					: innerBar.y + (barShape.alongOffset || 0),
			interiorZ: sectionDepthToWorldZ(barShape.depth + barShape.depthOffset),
			exteriorZ: sectionDepthToWorldZ(barShape.depthOffset),
		});
	}

	// Collect structural occluder bounds (outer frame + mullions/transoms) in rootGroup local coords
	// so handle centering always measures the truly visible interior face of each sash stile.
	const structuralOccluders: THREE.Box3[] = [];
	const collectLocalBox = (mesh: THREE.Mesh) => {
		mesh.updateMatrix();
		mesh.geometry.computeBoundingBox();
		if (mesh.geometry.boundingBox) {
			structuralOccluders.push(mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrix));
		}
	};
	for (const child of outerRingGroup.children) {
		if (child instanceof THREE.Mesh) collectLocalBox(child);
	}
	for (const child of rootGroup.children) {
		if (child instanceof THREE.Mesh && child.userData.kind === "bar") collectLocalBox(child);
	}

	// 3. Cells (Sashes, Fixed Glass, Louvers)
	for (let cellIdx = 0; cellIdx < geom.cells.length; cellIdx++) {
		const cell = geom.cells[cellIdx];
		if (cell.node.type === "sash") {
			hudSashCounter += 1;
			const sashNode = cell.node as SashNode;
			const isSlidingSash = Boolean(sashNode.isSliding);
			// Cut pieces are keyed by panel (F1-S1), not the design path (F1.0).
			const sashPanel = panelFor(cell.path, "sash");
			const sashCode =
				sashNode.profile ||
				design.profiles?.[cell.path] ||
				sectionPieces(sashPanel, "sash")[0]?.code ||
				assemblyMember(cell.path, "sash")?.profile ||
				store.seriesInfo?.role_defaults?.sash;
			const sashOutline = sashCode ? profileOutlines.value[sashCode] : undefined;
			const sashFaceWidth = profileFaceWidth(
				sashCode,
				"sash",
				sashOutline?.width || DEFAULT_SASH_WIDTH
			);

			// The section engine has already made all side deductions.  A B-B cut
			// supplies X bounds and an A-A cut supplies Y bounds for this sash.
			const sashXSpan = sectionSpan(sashPanel, "sash", "h");
			const sashYSpan = sectionSpan(sashPanel, "sash", "v");
			const sashAssembly = assemblyMember(cell.path, "sash");
			const atLeftEdge = cell.x <= 0.1;
			const atRightEdge = Math.abs(cell.x + cell.w - design.width) < 0.1;
			const l = atLeftEdge ? frameShape.faceWidth : DEFAULT_BAR_WIDTH / 2;
			const b = cell.y === 0 ? frameShape.faceWidth : DEFAULT_BAR_WIDTH / 2;
			const interlockHalf = isSlidingSash ? Math.min(18, sashFaceWidth * 0.38) : 0;
			const rawSashX0 = atLeftEdge ? frameShape.faceWidth - 4 : cell.x - interlockHalf;
			const rawSashX1 = atRightEdge
				? design.width - frameShape.faceWidth + 4
				: cell.x + cell.w + interlockHalf;
			const sashX = isSlidingSash
				? rawSashX0
				: sashAssembly?.x ?? sashXSpan?.min ?? cell.x + l;
			const sashY = sashAssembly?.y ?? sashYSpan?.min ?? cell.y + b;
			const sashW = Math.max(
				20,
				isSlidingSash
					? rawSashX1 - rawSashX0
					: sashAssembly?.width ??
							(sashXSpan ? sashXSpan.max - sashXSpan.min : cell.w - 2 * l)
			);
			const sashH = Math.max(
				20,
				sashAssembly?.height ??
					(sashYSpan ? sashYSpan.max - sashYSpan.min : cell.h - 2 * b)
			);
			const trackCount = Math.max(2, sashNode.trackCount || design.trackCount || 2);
			const trackIdx = sashNode.trackIdx ?? 0;
			const sashSides = {
				B: sideShape(
					sashPanel,
					"sash",
					"B",
					sashCode,
					sashOutline,
					sashFaceWidth,
					DEFAULT_SASH_DEPTH,
					sectionMap[cell.path]
				),
				R: sideShape(
					sashPanel,
					"sash",
					"R",
					sashCode,
					sashOutline,
					sashFaceWidth,
					DEFAULT_SASH_DEPTH,
					sectionMap[cell.path]
				),
				T: sideShape(
					sashPanel,
					"sash",
					"T",
					sashCode,
					sashOutline,
					sashFaceWidth,
					DEFAULT_SASH_DEPTH,
					sectionMap[cell.path]
				),
				L: sideShape(
					sashPanel,
					"sash",
					"L",
					sashCode,
					sashOutline,
					sashFaceWidth,
					DEFAULT_SASH_DEPTH,
					sectionMap[cell.path]
				),
			};
			const sashShape = sashSides.B;
			// Separate multi-track sliding sashes in depth (+Z exterior -> -Z interior) so they pass cleanly.
			const trackStep = Math.max(26, sashShape.depth * 0.72 + 4);
			const sashZ = isSlidingSash ? (trackCount / 2 - 0.5 - trackIdx) * trackStep : 0;

			// Sash Group containing mitred frame, glass, and handle
			const sashGroup = new THREE.Group();
			sashGroup.name = `sash-group:${cell.path}`;

			const sashRing = createSectionRing(
				{ x0: 0, y0: 0, w: sashW, h: sashH },
				sashSides,
				frameMat!,
				cell.path,
				`sash:${sashCode || "default"}`,
				profileColors
			);
			sashGroup.add(sashRing);

			// Internal Sash Glass
			const glassPiece = findGlassPieceForCell(cell);
			const glassTransform = getGlassTransformForCell(cell, glassPiece);
			const glassXSpan = sectionSpan(sashPanel, "glass", "h");
			const glassYSpan = sectionSpan(sashPanel, "glass", "v");
			const paneAssembly = assemblyPane(cell.path);
			const glassW = Math.max(
				10,
				isSlidingSash
					? sashW - 2 * sashShape.faceWidth + 10
					: paneAssembly?.width ??
							(glassXSpan
								? glassXSpan.max - glassXSpan.min
								: sashW - 2 * sashShape.faceWidth)
			);
			const glassH = Math.max(
				10,
				paneAssembly?.height ??
					(glassYSpan
						? glassYSpan.max - glassYSpan.min
						: sashH - 2 * sashShape.faceWidth)
			);
			const glassThickness = cell.node.fan
				? steelThickness(cell.node)
				: glassPiece?.thickness || GLASS_THICKNESS;
			const glassMesh = createGlassMesh(
				glassW,
				glassH,
				glassThickness,
				glassMat!,
				`GLASS:${cell.path}`,
				exhaustCut(cell.node, glassW, glassH),
				Boolean(cell.node.fan)
			);
			const beadOffsetDepth = Number(props.design.beadOffset?.depth ?? 23);
			const defaultGlassDepth = Math.max(14, beadOffsetDepth - glassThickness / 2);
			const effGlassDepth =
				glassTransform?.offsetDepth !== undefined && glassTransform.offsetDepth !== 0
					? glassTransform.offsetDepth
					: defaultGlassDepth;

			glassMesh.position.set(
				isSlidingSash
					? sashW / 2
					: paneAssembly
					? paneAssembly.x + paneAssembly.width / 2 - sashX
					: glassXSpan
					? (glassXSpan.min + glassXSpan.max) / 2 - sashX
					: sashW / 2,
				paneAssembly
					? paneAssembly.y + paneAssembly.height / 2 - sashY
					: glassYSpan
					? (glassYSpan.min + glassYSpan.max) / 2 - sashY
					: sashH / 2,
				sectionDepthToWorldZ(effGlassDepth)
			);
			sashGroup.add(glassMesh);

			// Beads/gaskets are real catalog profiles too.  Their section
			// cuts define the 4-sided ring around the pane.
			if (!isSlidingSash) {
				for (const role of ["bead", "gasket"]) {
					const beadPanel = panelFor(cell.path, role);
					const bead = sectionPieces(beadPanel, role)[0];
					const bx = sectionSpan(beadPanel, role, "h");
					const by = sectionSpan(beadPanel, role, "v");
					if (!bead || !bx || !by) continue;
					const outline = profileOutlines.value[bead.code];
					const beadFaceWidth = profileFaceWidth(bead.code, role, 12);
					const beadSides = {
						B: sideShape(
							beadPanel,
							role,
							"B",
							bead.code,
							outline,
							beadFaceWidth,
							DEFAULT_SASH_DEPTH
						),
						R: sideShape(
							beadPanel,
							role,
							"R",
							bead.code,
							outline,
							beadFaceWidth,
							DEFAULT_SASH_DEPTH
						),
						T: sideShape(
							beadPanel,
							role,
							"T",
							bead.code,
							outline,
							beadFaceWidth,
							DEFAULT_SASH_DEPTH
						),
						L: sideShape(
							beadPanel,
							role,
							"L",
							bead.code,
							outline,
							beadFaceWidth,
							DEFAULT_SASH_DEPTH
						),
					};
					const gasketColors = {
						inside: new THREE.Color(0x20252b),
						outside: new THREE.Color(0x20252b),
					};
					const beadRing = createSectionRing(
						{
							x0: bx.min - sashX,
							y0: by.min - sashY,
							w: bx.max - bx.min,
							h: by.max - by.min,
						},
						beadSides,
						role === "gasket" ? gasketMat! : frameMat!,
						`${role.toUpperCase()}:${cell.path}`,
						`${role}:${bead.code}`,
						role === "gasket" ? gasketColors : profileColors
					);
					sashGroup.add(beadRing);
				}
			}

			// Hardware Handle mounted dead-center on the actual visible interior face of the closing/lock stile
			const isDoorSash = sashNode.sashConfig === "door";
			const skipHandle =
				sashNode.handle === "none" ||
				(isDoorSash && sashNode.activeLeaf === false) ||
				(isSlidingSash && sashNode.slideFixed);
			if (!skipHandle) {
				const hinge = sashNode.hinge || "left";
				const slideDir = sashNode.slideDir || "right";
				const closingSide: "L" | "R" | "B" | "T" = isSlidingSash
					? slideDir === "right"
						? "L"
						: "R"
					: hinge === "right"
					? "L"
					: hinge === "top"
					? "B"
					: hinge === "bottom"
					? "T"
					: "R";
				const closingMesh = sashRing.children.find(
					(c): c is THREE.Mesh =>
						c instanceof THREE.Mesh && c.userData.part === closingSide
				);
				const localOccluders = structuralOccluders.map(
					(b) =>
						new THREE.Box3(
							new THREE.Vector3(b.min.x - sashX, b.min.y - sashY, b.min.z - sashZ),
							new THREE.Vector3(b.max.x - sashX, b.max.y - sashY, b.max.z - sashZ)
						)
				);
				const glassBox = {
					minX: glassMesh.position.x - glassW / 2,
					maxX: glassMesh.position.x + glassW / 2,
					minY: glassMesh.position.y - glassH / 2,
					maxY: glassMesh.position.y + glassH / 2,
				};
				const fallbackCenter =
					closingSide === "R"
						? sashW - sashShape.faceWidth / 2
						: sashShape.faceWidth / 2;
				const placed = closingMesh
					? measureClosingStilePlacement(
							closingMesh,
							closingSide,
							glassBox,
							localOccluders
					  )
					: {
							center: fallbackCenter,
							exteriorCenter: fallbackCenter,
							interiorZ: sectionDepthToWorldZ(
								sashShape.depth + sashShape.depthOffset
							),
							exteriorZ: sectionDepthToWorldZ(sashShape.depthOffset),
					  };
				const handleStyle: "casement" | "door" | "sliding" = isSlidingSash
					? "sliding"
					: isDoorSash
					? "door"
					: "casement";
				const leverSign = closingSide === "R" ? -1 : 1;
				const handleMesh = createArchitecturalHandle(
					handleStyle,
					leverSign,
					currentHardwareMat
				);
				let handleX =
					closingSide === "L" || closingSide === "R" ? placed.center : sashW / 2;
				let handleY = sashH / 2;
				let extHandleX =
					closingSide === "L" || closingSide === "R" ? placed.exteriorCenter : sashW / 2;
				let extHandleY = sashH / 2;
				if (!isSlidingSash && hinge === "top") {
					handleX = sashW / 2;
					handleY = placed.center;
					extHandleX = sashW / 2;
					extHandleY = placed.exteriorCenter;
					handleMesh.rotation.z = Math.PI / 2;
				} else if (!isSlidingSash && hinge === "bottom") {
					handleX = sashW / 2;
					handleY = placed.center;
					extHandleX = sashW / 2;
					extHandleY = placed.exteriorCenter;
					handleMesh.rotation.z = Math.PI;
				}
				handleMesh.position.set(handleX, handleY, placed.interiorZ);
				sashGroup.add(handleMesh);

				if (isDoorSash && !isSlidingSash) {
					// Flip leverSign because rotation.y = Math.PI negates local X, keeping exterior lever over the glass
					const extHandle = createArchitecturalHandle(
						"door",
						-leverSign,
						currentHardwareMat
					);
					extHandle.rotation.y = Math.PI;
					extHandle.position.set(extHandleX, extHandleY, placed.exteriorZ);
					sashGroup.add(extHandle);
				}
			}

			// Pivot/Slide setup for opening animation
			const hinge = sashNode.hinge || "left";
			const opening = sashNode.opening || "out";
			const pivotGroup = new THREE.Group();

			if (isSlidingSash) {
				pivotGroup.position.set(sashX, sashY, sashZ);
				sashGroup.position.set(0, 0, 0);
			} else if (hinge === "left") {
				pivotGroup.position.set(sashX, sashY, sashZ);
				sashGroup.position.set(0, 0, 0);
			} else if (hinge === "right") {
				pivotGroup.position.set(sashX + sashW, sashY, sashZ);
				sashGroup.position.set(-sashW, 0, 0);
			} else if (hinge === "top") {
				pivotGroup.position.set(sashX, sashY + sashH, sashZ);
				sashGroup.position.set(0, -sashH, 0);
			} else {
				pivotGroup.position.set(sashX, sashY, sashZ);
				sashGroup.position.set(0, 0, 0);
			}

			pivotGroup.add(sashGroup);
			rootGroup.add(pivotGroup);

			sashPivots.push({
				pivot: pivotGroup,
				hinge,
				opening,
				initialRotY: pivotGroup.rotation.y,
				initialRotX: pivotGroup.rotation.x,
				isSliding: isSlidingSash,
				slideFixed: Boolean(sashNode.slideFixed),
				slideDir: sashNode.slideDir || "right",
				slideTravel: sashW * 0.72,
				initialX: pivotGroup.position.x,
			});
			hudCells.push({
				idx: cellIdx,
				kind: "sash",
				x0: 0,
				y0: 0,
				x1: sashW,
				y1: sashH,
				interiorZ: sectionDepthToWorldZ(sashShape.depth + sashShape.depthOffset),
				exteriorZ: sectionDepthToWorldZ(sashShape.depthOffset),
				sashId: `S${hudSashCounter}`,
				sashGroup,
				sashFaceWidth: sashShape.faceWidth,
				gx0: glassMesh.position.x - glassW / 2,
				gy0: glassMesh.position.y - glassH / 2,
				gx1: glassMesh.position.x + glassW / 2,
				gy1: glassMesh.position.y + glassH / 2,
				isSliding: isSlidingSash,
				slideFixed: Boolean(sashNode.slideFixed),
				slideDir: sashNode.slideDir || "right",
				hinge,
				opening,
				isDoor: sashNode.sashConfig === "door",
				activeLeaf: sashNode.activeLeaf !== false,
				ghh: sashNode.ghh,
			});
		} else if (cell.node.type === "louver") {
			const xs = sectionSpan(cell.path, "louver", "h");
			const ys = sectionSpan(cell.path, "louver", "v");
			const left = cell.x === 0 ? frameSides.L.faceWidth : DEFAULT_BAR_WIDTH / 2;
			const right =
				cell.x + cell.w === design.width ? frameSides.R.faceWidth : DEFAULT_BAR_WIDTH / 2;
			const bottom = cell.y === 0 ? frameSides.B.faceWidth : DEFAULT_BAR_WIDTH / 2;
			const top =
				cell.y + cell.h === design.height ? frameSides.T.faceWidth : DEFAULT_BAR_WIDTH / 2;
			const isGlass = cell.node.bladeMaterial === "glass";
			const louverPiece = sectionPieces(cell.path, "louver")[0];
			const louverX = xs?.min ?? cell.x + left;
			const louverY = ys?.min ?? cell.y + bottom;
			const louverW = Math.max(1, xs ? xs.max - xs.min : cell.w - left - right);
			const louverH = Math.max(1, ys ? ys.max - ys.min : cell.h - bottom - top);
			const group = createLouverGroup(
				{
					x: louverX,
					y: louverY,
					width: louverW,
					height: louverH,
				},
				cell.node.blades,
				cell.path,
				isGlass ? glassMat! : frameMat!,
				SECTION_DEPTH_REFERENCE_MM,
				cell.node.bladeWidth,
				{
					materialType: isGlass ? "glass" : "metal",
					inside: profileInside,
					outside: profileOutside,
					selectedMaterial: isGlass ? selectedGlassMat! : selectedFrameMat!,
					thickness: louverPiece?.thickness || 4,
				}
			);
			for (const blade of group.children) interactiveMeshes.push(blade as THREE.Mesh);
			rootGroup.add(group);
			hudCells.push({
				idx: cellIdx,
				kind: "louver",
				x0: louverX,
				y0: louverY,
				x1: louverX + louverW,
				y1: louverY + louverH,
				interiorZ: sectionDepthToWorldZ(frameShape.depth + frameShape.depthOffset),
				exteriorZ: sectionDepthToWorldZ(frameShape.depthOffset),
			});
		} else {
			// Fixed glass uses its own pane and bead geometry.
			const paneAssembly = assemblyPane(cell.path);
			const glassPiece = findGlassPieceForCell(cell);
			const glassTransform = getGlassTransformForCell(cell, glassPiece);
			const glassPanel = panelFor(cell.path, "glass");
			const glassXSpan = sectionSpan(glassPanel, "glass", "h");
			const glassYSpan = sectionSpan(glassPanel, "glass", "v");
			const l = cell.x === 0 ? frameShape.faceWidth : DEFAULT_BAR_WIDTH / 2;
			const b = cell.y === 0 ? frameShape.faceWidth : DEFAULT_BAR_WIDTH / 2;
			const cellW = Math.max(
				10,
				paneAssembly?.width ??
					(glassXSpan ? glassXSpan.max - glassXSpan.min : cell.w - 2 * l)
			);
			const cellH = Math.max(
				10,
				paneAssembly?.height ??
					(glassYSpan ? glassYSpan.max - glassYSpan.min : cell.h - 2 * b)
			);
			const glassThickness = cell.node.fan
				? steelThickness(cell.node)
				: glassPiece?.thickness || GLASS_THICKNESS;
			const glassMesh = createGlassMesh(
				cellW,
				cellH,
				glassThickness,
				glassMat!,
				`GLASS:${cell.path}`,
				exhaustCut(cell.node, cellW, cellH),
				Boolean(cell.node.fan)
			);

			const beadOffsetDepth = Number(props.design.beadOffset?.depth ?? 23);
			const defaultGlassDepth = Math.max(14, beadOffsetDepth - glassThickness / 2);
			const effGlassDepth =
				glassTransform?.offsetDepth !== undefined && glassTransform.offsetDepth !== 0
					? glassTransform.offsetDepth
					: defaultGlassDepth;

			glassMesh.position.set(
				paneAssembly
					? paneAssembly.x + paneAssembly.width / 2
					: glassXSpan
					? (glassXSpan.min + glassXSpan.max) / 2
					: cell.x + cell.w / 2,
				paneAssembly
					? paneAssembly.y + paneAssembly.height / 2
					: glassYSpan
					? (glassYSpan.min + glassYSpan.max) / 2
					: cell.y + cell.h / 2,
				sectionDepthToWorldZ(effGlassDepth)
			);
			rootGroup.add(glassMesh);
			hudCells.push({
				idx: cellIdx,
				kind: "fixed",
				x0: glassMesh.position.x - cellW / 2,
				y0: glassMesh.position.y - cellH / 2,
				x1: glassMesh.position.x + cellW / 2,
				y1: glassMesh.position.y + cellH / 2,
				interiorZ: glassMesh.position.z - glassThickness / 2,
				exteriorZ: glassMesh.position.z + glassThickness / 2,
			});

			for (const role of ["bead", "gasket"]) {
				const beadPanel = panelFor(cell.path, role);
				const bead = sectionPieces(beadPanel, role)[0];
				const bx = sectionSpan(beadPanel, role, "h");
				const by = sectionSpan(beadPanel, role, "v");
				if (!bead || !bx || !by) continue;
				const outline = profileOutlines.value[bead.code];
				const beadFaceWidth = profileFaceWidth(bead.code, role, 12);
				const beadSides = {
					B: sideShape(
						beadPanel,
						role,
						"B",
						bead.code,
						outline,
						beadFaceWidth,
						DEFAULT_SASH_DEPTH
					),
					R: sideShape(
						beadPanel,
						role,
						"R",
						bead.code,
						outline,
						beadFaceWidth,
						DEFAULT_SASH_DEPTH
					),
					T: sideShape(
						beadPanel,
						role,
						"T",
						bead.code,
						outline,
						beadFaceWidth,
						DEFAULT_SASH_DEPTH
					),
					L: sideShape(
						beadPanel,
						role,
						"L",
						bead.code,
						outline,
						beadFaceWidth,
						DEFAULT_SASH_DEPTH
					),
				};
				const gasketColors = {
					inside: new THREE.Color(0x20252b),
					outside: new THREE.Color(0x20252b),
				};
				rootGroup.add(
					createSectionRing(
						{ x0: bx.min, y0: by.min, w: bx.max - bx.min, h: by.max - by.min },
						beadSides,
						role === "gasket" ? gasketMat! : frameMat!,
						`${role.toUpperCase()}:${cell.path}`,
						`${role}:${bead.code}`,
						role === "gasket" ? gasketColors : profileColors
					)
				);
			}
		}
	}

	for (const bar of grillMembers(design)) {
		const material = new THREE.MeshStandardMaterial({
			color: 0x616873,
			roughness: 0.5,
			metalness: 0.65,
		});
		const selected = material.clone();
		selected.emissive.set(0x2563eb);
		selected.emissiveIntensity = 0.3;
		const mesh = new THREE.Mesh(new THREE.BoxGeometry(bar.w, bar.h, bar.depth), material);
		mesh.position.set(bar.x + bar.w / 2, bar.y + bar.h / 2, sectionDepthToWorldZ(bar.offset));
		mesh.userData = {
			path: `GRILL:${bar.path}`,
			kind: "grill",
			normalMaterial: material,
			selectedMaterial: selected,
		};
		rootGroup.add(mesh);
		interactiveMeshes.push(mesh);
	}
	const frameInteriorZ = sectionDepthToWorldZ(frameShape.depth + frameShape.depthOffset);
	const frameExteriorZ = sectionDepthToWorldZ(frameShape.depthOffset);
	const bottomFaceWidth =
		frameCfg === "3-side" ? 0 : frameCfg === "3-side-threshold" ? 17 : frameShape.faceWidth;
	hudModel = {
		width: design.width,
		height: design.height,
		frameCfg,
		frameFaceWidth: frameShape.faceWidth,
		bottomFaceWidth,
		frameInteriorZ,
		frameExteriorZ,
		frameMidZ: (frameInteriorZ + frameExteriorZ) / 2,
		rootSplit: extractRootSplit(design),
		bars: hudBars,
		cells: hudCells,
	};
	updateSashOpeningAngles();
	highlightSelection();
	markShadowsDirty();
	// Frame camera on initial mount & once real section outlines arrive
	if (!hasFramedOnce) {
		setCameraPreset(activeCameraPreset.value);
		if (hasCompletedInitialOutlines) hasFramedOnce = true;
	}
	if (hasCompletedInitialOutlines) {
		finishModelLoad();
	}
	scheduleRender(3);
}

function panelFor(path: string, role: string): string {
	if (
		sectionCuts.value.some((cut) =>
			cut.pieces.some((piece) => piece.path === path && piece.role === role)
		)
	)
		return path;
	const members = assembly.value?.members ?? [];
	const exact = members.find((member) => member.path === path && member.role === role);
	if (exact) return exact.panel;
	// Sash glass, bead and gasket are cut on the sash panel (F1-S1), not the cell path (F1.0).
	// Fixed panes share panel F1, so they stay on the cell path and do not merge into one span.
	const sash = members.find((member) => member.path === path && member.role === "sash");
	if (sash) return sash.panel;
	if (role === "glass") {
		const pane = assembly.value?.panes?.find((p) => p.path === path);
		if (pane) return pane.panel;
	}
	return path;
}

function findGlassPieceForCell(cell: {
	path: string;
	x: number;
	y: number;
	w: number;
	h: number;
}): SectionPiece | undefined {
	const allGlass = sectionCuts.value
		.flatMap((c) => c.pieces)
		.filter((p) => p.kind === "glass" || p.role === "glass");
	if (!allGlass.length) return undefined;
	const exact = allGlass.find((piece) => piece.path === cell.path);
	if (exact) return exact;

	const pane = assemblyPane(cell.path);
	if (pane) {
		const match = allGlass.find((p) => {
			if (p.code && pane.glass && p.code !== pane.glass) return false;
			const mid = (p.start + p.end) / 2;
			return mid >= pane.x - 25 && mid <= pane.x + pane.width + 25;
		});
		if (match) return match;
	}

	const matchX = allGlass.find((p) => {
		const mid = (p.start + p.end) / 2;
		return mid >= cell.x - 15 && mid <= cell.x + cell.w + 15;
	});
	if (matchX) return matchX;

	const sashPanel = panelFor(cell.path, "sash");
	return allGlass.find((p) => p.panel === sashPanel || p.panel === "F1") ?? allGlass[0];
}

function getGlassTransformForCell(
	cell: { path: string },
	piece?: SectionPiece
): SectionPieceTransform | undefined {
	const sectionMap = props.design.sectionMap ?? {};

	if (sectionMap[`GLASS:${cell.path}`]) return sectionMap[`GLASS:${cell.path}`];
	if (sectionMap[cell.path]) return sectionMap[cell.path];

	if (piece) {
		const domain = glassDomainFromPiece(piece);
		if (domain) {
			const fit = fitGlassInDomain(piece.start, piece.end, piece.thickness, domain);
			return {
				offsetAlong: fit.offsetAlong,
				offsetDepth: fit.offsetDepth,
				rotation: 0,
				flipX: false,
				flipY: false,
			};
		}
		const canonKey = `${piece.role}:${piece.code}`;
		if (sectionMap[canonKey]) return canonicalTransformForPiece(piece, sectionMap[canonKey]);
		for (const k of Object.keys(sectionMap)) {
			if (k.endsWith(`:${canonKey}`)) return sectionMap[k];
		}
		if (sectionMap[piece.role]) return sectionMap[piece.role];
	}

	for (const k of Object.keys(sectionMap)) {
		if (k.startsWith("glass:") || k.endsWith(":glass") || k === "glass") {
			return sectionMap[k];
		}
	}

	if (piece) {
		return defaultTransformForPiece(piece, null);
	}

	return undefined;
}

function highlightSelection() {
	if (!frameMat || !selectedFrameMat || !glassMat || !selectedGlassMat || !gasketMat) return;
	const sel = dragOverCell.value ? `GLASS:${dragOverCell.value}` : props.selectedPath || "";
	for (const mesh of interactiveMeshes) {
		const path = String(mesh.userData.path || "");
		const kind = String(mesh.userData.kind || "");
		const selected =
			sel === "FRAME" || sel === "F1"
				? path === "FRAME"
				: sel.startsWith("GLASS:")
				? path === sel
				: kind !== "glass" && path === sel;
		if (mesh.userData.normalMaterial)
			mesh.material = selected
				? mesh.userData.selectedMaterial
				: mesh.userData.normalMaterial;
		else if (kind === "glass") mesh.material = selected ? selectedGlassMat : glassMat;
		else if (kind === "gasket") mesh.material = gasketMat;
		else mesh.material = selected ? selectedFrameMat : frameMat;
	}
	scheduleRender(2);
}

// ---------------------------------------------------------------------------
// Sash Opening Angle Synchronization
// ---------------------------------------------------------------------------

function updateSashOpeningAngles() {
	const deg = animatedOpenAngle;
	const rad = THREE.MathUtils.degToRad(deg);
	const slideFrac = deg / 45;

	for (const sp of sashPivots) {
		if (sp.isSliding) {
			if (!sp.slideFixed && sp.initialX !== undefined && sp.slideTravel) {
				sp.pivot.position.x =
					sp.initialX + slideFrac * sp.slideTravel * (sp.slideDir === "left" ? -1 : 1);
			}
			continue;
		}
		if (sp.opening === "none") {
			sp.pivot.rotation.y = sp.initialRotY;
			sp.pivot.rotation.x = sp.initialRotX;
			continue;
		}
		const outward = sp.opening !== "in";
		if (sp.hinge === "left") {
			sp.pivot.rotation.y = sp.initialRotY + (outward ? -rad : rad);
		} else if (sp.hinge === "right") {
			sp.pivot.rotation.y = sp.initialRotY + (outward ? rad : -rad);
		} else if (sp.hinge === "top") {
			sp.pivot.rotation.x = sp.initialRotX + (outward ? -rad : rad);
		} else if (sp.hinge === "bottom") {
			sp.pivot.rotation.x = sp.initialRotX + (outward ? rad : -rad);
		}
	}
	markShadowsDirty();
}

watch(openAngle, () => scheduleRender(2));

// ---------------------------------------------------------------------------
// Camera Presets
// ---------------------------------------------------------------------------

interface CamOrbitAnim {
	startAzimuth: number;
	deltaAzimuth: number;
	startY: number;
	targetY: number;
	startDist: number;
	targetDist: number;
	startTarget: THREE.Vector3;
	endTarget: THREE.Vector3;
	t0: number;
	durMs: number;
}
let camOrbitAnim: CamOrbitAnim | null = null;
let skipNextSideWatch = false;

function setCameraPreset(preset: "iso" | "front" | "exterior" | "mitre", animate = false) {
	activeCameraPreset.value = preset;
	if (!camera || !controls) return;

	// Always frame the actual assembled model, rather than a guessed canvas
	// scale.  This prevents a deep section profile from making a 1:1 window
	// appear as an edge-on strip.
	const root = scene?.getObjectByName("window-root");
	const bounds = root ? new THREE.Box3().setFromObject(root) : new THREE.Box3();
	const center = bounds.isEmpty()
		? new THREE.Vector3(props.design.width / 2, props.design.height / 2, 0)
		: bounds.getCenter(new THREE.Vector3());
	const size = bounds.isEmpty()
		? new THREE.Vector3(props.design.width, props.design.height, 80)
		: bounds.getSize(new THREE.Vector3());
	const aspect = Math.max(
		0.1,
		stageEl.value?.clientWidth && stageEl.value?.clientHeight
			? stageEl.value.clientWidth / stageEl.value.clientHeight
			: 1
	);
	const hudPad = computeOuterDimOffset(size.x, size.y) + 55;
	const fitHeight = Math.max(
		size.y * 1.38,
		size.y + hudPad * 2,
		(size.x * 1.38) / aspect,
		(size.x + hudPad * 2) / aspect
	);
	const frontDistance = fitHeight / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)));
	camera.aspect = aspect;
	camera.near = Math.max(8, frontDistance * 0.025);
	camera.far = Math.max(6000, frontDistance * 10);
	controls.maxDistance = Math.max(15000, frontDistance * 4);
	camera.updateProjectionMatrix();

	let target = center.clone();
	let destPos = new THREE.Vector3(center.x, center.y, center.z - frontDistance);

	if (preset === "iso") {
		destPos.set(
			center.x + frontDistance * 0.55,
			center.y + frontDistance * 0.34,
			center.z + frontDistance * 0.92
		);
	} else if (preset === "front") {
		destPos.set(center.x, center.y, center.z - frontDistance);
	} else if (preset === "exterior") {
		destPos.set(center.x, center.y, center.z + frontDistance);
	} else if (preset === "mitre") {
		const frameFace = Math.max(
			20,
			size.x > 0 ? Math.min(size.x, size.y) * 0.06 : DEFAULT_FRAME_WIDTH
		);
		target.set(bounds.min.x + frameFace, bounds.max.y - frameFace, center.z);
		destPos.set(target.x + frameFace * 5, target.y - frameFace * 4, target.z + frameFace * 9);
	}

	if (animate && typeof performance !== "undefined") {
		const curOff = camera.position.clone().sub(controls.target);
		const endOff = destPos.clone().sub(target);
		const startDist = Math.max(1, Math.hypot(curOff.x, curOff.z));
		const targetDist = Math.max(1, Math.hypot(endOff.x, endOff.z));
		const startAzimuth = Math.atan2(curOff.x, curOff.z);
		const targetAzimuth = Math.atan2(endOff.x, endOff.z);
		let deltaAzimuth = targetAzimuth - startAzimuth;
		while (deltaAzimuth > Math.PI) deltaAzimuth -= Math.PI * 2;
		while (deltaAzimuth < -Math.PI) deltaAzimuth += Math.PI * 2;
		if (Math.abs(Math.abs(deltaAzimuth) - Math.PI) < 0.02) {
			deltaAzimuth = preset === "exterior" ? Math.PI : -Math.PI;
		}
		camOrbitAnim = {
			startAzimuth,
			deltaAzimuth,
			startY: curOff.y,
			targetY: endOff.y,
			startDist,
			targetDist,
			startTarget: controls.target.clone(),
			endTarget: target.clone(),
			t0: performance.now(),
			durMs: 280,
		};
		scheduleRender(2);
		return;
	}

	camOrbitAnim = null;
	controls.target.copy(target);
	camera.position.copy(destPos);
	camera.lookAt(target);
	controls.update();
	scheduleRender(2);
}

function resetCam() {
	if (props.side !== "inside") {
		skipNextSideWatch = true;
		emit("update:side", "inside");
	}
	setCameraPreset("front", true);
}

watch(
	() => props.side,
	(nextSide) => {
		if (skipNextSideWatch) {
			skipNextSideWatch = false;
			return;
		}
		if (isOrbitInteracting) return;
		setCameraPreset(nextSide === "outside" ? "exterior" : "front", true);
	}
);

watch(
	() => props.sashesOpen,
	(open) => {
		openAngle.value = open ? 45 : 0;
	}
);

defineExpose({ resetCam });

// ---------------------------------------------------------------------------
// Interactive Object Selection (Raycaster)
// ---------------------------------------------------------------------------

function onStageClick(e: MouseEvent) {
	if (!stageEl.value || !camera || !scene) return;

	// Ignore drag releases
	const dx = e.clientX - pointerDownPos.x;
	const dy = e.clientY - pointerDownPos.y;
	if (Math.hypot(dx, dy) > 6) return;

	const rect = stageEl.value.getBoundingClientRect();
	mouseVec.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
	mouseVec.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

	raycaster.setFromCamera(mouseVec, camera);
	const hits = raycaster.intersectObjects(interactiveMeshes, false);

	if (hits.length > 0) {
		const hit = pickWindowHit(hits)!;
		const path = (hit.object.userData?.path as string) || "";
		if (path) {
			emit("select", path);
			return;
		}
	}
	emit("select", "");
}

function onPointerDown(e: PointerEvent) {
	camOrbitAnim = null;
	pointerDownPos = { x: e.clientX, y: e.clientY };
	scheduleRender(2);
}

function parseDragPayload(e: DragEvent): { kind: string; id: string } | null {
	const raw =
		e.dataTransfer?.getData("application/json") ||
		e.dataTransfer?.getData("text/plain") ||
		(window as unknown as { __fenDragPayload?: string }).__fenDragPayload;
	if (!raw) return null;
	try {
		const parsed = JSON.parse(raw);
		if (parsed && typeof parsed.kind === "string" && typeof parsed.id === "string")
			return parsed;
	} catch {
		// ignore malformed payload
	}
	return null;
}

function peekWindowDragKind(): string | null {
	const raw = (window as unknown as { __fenDragPayload?: string }).__fenDragPayload;
	if (!raw) return null;
	try {
		const parsed = JSON.parse(raw);
		return typeof parsed?.kind === "string" ? parsed.kind : null;
	} catch {
		return null;
	}
}

function hitDropTarget(
	clientX: number,
	clientY: number
): { cellPath: string; emptySpace: boolean } {
	const cells = layoutGeom(props.design).cells;
	const validPaths = new Set(cells.map((c) => c.path));
	const fallbackCell = cells[0]?.path || "F1";
	if (stageEl.value && camera && scene) {
		const rect = stageEl.value.getBoundingClientRect();
		if (rect.width > 0 && rect.height > 0) {
			mouseVec.x = ((clientX - rect.left) / rect.width) * 2 - 1;
			mouseVec.y = -((clientY - rect.top) / rect.height) * 2 + 1;
			raycaster.setFromCamera(mouseVec, camera);

			const hits = raycaster.intersectObjects(interactiveMeshes, false);
			for (const hit of hits) {
				const rawPath = String(hit.object.userData?.path || "");
				const cellPath = rawPath.replace(/^(GLASS|BEAD|GASKET|GRILL):/, "");
				if (validPaths.has(cellPath)) return { cellPath, emptySpace: false };
			}

			// Fallback: intersect window plane z = 0 in scene coordinates, accounting for rootGroup mirror (x -> W - x)
			const plane = new THREE.Plane(new THREE.Vector3(0, 0, 1), 0);
			const pt = new THREE.Vector3();
			const hitPlane = raycaster.ray.intersectPlane(plane, pt);
			const dx = props.design.width - pt.x;
			const dy = pt.y;
			const insideWindowBounds =
				Boolean(hitPlane) &&
				dx >= 0 &&
				dx <= props.design.width &&
				dy >= 0 &&
				dy <= props.design.height;

			if (hits.length === 0 && !insideWindowBounds) {
				return { cellPath: "", emptySpace: true };
			}

			if (hitPlane) {
				const inside = cells.find(
					(c) => dx >= c.x && dx <= c.x + c.w && dy >= c.y && dy <= c.y + c.h
				);
				if (inside) return { cellPath: inside.path, emptySpace: false };
				let nearest = fallbackCell;
				let bestD = Infinity;
				for (const c of cells) {
					const cx = c.x + c.w / 2;
					const cy = c.y + c.h / 2;
					const d = Math.hypot(dx - cx, dy - cy);
					if (d < bestD) {
						bestD = d;
						nearest = c.path;
					}
				}
				return { cellPath: nearest, emptySpace: false };
			}
		}
	}
	return { cellPath: fallbackCell, emptySpace: false };
}

function onDragOver(e: DragEvent) {
	e.preventDefault();
	if (e.dataTransfer) e.dataTransfer.dropEffect = "copy";
	const target = hitDropTarget(e.clientX, e.clientY);
	const nextCell = target.emptySpace ? null : target.cellPath;
	const nextEmpty = target.emptySpace && peekWindowDragKind() !== "info";
	const changed = dragOverCell.value !== nextCell;
	dragOverCell.value = nextCell;
	dragOverEmpty.value = nextEmpty;
	if (changed) highlightSelection();
}

function onDragLeave(e: DragEvent) {
	const nextTarget = e.relatedTarget as Node | null;
	if (nextTarget && stageEl.value?.contains(nextTarget)) return;
	const changed = dragOverCell.value !== null;
	dragOverCell.value = null;
	dragOverEmpty.value = false;
	if (changed) highlightSelection();
}

function onDrop(e: DragEvent) {
	e.preventDefault();
	e.stopPropagation();
	const target = hitDropTarget(e.clientX, e.clientY);
	dragOverCell.value = null;
	dragOverEmpty.value = false;
	highlightSelection();
	const payload = parseDragPayload(e);
	(window as unknown as { __fenDragPayload?: string }).__fenDragPayload = undefined;
	if (payload)
		emit("drop-tool", {
			...payload,
			cellPath: target.cellPath,
			replaceDesign: target.emptySpace,
		});
}

// ---------------------------------------------------------------------------
// Three.js Lifecycle & Animation Loop
// ---------------------------------------------------------------------------

function initThree() {
	if (!canvasEl.value || !stageEl.value) return;
	if (!checkWebGL()) {
		webGLSupported.value = false;
		return;
	}

	const width = stageEl.value.clientWidth || 800;
	const height = stageEl.value.clientHeight || 600;

	scene = new THREE.Scene();
	scene.background = new THREE.Color(0xf8fafc);

	camera = new THREE.PerspectiveCamera(38, width / height, 0.1, 20000);

	try {
		renderer = new THREE.WebGLRenderer({
			canvas: canvasEl.value,
			antialias: true,
			alpha: true,
			logarithmicDepthBuffer: false,
			powerPreference: "high-performance",
		});
		renderer.setSize(width, height, false);
		renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
		renderer.shadowMap.enabled = true;
		renderer.shadowMap.autoUpdate = false;
		renderer.shadowMap.needsUpdate = true;
		renderer.shadowMap.type = THREE.PCFSoftShadowMap;
		renderer.toneMapping = THREE.ACESFilmicToneMapping;
		renderer.toneMappingExposure = 1.0;
	} catch {
		webGLSupported.value = false;
		return;
	}

	controls = new OrbitControls(camera, renderer.domElement);
	controls.enableDamping = true;
	controls.dampingFactor = 0.35;
	controls.rotateSpeed = 1.2;
	controls.zoomSpeed = 1.5;
	controls.panSpeed = 1.2;
	controls.screenSpacePanning = true;
	controls.maxDistance = 15000;
	controls.minDistance = 50;
	controls.addEventListener("start", () => {
		isOrbitInteracting = true;
		camOrbitAnim = null;
		scheduleRender(2);
	});
	controls.addEventListener("change", () => {
		scheduleRender(2);
	});
	controls.addEventListener("end", () => {
		isOrbitInteracting = false;
		scheduleRender(4);
	});

	// Studio Lighting Setup
	const pmrem = new THREE.PMREMGenerator(renderer);
	roomEnv = new RoomEnvironment();
	envRenderTarget = pmrem.fromScene(roomEnv, 0.04);
	scene.environment = envRenderTarget.texture;
	(scene as unknown as { environmentIntensity?: number }).environmentIntensity = 0.85;
	pmrem.dispose();

	const ambientLight = new THREE.AmbientLight(0xffffff, 0.15);
	scene.add(ambientLight);

	dirLight1 = new THREE.DirectionalLight(0xffffff, 1.6);
	dirLight1.position.set(1200, 2000, 2400);
	dirLight1.castShadow = true;
	dirLight1.shadow.mapSize.width = 2048;
	dirLight1.shadow.mapSize.height = 2048;
	scene.add(dirLight1);

	const dirLight2 = new THREE.DirectionalLight(0xe0f2fe, 0.4);
	dirLight2.position.set(-1400, 800, -1800);
	scene.add(dirLight2);

	const hemiLight = new THREE.HemisphereLight(0xffffff, 0x64748b, 0.25);
	scene.add(hemiLight);

	setCameraPreset(props.side === "outside" ? "exterior" : "front");
	hasFramedOnce = true;
	if (!store.seriesVersion) rebuild3DWindow();

	stageEl.value.addEventListener("pointerdown", onPointerDown);

	let lastCommittedW = width;
	let lastCommittedH = height;

	const animate = () => {
		animFrameId = null;
		if (isUnmounted) return;

		isInAnimateTick = true;
		let keepAnimating = false;
		try {
			// Keep geometry static and ease only pivot transforms.
			const target = openAngle.value;
			if (Math.abs(animatedOpenAngle - target) > 0.05) {
				animatedOpenAngle += (target - animatedOpenAngle) * 0.18;
				updateSashOpeningAngles();
				keepAnimating = true;
			} else if (animatedOpenAngle !== target) {
				animatedOpenAngle = target;
				updateSashOpeningAngles();
				keepAnimating = true;
			}
			if (camOrbitAnim && camera && controls) {
				const t = Math.min(1, (performance.now() - camOrbitAnim.t0) / camOrbitAnim.durMs);
				const e = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
				const az = camOrbitAnim.startAzimuth + camOrbitAnim.deltaAzimuth * e;
				const dist =
					camOrbitAnim.startDist +
					(camOrbitAnim.targetDist - camOrbitAnim.startDist) * e;
				const oy = camOrbitAnim.startY + (camOrbitAnim.targetY - camOrbitAnim.startY) * e;
				const curTarget = camOrbitAnim.startTarget.clone().lerp(camOrbitAnim.endTarget, e);
				controls.target.copy(curTarget);
				camera.position.set(
					curTarget.x + dist * Math.sin(az),
					curTarget.y + oy,
					curTarget.z + dist * Math.cos(az)
				);
				camera.lookAt(curTarget);
				if (t >= 1) camOrbitAnim = null;
				keepAnimating = true;
			} else if (controls?.update()) {
				keepAnimating = true;
			}
			if (!camOrbitAnim && camera && controls) {
				const nextSide: "inside" | "outside" =
					camera.position.z - controls.target.z >= 0 ? "outside" : "inside";
				if (nextSide !== props.side) {
					skipNextSideWatch = true;
					emit("update:side", nextSide);
				}
			}
			if (camera && controls) {
				const dist = Math.max(1, camera.position.distanceTo(controls.target));
				const near = Math.max(8, dist * 0.025);
				const far = Math.max(6000, dist * 10);
				if (
					Math.abs(camera.near - near) > near * 0.2 ||
					Math.abs(camera.far - far) > far * 0.2
				) {
					camera.near = near;
					camera.far = far;
					camera.updateProjectionMatrix();
					pendingRenderFrames = Math.max(pendingRenderFrames, 1);
				}
			}
			if ((keepAnimating || pendingRenderFrames > 0) && renderer && scene && camera) {
				renderer.render(scene, camera);
				if (hudCanvasEl.value) {
					const hudRoot = scene.getObjectByName("window-root");
					const vw = stageEl.value?.clientWidth || lastCommittedW;
					const vh = stageEl.value?.clientHeight || lastCommittedH;
					if (sceneReady.value && hudModel && hudRoot && vw > 0 && vh > 0) {
						hudOverlay.render(
							hudCanvasEl.value,
							hudModel,
							hudRoot,
							camera,
							controls?.target.z ?? 0,
							vw,
							vh
						);
					} else {
						hudOverlay.clear(hudCanvasEl.value);
					}
				}
				if (pendingRenderFrames > 0) pendingRenderFrames--;
			}
		} finally {
			isInAnimateTick = false;
		}
		if (
			!isUnmounted &&
			(keepAnimating || isOrbitInteracting || pendingRenderFrames > 0) &&
			animFrameId === null
		) {
			animFrameId = requestAnimationFrame(animate);
		}
	};
	renderTick = animate;
	scheduleRender(3);

	resizeObserver = new ResizeObserver(() => {
		if (!stageEl.value || !renderer || !camera) return;
		const w = stageEl.value.clientWidth;
		const h = stageEl.value.clientHeight;
		if (w <= 0 || h <= 0) return;
		// Update projection immediately so proportions stay exact while drawer width animates,
		// and defer WebGL backbuffer reallocation until resize settles to avoid animation stutter.
		camera.aspect = w / h;
		camera.updateProjectionMatrix();
		scheduleRender(2);
		clearTimeout(resizeTimer);
		resizeTimer = setTimeout(() => {
			if (isUnmounted || !stageEl.value || !renderer || !camera) return;
			const fw = stageEl.value.clientWidth;
			const fh = stageEl.value.clientHeight;
			if (fw > 0 && fh > 0 && (fw !== lastCommittedW || fh !== lastCommittedH)) {
				lastCommittedW = fw;
				lastCommittedH = fh;
				renderer.setSize(fw, fh, false);
				scheduleRender(2);
			}
		}, 140);
	});
	resizeObserver.observe(stageEl.value);
}

onMounted(() => {
	beginModelLoad();
	initThree();
	loadOutlines(true);
});

onBeforeUnmount(() => {
	isUnmounted = true;
	hudModel = null;
	if (hudCanvasEl.value) hudOverlay.clear(hudCanvasEl.value);
	outlineRequest++;
	clearTimeout(resizeTimer);
	stageEl.value?.removeEventListener("pointerdown", onPointerDown);
});

onUnmounted(() => {
	isUnmounted = true;
	hudModel = null;
	if (hudCanvasEl.value) hudOverlay.clear(hudCanvasEl.value);
	outlineRequest++;
	clearTimeout(rebuildTimer);
	clearTimeout(outlineTimer);
	clearTimeout(revealTimer);
	clearTimeout(resizeTimer);
	renderTick = null;
	if (animFrameId !== null) cancelAnimationFrame(animFrameId);
	animFrameId = null;
	stageEl.value?.removeEventListener("pointerdown", onPointerDown);
	resizeObserver?.disconnect();

	const root = scene?.getObjectByName("window-root");
	if (root) disposeWindowObject(root);
	for (const material of [
		frameMat,
		selectedFrameMat,
		glassMat,
		selectedGlassMat,
		gasketMat,
		hardwareMat,
	]) {
		material?.dispose();
	}
	frameMat = selectedFrameMat = glassMat = selectedGlassMat = gasketMat = hardwareMat = null;
	if (scene) scene.environment = null;
	envRenderTarget?.dispose();
	envRenderTarget = null;
	roomEnv?.dispose();
	roomEnv = null;
	dirLight1?.shadow.map?.dispose();
	dirLight1 = null;
	controls?.dispose();
	controls = null;
	renderer?.dispose();
	renderer = null;
	scene = null;
	camera = null;
	disposeV2Textures();

	for (const geom of geometryCache.values()) {
		geom.dispose();
	}
	geometryCache.clear();
});

// Watchers for reactive updates
watch(
	() => props.design,
	() => {
		loadOutlinesDebounced();
	},
	{ deep: true }
);

watch(
	() => [props.design?.sectionMap, props.design?.beadOffset],
	() => rebuildSceneDebounced(),
	{ deep: true }
);

watch(
	() => [props.finishColor, props.outsideFinishColor],
	() => rebuildSceneDebounced()
);

watch(
	() => props.selectedPath,
	() => highlightSelection()
);

watch(
	() => store.seriesVersion,
	() => loadOutlines(true)
);

watch(sceneReady, (ready) => {
	if (ready) {
		scheduleRender(2);
	} else if (hudCanvasEl.value) {
		hudOverlay.clear(hudCanvasEl.value);
	}
});
</script>

<style scoped>
canvas {
	touch-action: none;
}

.window3d-canvas-reveal {
	transition: opacity 0.7s ease-in-out, filter 0.7s ease-in-out, transform 0.7s ease-in-out;
}

.window3d-canvas-reveal.is-initial-loading,
.window3d-canvas-reveal.is-loading {
	will-change: opacity, filter, transform;
}

.window3d-canvas-reveal.is-initial-loading {
	opacity: 0;
	filter: blur(8px);
	transform: scale(0.985);
}

.window3d-canvas-reveal.is-loading {
	opacity: 0.35;
	filter: blur(10px);
	transform: scale(0.99);
}

.window3d-canvas-reveal.is-ready {
	opacity: 1;
	filter: blur(0px);
	transform: scale(1);
}

.window3d-loader-overlay {
	background-color: rgba(248, 250, 252, 0.72);
	transition: opacity 0.7s ease-in-out, backdrop-filter 0.7s ease-in-out,
		visibility 0.7s ease-in-out;
}

.window3d-loader-overlay.is-loading {
	opacity: 1;
	backdrop-filter: blur(10px);
	visibility: visible;
	pointer-events: auto;
}

.window3d-loader-overlay.is-ready {
	opacity: 0;
	backdrop-filter: blur(0px);
	visibility: hidden;
	pointer-events: none;
}

.window3d-hud-canvas {
	transition: opacity 0.35s ease-in-out;
}

.window3d-hud-canvas.is-loading {
	opacity: 0;
}

.window3d-hud-canvas.is-ready {
	opacity: 1;
}

@media (prefers-reduced-motion: reduce) {
	.window3d-canvas-reveal,
	.window3d-loader-overlay,
	.window3d-hud-canvas {
		transition: none;
	}
}
</style>
