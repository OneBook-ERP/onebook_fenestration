import * as THREE from "three";
import type { Design } from "@/design/types";

export interface HudLineSpec {
  a: [number, number, number];
  b: [number, number, number];
  stroke: string;
  lw: number;
  dash?: number[];
  arrow?: boolean;
  bothArrows?: boolean;
  matrix?: THREE.Matrix4;
}

export interface HudLabelSpec {
  x: number;
  y: number;
  t: string;
  round?: boolean;
  bg: string;
  fg: string;
  st: string;
}

export interface HudBarEntry {
  id: string;
  dir: "v" | "h";
  x: number;
  y: number;
  interiorZ: number;
  exteriorZ: number;
}

export interface HudCellEntry {
  idx: number;
  kind: "fixed" | "sash" | "louver";
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  interiorZ: number;
  exteriorZ: number;
  sashId?: string;
  sashGroup?: THREE.Group;
  sashFaceWidth?: number;
  gx0?: number;
  gy0?: number;
  gx1?: number;
  gy1?: number;
  isSliding?: boolean;
  slideFixed?: boolean;
  slideDir?: "left" | "right";
  hinge?: string;
  opening?: string;
  isDoor?: boolean;
  activeLeaf?: boolean;
  ghh?: number;
}

export interface Window3dHudModel {
  width: number;
  height: number;
  frameCfg: string;
  frameFaceWidth: number;
  bottomFaceWidth?: number;
  frameInteriorZ: number;
  frameExteriorZ: number;
  frameMidZ: number;
  rootSplit: { dir: "v" | "h"; at: number[] } | null;
  bars: HudBarEntry[];
  cells: HudCellEntry[];
}

export interface HudProjection {
  lines: HudLineSpec[];
  labels: HudLabelSpec[];
}

interface ProjectedPoint {
  x: number;
  y: number;
  viewZ: number;
}

const MAX_HUD_DPR = 2;

export class Window3dHudOverlay {
  private cachedW = 0;
  private cachedH = 0;
  private cachedDpr = 0;
  private hasInk = false;

  /** Project CAD measurements, split bays, bars, and panel badges into screen space. */
  buildProjection(
    model: Window3dHudModel,
    rootGroup: THREE.Object3D,
    camera: THREE.PerspectiveCamera,
    controlsTargetZ: number,
    viewportW: number,
    viewportH: number
  ): HudProjection {
    if (
      model.width <= 0 ||
      model.height <= 0 ||
      viewportW <= 0 ||
      viewportH <= 0
    ) {
      return { lines: [], labels: [] };
    }
    rootGroup.updateWorldMatrix(true, true);
    camera.updateMatrixWorld();
    const rootMat = rootGroup.matrixWorld;
    const camFacingInside = camera.position.z - controlsTargetZ < 0;
    const nearLimit = -(camera.near || 1) - 0.5;
    const lines: HudLineSpec[] = [];
    const labels: HudLabelSpec[] = [];

    const projectPoint = (
      pt: [number, number, number],
      mat: THREE.Matrix4
    ): ProjectedPoint | null => {
      const v = new THREE.Vector3(pt[0], pt[1], pt[2]).applyMatrix4(mat);
      const viewZ = v.clone().applyMatrix4(camera.matrixWorldInverse).z;
      if (viewZ >= nearLimit) return null;
      const ndc = v.project(camera);
      const sx = (ndc.x * 0.5 + 0.5) * viewportW;
      const sy = (-ndc.y * 0.5 + 0.5) * viewportH;
      if (!Number.isFinite(sx) || !Number.isFinite(sy)) return null;
      if (
        sx < -140 ||
        sx > viewportW + 140 ||
        sy < -140 ||
        sy > viewportH + 140
      )
        return null;
      return { x: sx, y: sy, viewZ };
    };

    const pushLabel = (
      pt: [number, number, number],
      mat: THREE.Matrix4,
      spec: Omit<HudLabelSpec, "x" | "y">
    ) => {
      const p = projectPoint(pt, mat);
      if (p) labels.push({ x: p.x, y: p.y, ...spec });
    };

    this.appendStructureOverlays(
      model,
      rootMat,
      camFacingInside,
      lines,
      pushLabel
    );
    this.appendDimensionOverlays(model, rootMat, lines, pushLabel);

    return { lines, labels };
  }

  /** Render the projected lines and badges onto a crisp 2D canvas layer. */
  render(
    canvas: HTMLCanvasElement,
    model: Window3dHudModel,
    rootGroup: THREE.Object3D,
    camera: THREE.PerspectiveCamera,
    controlsTargetZ: number,
    viewportW: number,
    viewportH: number
  ): void {
    const ctx =
      typeof canvas.getContext === "function" ? canvas.getContext("2d") : null;
    if (!ctx) return;
    const dpr = Math.min(
      (typeof window !== "undefined" && window.devicePixelRatio) || 1,
      MAX_HUD_DPR
    );
    const pw = Math.max(1, Math.round(viewportW * dpr));
    const ph = Math.max(1, Math.round(viewportH * dpr));
    if (this.cachedW !== pw || this.cachedH !== ph || this.cachedDpr !== dpr) {
      canvas.width = pw;
      canvas.height = ph;
      this.cachedW = pw;
      this.cachedH = ph;
      this.cachedDpr = dpr;
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const proj = this.buildProjection(
      model,
      rootGroup,
      camera,
      controlsTargetZ,
      viewportW,
      viewportH
    );
    const invCam = camera.matrixWorldInverse;
    const nearLimit = -(camera.near || 1) - 0.5;

    for (const line of proj.lines) {
      this.drawLine(ctx, line, camera, invCam, nearLimit, viewportW, viewportH);
    }
    ctx.font = '600 12px "Segoe UI", Arial, sans-serif';
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    for (const lb of proj.labels) {
      this.drawBadge(ctx, lb);
    }
    this.hasInk = proj.lines.length > 0 || proj.labels.length > 0;
  }

  /** Clear the HUD overlay without reallocating buffers. */
  clear(canvas: HTMLCanvasElement): void {
    if (!this.hasInk || canvas.width <= 0 || canvas.height <= 0) return;
    const ctx =
      typeof canvas.getContext === "function" ? canvas.getContext("2d") : null;
    if (!ctx) return;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    this.hasInk = false;
  }

  private appendStructureOverlays(
    model: Window3dHudModel,
    rootMat: THREE.Matrix4,
    camFacingInside: boolean,
    lines: HudLineSpec[],
    pushLabel: (
      pt: [number, number, number],
      mat: THREE.Matrix4,
      spec: Omit<HudLabelSpec, "x" | "y">
    ) => void
  ): void {
    const faceOffset = camFacingInside ? -4 : 4;
    if (model.frameCfg === "3-side") {
      lines.push({
        a: [0, 0, model.frameMidZ],
        b: [model.width, 0, model.frameMidZ],
        stroke: "#64748b",
        lw: 1.6,
        dash: [6, 4],
        matrix: rootMat,
      });
    }

    for (const bar of model.bars) {
      const barZ =
        (camFacingInside ? bar.interiorZ : bar.exteriorZ) + faceOffset;
      pushLabel([bar.x, bar.y, barZ], rootMat, {
        t: bar.id,
        bg: "#fff",
        fg: "#111",
        st: "#222",
      });
    }

    for (const cell of model.cells) {
      if (cell.kind === "sash" && cell.sashGroup) {
        this.appendSashOverlay(cell, camFacingInside, lines, pushLabel);
        continue;
      }
      const cellZ =
        (camFacingInside ? cell.interiorZ : cell.exteriorZ) + faceOffset;
      const cx = (cell.x0 + cell.x1) / 2;
      const cy = cell.y0 + (cell.y1 - cell.y0) * 0.6;
      pushLabel([cx, cy, cellZ], rootMat, {
        t: String(cell.idx + 1),
        round: true,
        bg: "#fff",
        fg: "#111",
        st: "#111",
      });
    }

    const f1Z =
      (camFacingInside ? model.frameInteriorZ : model.frameExteriorZ) +
      faceOffset;
    const f1X = Math.max(
      model.frameFaceWidth + 16,
      model.width - model.frameFaceWidth - 25
    );
    const f1Y = Math.min(
      model.height - 20,
      Math.max(25, (model.bottomFaceWidth ?? model.frameFaceWidth) + 18)
    );
    pushLabel([f1X, f1Y, f1Z], rootMat, {
      t: "F1",
      bg: "#fff",
      fg: "#111",
      st: "#222",
    });
  }

  private appendSashOverlay(
    cell: HudCellEntry,
    camFacingInside: boolean,
    lines: HudLineSpec[],
    pushLabel: (
      pt: [number, number, number],
      mat: THREE.Matrix4,
      spec: Omit<HudLabelSpec, "x" | "y">
    ) => void
  ): void {
    const mat = cell.sashGroup!.matrixWorld;
    const lblZ =
      (camFacingInside ? cell.interiorZ : cell.exteriorZ) +
      (camFacingInside ? -4 : 4);
    const gx0 = cell.gx0 ?? cell.x0;
    const gy0 = cell.gy0 ?? cell.y0;
    const gx1 = cell.gx1 ?? cell.x1;
    const gy1 = cell.gy1 ?? cell.y1;
    const mx = (cell.x0 + cell.x1) / 2;
    const my = (gy0 + gy1) / 2;
    const sh = cell.y1 - cell.y0;

    if (cell.isSliding) {
      if (cell.slideFixed) {
        lines.push(
          {
            a: [mx - 45, my, lblZ],
            b: [mx + 45, my, lblZ],
            stroke: "#1e293b",
            lw: 1.8,
            matrix: mat,
          },
          {
            a: [mx, my - 45, lblZ],
            b: [mx, my + 45, lblZ],
            stroke: "#1e293b",
            lw: 1.8,
            matrix: mat,
          }
        );
      } else {
        const gw = gx1 - gx0;
        const aX = cell.slideDir === "left" ? gx0 + gw * 0.72 : gx0 + gw * 0.28;
        const bX = cell.slideDir === "left" ? gx0 + gw * 0.28 : gx0 + gw * 0.72;
        lines.push({
          a: [aX, my, lblZ],
          b: [bX, my, lblZ],
          stroke: "#1e293b",
          lw: 1.8,
          arrow: true,
          matrix: mat,
        });
      }
    } else {
      this.appendSwingLines(
        cell.hinge || "left",
        gx0,
        gy0,
        gx1,
        gy1,
        lblZ,
        mat,
        lines
      );
      if (!cell.isDoor || cell.activeLeaf !== false) {
        pushLabel([mx, cell.y0 + sh * 0.44, lblZ], mat, {
          t: `GHH = ${cell.ghh ?? (cell.isDoor ? 1050 : 732)}`,
          bg: "#fff",
          fg: "#222",
          st: "#222",
        });
      }
      const isInward = cell.opening === "in";
      const dirLabel = isInward
        ? camFacingInside
          ? "IN"
          : "OUT"
        : camFacingInside
        ? "OUT"
        : "IN";
      pushLabel([mx, cell.y0 + sh * 0.32, lblZ], mat, {
        t: dirLabel,
        bg: "#e4f4fa",
        fg: "#3d8bb0",
        st: "#5aa6c9",
      });
    }

    const face = cell.sashFaceWidth ?? 44;
    if (cell.sashId) {
      pushLabel([mx, cell.y1 - face * 0.5, lblZ], mat, {
        t: cell.sashId,
        bg: "#fff",
        fg: "#111",
        st: "#222",
      });
    }
    pushLabel([mx, cell.y0 + sh * 0.6, lblZ], mat, {
      t: String(cell.idx + 1),
      round: true,
      bg: "#fff",
      fg: "#111",
      st: "#111",
    });
  }

  private appendSwingLines(
    hinge: string,
    gx0: number,
    gy0: number,
    gx1: number,
    gy1: number,
    z: number,
    mat: THREE.Matrix4,
    lines: HudLineSpec[]
  ): void {
    const midX = (gx0 + gx1) / 2;
    const midY = (gy0 + gy1) / 2;
    const dash = [5, 4];
    let pts: [
      [number, number, number],
      [number, number, number],
      [number, number, number]
    ];
    if (hinge === "right")
      pts = [
        [gx1, gy1, z],
        [gx0, midY, z],
        [gx1, gy0, z],
      ];
    else if (hinge === "top")
      pts = [
        [gx0, gy0, z],
        [midX, gy1, z],
        [gx1, gy0, z],
      ];
    else if (hinge === "bottom")
      pts = [
        [gx0, gy1, z],
        [midX, gy0, z],
        [gx1, gy1, z],
      ];
    else
      pts = [
        [gx0, gy1, z],
        [gx1, midY, z],
        [gx0, gy0, z],
      ];

    lines.push(
      { a: pts[0], b: pts[1], stroke: "#334155", lw: 1.2, dash, matrix: mat },
      { a: pts[1], b: pts[2], stroke: "#334155", lw: 1.2, dash, matrix: mat }
    );
  }

  private appendDimensionOverlays(
    model: Window3dHudModel,
    rootMat: THREE.Matrix4,
    lines: HudLineSpec[],
    pushLabel: (
      pt: [number, number, number],
      mat: THREE.Matrix4,
      spec: Omit<HudLabelSpec, "x" | "y">
    ) => void
  ): void {
    const W = model.width;
    const H = model.height;
    const z = model.frameMidZ;
    const outerOff = computeOuterDimOffset(W, H);
    const innerOff = Math.round(outerOff * 0.5);

    lines.push(
      {
        a: [-outerOff, 0, z],
        b: [-outerOff, H, z],
        stroke: "#777",
        lw: 1.2,
        bothArrows: true,
        matrix: rootMat,
      },
      {
        a: [0, -outerOff, z],
        b: [W, -outerOff, z],
        stroke: "#777",
        lw: 1.2,
        bothArrows: true,
        matrix: rootMat,
      }
    );
    pushLabel([-outerOff, H / 2, z], rootMat, {
      t: String(Math.round(H)),
      bg: "#fff",
      fg: "#222",
      st: "#dfe4ec",
    });
    pushLabel([W / 2, -outerOff, z], rootMat, {
      t: String(Math.round(W)),
      bg: "#fff",
      fg: "#222",
      st: "#dfe4ec",
    });

    if (!model.rootSplit) return;
    const limit = model.rootSplit.dir === "v" ? W : H;
    const stops = normalizedStops(model.rootSplit.at, limit);
    if (stops.length <= 2) return;
    for (let i = 0; i < stops.length - 1; i++) {
      const c0 = stops[i];
      const c1 = stops[i + 1];
      const mid = (c0 + c1) / 2;
      if (model.rootSplit.dir === "v") {
        lines.push({
          a: [c0, -innerOff, z],
          b: [c1, -innerOff, z],
          stroke: "#777",
          lw: 1.1,
          bothArrows: true,
          matrix: rootMat,
        });
        pushLabel([mid, -innerOff, z], rootMat, {
          t: String(Math.round(c1 - c0)),
          bg: "#fff",
          fg: "#333",
          st: "#dfe4ec",
        });
      } else {
        lines.push({
          a: [-innerOff, c0, z],
          b: [-innerOff, c1, z],
          stroke: "#777",
          lw: 1.1,
          bothArrows: true,
          matrix: rootMat,
        });
        pushLabel([-innerOff, mid, z], rootMat, {
          t: String(Math.round(c1 - c0)),
          bg: "#fff",
          fg: "#333",
          st: "#dfe4ec",
        });
      }
    }
  }

  private drawLine(
    ctx: CanvasRenderingContext2D,
    line: HudLineSpec,
    camera: THREE.PerspectiveCamera,
    invCam: THREE.Matrix4,
    nearLimit: number,
    viewportW: number,
    viewportH: number
  ): void {
    const mat = line.matrix ?? new THREE.Matrix4();
    const va = new THREE.Vector3(...line.a)
      .applyMatrix4(mat)
      .applyMatrix4(invCam);
    const vb = new THREE.Vector3(...line.b)
      .applyMatrix4(mat)
      .applyMatrix4(invCam);
    if (va.z >= nearLimit && vb.z >= nearLimit) return;
    const clippedA = va.z >= nearLimit;
    const clippedB = vb.z >= nearLimit;
    if (clippedA) va.lerp(vb, (nearLimit - va.z) / (vb.z - va.z));
    else if (clippedB) vb.lerp(va, (nearLimit - vb.z) / (va.z - vb.z));

    const pa = va.applyMatrix4(camera.projectionMatrix);
    const pb = vb.applyMatrix4(camera.projectionMatrix);
    const ax = (pa.x * 0.5 + 0.5) * viewportW;
    const ay = (-pa.y * 0.5 + 0.5) * viewportH;
    const bx = (pb.x * 0.5 + 0.5) * viewportW;
    const by = (-pb.y * 0.5 + 0.5) * viewportH;
    if (!Number.isFinite(ax + ay + bx + by)) return;

    ctx.save();
    if (line.dash) ctx.setLineDash(line.dash);
    ctx.strokeStyle = line.stroke;
    ctx.lineWidth = line.lw || 1.2;
    ctx.beginPath();
    ctx.moveTo(ax, ay);
    ctx.lineTo(bx, by);
    ctx.stroke();
    ctx.restore();

    const segLen = Math.hypot(bx - ax, by - ay);
    if (segLen < 16) return;
    if (line.bothArrows) {
      if (!clippedB) drawArrowHead(ctx, ax, ay, bx, by, line.stroke);
      if (!clippedA) drawArrowHead(ctx, bx, by, ax, ay, line.stroke);
    } else if (line.arrow && !clippedB) {
      drawArrowHead(ctx, ax, ay, bx, by, line.stroke);
    }
  }

  private drawBadge(ctx: CanvasRenderingContext2D, lb: HudLabelSpec): void {
    if (lb.round) {
      ctx.beginPath();
      ctx.arc(lb.x, lb.y, 12, 0, Math.PI * 2);
      ctx.fillStyle = lb.bg;
      ctx.fill();
      ctx.lineWidth = 1.2;
      ctx.strokeStyle = lb.st;
      ctx.stroke();
    } else {
      const tw = Math.max(26, ctx.measureText(lb.t).width + 14);
      const th = 22;
      ctx.fillStyle = lb.bg;
      ctx.strokeStyle = lb.st;
      ctx.lineWidth = 1.1;
      ctx.fillRect(lb.x - tw / 2, lb.y - th / 2, tw, th);
      ctx.strokeRect(lb.x - tw / 2, lb.y - th / 2, tw, th);
    }
    ctx.fillStyle = lb.fg;
    ctx.fillText(lb.t, lb.x, lb.y + 0.5);
  }
}

export function computeOuterDimOffset(width: number, height: number): number {
  const minSide = Math.min(width, height);
  const maxSide = Math.max(width, height);
  return Math.max(90, Math.round(Math.max(minSide * 0.1, maxSide * 0.085)));
}

export function extractRootSplit(
  design: Design
): { dir: "v" | "h"; at: number[] } | null {
  if (design.root.type !== "split" || !design.root.at?.length) return null;
  return { dir: design.root.dir, at: [...design.root.at] };
}

function normalizedStops(at: number[], limit: number): number[] {
  const pts = at
    .filter((n) => Number.isFinite(n) && n > 1 && n < limit - 1)
    .sort((a, b) => a - b);
  const deduped: number[] = [];
  for (const p of pts) {
    const prev = deduped.length ? deduped[deduped.length - 1] : 0;
    if (p - prev >= 1 && limit - p >= 1) deduped.push(p);
  }
  return [0, ...deduped, limit];
}

function drawArrowHead(
  ctx: CanvasRenderingContext2D,
  x0: number,
  y0: number,
  x1: number,
  y1: number,
  color: string
): void {
  const ang = Math.atan2(y1 - y0, x1 - x0);
  const sz = 7;
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x1 - sz * Math.cos(ang - 0.45), y1 - sz * Math.sin(ang - 0.45));
  ctx.lineTo(x1 - sz * Math.cos(ang + 0.45), y1 - sz * Math.sin(ang + 0.45));
  ctx.closePath();
  ctx.fill();
}
