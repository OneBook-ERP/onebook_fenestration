import * as THREE from "three";
import { describe, expect, it, vi } from "vitest";
import {
  computeOuterDimOffset,
  extractRootSplit,
  Window3dHudOverlay,
  type Window3dHudModel,
} from "./window3dHud";

function makeRootGroup(width: number, height: number) {
  const root = new THREE.Group();
  root.scale.x = -1;
  root.position.x = width;
  root.updateWorldMatrix(true, true);
  return root;
}

function makeCamera(
  width: number,
  height: number,
  side: "inside" | "outside" = "inside"
) {
  const cam = new THREE.PerspectiveCamera(38, 1, 10, 10000);
  cam.position.set(width / 2, height / 2, side === "inside" ? -2400 : 2400);
  cam.lookAt(width / 2, height / 2, 0);
  cam.updateMatrixWorld();
  return cam;
}

function baseFixedModel(
  overrides: Partial<Window3dHudModel> = {}
): Window3dHudModel {
  return {
    width: 1200,
    height: 1200,
    frameCfg: "4-side",
    frameFaceWidth: 42,
    frameInteriorZ: 10,
    frameExteriorZ: 70,
    frameMidZ: 40,
    rootSplit: null,
    bars: [],
    cells: [
      {
        idx: 0,
        kind: "fixed",
        x0: 42,
        y0: 42,
        x1: 1158,
        y1: 1158,
        interiorZ: 30,
        exteriorZ: 46,
      },
    ],
    ...overrides,
  };
}

describe("Window3dHudOverlay", () => {
  it("projects outer W/H measurements, F1 badge, and pane circle onto screen coordinates matching Inside view", () => {
    const hud = new Window3dHudOverlay();
    const root = makeRootGroup(1200, 1200);
    const cam = makeCamera(1200, 1200, "inside");
    const proj = hud.buildProjection(baseFixedModel(), root, cam, 40, 800, 800);

    const hLabel = proj.labels.find((l) => l.t === "1200" && l.x < 250);
    const wLabel = proj.labels.find((l) => l.t === "1200" && l.y > 600);
    const f1Label = proj.labels.find((l) => l.t === "F1");
    const p1Label = proj.labels.find((l) => l.t === "1" && l.round);

    expect(hLabel).toBeDefined();
    expect(wLabel).toBeDefined();
    expect(f1Label).toBeDefined();
    expect(p1Label).toBeDefined();
    expect(f1Label!.x).toBeGreaterThan(400);
    expect(f1Label!.y).toBeGreaterThan(400);
    expect(proj.lines.filter((l) => l.bothArrows)).toHaveLength(2);
  });

  it("renders vertical and horizontal split bay measurements, bars, and normalized stops", () => {
    const hud = new Window3dHudOverlay();
    const root = makeRootGroup(1200, 1200);
    const cam = makeCamera(1200, 1200, "inside");

    const vProj = hud.buildProjection(
      baseFixedModel({
        rootSplit: { dir: "v", at: [600] },
        bars: [
          { id: "M1", dir: "v", x: 600, y: 600, interiorZ: 10, exteriorZ: 70 },
        ],
      }),
      root,
      cam,
      40,
      800,
      800
    );
    expect(vProj.labels.filter((l) => l.t === "600")).toHaveLength(2);
    expect(vProj.labels.some((l) => l.t === "M1")).toBe(true);
    expect(vProj.lines.filter((l) => l.bothArrows)).toHaveLength(4);

    const hProj = hud.buildProjection(
      baseFixedModel({
        rootSplit: { dir: "h", at: [1500, 450, -5] },
        bars: [
          { id: "T1", dir: "h", x: 600, y: 450, interiorZ: 10, exteriorZ: 70 },
        ],
      }),
      root,
      cam,
      40,
      800,
      800
    );
    expect(hProj.labels.some((l) => l.t === "450")).toBe(true);
    expect(hProj.labels.some((l) => l.t === "750")).toBe(true);
    expect(hProj.labels.some((l) => l.t === "T1")).toBe(true);
  });

  it("projects casement, passive door, sliding sashes, IN/OUT flip, 3-side threshold, and open pivot movement", () => {
    const hud = new Window3dHudOverlay();
    const root = makeRootGroup(1200, 1200);
    const pivot = new THREE.Group();
    pivot.position.set(42, 42, 0);
    const sashGroup = new THREE.Group();
    pivot.add(sashGroup);
    root.add(pivot);

    const pivot2 = new THREE.Group();
    pivot2.position.set(640, 42, 0);
    const sashGroup2 = new THREE.Group();
    pivot2.add(sashGroup2);
    root.add(pivot2);

    const sashGroup3 = new THREE.Group();
    root.add(sashGroup3);
    root.updateWorldMatrix(true, true);

    const model = baseFixedModel({
      frameCfg: "3-side",
      cells: [
        {
          idx: 0,
          kind: "sash",
          x0: 0,
          y0: 0,
          x1: 540,
          y1: 1116,
          interiorZ: 12,
          exteriorZ: 68,
          sashId: "S1",
          sashGroup,
          sashFaceWidth: 50,
          gx0: 50,
          gy0: 50,
          gx1: 490,
          gy1: 1066,
          hinge: "left",
          opening: "out",
          ghh: 732,
        },
        {
          idx: 1,
          kind: "sash",
          x0: 0,
          y0: 0,
          x1: 540,
          y1: 1116,
          interiorZ: 12,
          exteriorZ: 68,
          sashId: "S2",
          sashGroup: sashGroup2,
          isDoor: true,
          activeLeaf: false,
          opening: "in",
          hinge: "right",
        },
        {
          idx: 2,
          kind: "sash",
          x0: 0,
          y0: 0,
          x1: 400,
          y1: 900,
          interiorZ: 12,
          exteriorZ: 68,
          sashId: "S3",
          sashGroup: sashGroup3,
          isSliding: true,
          slideFixed: false,
          slideDir: "left",
        },
      ],
    });

    const inCam = makeCamera(1200, 1200, "inside");
    const inProj = hud.buildProjection(model, root, inCam, 40, 800, 800);
    expect(inProj.labels.some((l) => l.t === "S1")).toBe(true);
    expect(inProj.labels.filter((l) => l.t === "GHH = 732")).toHaveLength(1);
    expect(inProj.labels.some((l) => l.t === "OUT")).toBe(true);
    expect(inProj.labels.some((l) => l.t === "IN")).toBe(true);
    // 3-side threshold dashed floor line
    expect(inProj.lines.some((l) => l.stroke === "#64748b" && l.dash)).toBe(
      true
    );
    // Sliding directional arrow points toward -X for slideDir="left"
    const leftArrow = inProj.lines.find((l) => l.arrow)!;
    expect(leftArrow).toBeDefined();
    expect(leftArrow.a[0]).toBeGreaterThan(leftArrow.b[0]);

    // Separate S1/S2 world positions confirm unambiguous IN <-> OUT swap per sash
    const s1In = inProj.labels.find((l) => l.t === "S1")!;
    const s2In = inProj.labels.find((l) => l.t === "S2")!;
    const inOut = inProj.labels.find((l) => l.t === "OUT")!;
    const inIn = inProj.labels.find((l) => l.t === "IN")!;
    expect(s2In.x - s1In.x).toBeGreaterThan(150);
    expect(Math.abs(inOut.x - s1In.x)).toBeLessThan(10);
    expect(Math.abs(inIn.x - s2In.x)).toBeLessThan(10);

    const outCam = makeCamera(1200, 1200, "outside");
    const outProj = hud.buildProjection(model, root, outCam, 40, 800, 800);
    const s1BeforeX = s1In.x;
    const s1Out = outProj.labels.find((l) => l.t === "S1")!;
    const s2Out = outProj.labels.find((l) => l.t === "S2")!;
    const outIn = outProj.labels.find((l) => l.t === "IN")!;
    const outOut = outProj.labels.find((l) => l.t === "OUT")!;
    expect(Math.abs(s1Out.x - s2Out.x)).toBeGreaterThan(150);
    expect(Math.abs(outIn.x - s1Out.x)).toBeLessThan(10);
    expect(Math.abs(outOut.x - s2Out.x)).toBeLessThan(10);

    // Rotating open pivot shifts sash badge projection in 3D space
    pivot.rotation.y = Math.PI / 3;
    const openedProj = hud.buildProjection(model, root, inCam, 40, 800, 800);
    expect(openedProj.labels.find((l) => l.t === "S1")!.x).not.toBeCloseTo(
      s1BeforeX,
      1
    );
  });

  it("handles duplicate/all-filtered stops, fixed/right sliders, all hinge directions, door GHH defaults, and 3-side-threshold", () => {
    const hud = new Window3dHudOverlay();
    const root = makeRootGroup(3000, 1200);
    const cam = makeCamera(3000, 1200, "inside");
    cam.position.set(1500, 600, -5600);
    cam.lookAt(1500, 600, 0);
    cam.updateMatrixWorld();
    const sashGroup = new THREE.Group();
    root.add(sashGroup);
    root.updateWorldMatrix(true, true);

    // Duplicate & out-of-range split stops should deduplicate (<1mm) or suppress redundant full-span bays
    const dupProj = hud.buildProjection(
      baseFixedModel({
        width: 1200,
        height: 1200,
        rootSplit: { dir: "v", at: [600, 600.4] },
      }),
      makeRootGroup(1200, 1200),
      makeCamera(1200, 1200, "inside"),
      40,
      800,
      800
    );
    expect(dupProj.labels.some((l) => l.t === "0")).toBe(false);
    expect(dupProj.labels.filter((l) => l.t === "600")).toHaveLength(2);

    const noInteriorStops = hud.buildProjection(
      baseFixedModel({
        width: 1200,
        height: 1200,
        rootSplit: { dir: "v", at: [-10, 1500] },
      }),
      makeRootGroup(1200, 1200),
      makeCamera(1200, 1200, "inside"),
      40,
      800,
      800
    );
    expect(noInteriorStops.lines.filter((l) => l.bothArrows)).toHaveLength(2);

    // Large wide window scales outerOff cleanly (>= 255 for 3000mm span)
    expect(computeOuterDimOffset(3000, 1200)).toBeGreaterThanOrEqual(255);
    expect(computeOuterDimOffset(1200, 1200)).toBe(120);
    expect(computeOuterDimOffset(300, 300)).toBe(90);

    // Hinges (top/bottom/right), active door default GHH=1050, missing sashId, fixed slider crosshair, slideDir=right
    const multiProj = hud.buildProjection(
      baseFixedModel({
        width: 3000,
        height: 1200,
        frameCfg: "3-side-threshold",
        bottomFaceWidth: 17,
        cells: [
          {
            idx: 0,
            kind: "sash",
            x0: 0,
            y0: 0,
            x1: 500,
            y1: 1000,
            interiorZ: 12,
            exteriorZ: 68,
            sashGroup,
            hinge: "top",
            isDoor: true,
            activeLeaf: true,
          },
          {
            idx: 1,
            kind: "sash",
            x0: 0,
            y0: 0,
            x1: 500,
            y1: 1000,
            interiorZ: 12,
            exteriorZ: 68,
            sashGroup,
            hinge: "bottom",
          },
          {
            idx: 2,
            kind: "sash",
            x0: 0,
            y0: 0,
            x1: 500,
            y1: 1000,
            interiorZ: 12,
            exteriorZ: 68,
            sashGroup,
            isSliding: true,
            slideFixed: true,
          },
          {
            idx: 3,
            kind: "sash",
            x0: 0,
            y0: 0,
            x1: 500,
            y1: 1000,
            interiorZ: 12,
            exteriorZ: 68,
            sashGroup,
            isSliding: true,
            slideFixed: false,
            slideDir: "right",
          },
        ],
      }),
      root,
      cam,
      40,
      1000,
      800
    );
    expect(multiProj.labels.some((l) => l.t === "GHH = 1050")).toBe(true);
    expect(multiProj.labels.some((l) => l.t === "GHH = 732")).toBe(true);
    // 3-side-threshold has physical threshold -> no 3-side floor dashed line
    expect(multiProj.lines.some((l) => l.stroke === "#64748b")).toBe(false);
    // slideFixed draws 2 crosshair segments; slideDir="right" draws arrow a[0] < b[0]
    expect(
      multiProj.lines.filter((l) => l.stroke === "#1e293b" && !l.arrow)
    ).toHaveLength(2);
    const rightArrow = multiProj.lines.find((l) => l.arrow)!;
    expect(rightArrow.a[0]).toBeLessThan(rightArrow.b[0]);
    // top/bottom swing triangles emit 2 dashed lines each meeting exact apex points (y=1000 top, y=0 bottom)
    const swingLines = multiProj.lines.filter(
      (l) => l.stroke === "#334155" && l.dash
    );
    expect(swingLines).toHaveLength(4);
    expect(
      swingLines.filter((l) => l.a[1] === 1000 || l.b[1] === 1000)
    ).toHaveLength(4);
    expect(swingLines.some((l) => l.b[0] === 250 && l.b[1] === 1000)).toBe(
      true
    );
    expect(swingLines.some((l) => l.b[0] === 250 && l.b[1] === 0)).toBe(true);
  });

  it("handles near-plane clipping with active 2D context, short segments, DPR clamping, resize reallocation, and offscreen culling", () => {
    const hud = new Window3dHudOverlay();
    const root = makeRootGroup(400, 300);

    // Degenerate zero dimensions safely return empty projection
    const cam = makeCamera(400, 300, "inside");
    expect(
      hud.buildProjection(baseFixedModel({ width: 0 }), root, cam, 40, 800, 800)
    ).toEqual({
      lines: [],
      labels: [],
    });

    // Camera sitting at midplane clips outer dimension lines across nearLimit with real 2D context (finite coords, no NaN)
    const closeCam = new THREE.PerspectiveCamera(38, 1, 50, 2000);
    closeCam.position.set(200, 150, 40);
    closeCam.lookAt(200, 150, 200);
    closeCam.updateMatrixWorld();

    const nullCanvas = document.createElement("canvas");
    vi.spyOn(nullCanvas, "getContext").mockReturnValue(null);
    expect(() =>
      hud.render(
        nullCanvas,
        baseFixedModel({ width: 400, height: 300 }),
        root,
        closeCam,
        40,
        800,
        600
      )
    ).not.toThrow();

    const lineMoves: Array<[number, number]> = [];
    const arrowMoves: number[] = [];
    const fakeCtx = {
      setTransform: vi.fn(),
      clearRect: vi.fn(),
      save: vi.fn(),
      restore: vi.fn(),
      setLineDash: vi.fn(),
      beginPath: vi.fn(),
      moveTo: vi.fn((x: number, y: number) => {
        expect(Number.isFinite(x + y)).toBe(true);
        lineMoves.push([x, y]);
      }),
      lineTo: vi.fn((x: number, y: number) => {
        expect(Number.isFinite(x + y)).toBe(true);
      }),
      closePath: vi.fn(() => arrowMoves.push(1)),
      stroke: vi.fn(),
      fill: vi.fn(),
      arc: vi.fn(),
      fillRect: vi.fn(),
      strokeRect: vi.fn(),
      fillText: vi.fn(),
      measureText: vi.fn(() => ({ width: 30 })),
    };

    const origDpr = window.devicePixelRatio;
    Object.defineProperty(window, "devicePixelRatio", {
      configurable: true,
      value: 3,
    });
    try {
      const canvas = document.createElement("canvas");
      vi.spyOn(canvas, "getContext").mockReturnValue(fakeCtx as never);

      // Before any draw, clear() is a no-op because hasInk is false
      hud.clear(canvas);
      expect(fakeCtx.clearRect).not.toHaveBeenCalled();

      // DPR 3 clamps to MAX_HUD_DPR = 2; dashed 3-side threshold + bothArrows lines execute drawArrowHead
      const dashModel = baseFixedModel({
        width: 400,
        height: 300,
        frameCfg: "3-side",
      });
      hud.render(canvas, dashModel, root, cam, 40, 600, 500);
      expect(canvas.width).toBe(1200);
      expect(canvas.height).toBe(1000);
      expect(fakeCtx.setLineDash).toHaveBeenCalledWith([6, 4]);
      expect(arrowMoves.length).toBeGreaterThan(0);

      // Re-rendering at the exact same size does not reallocate backing canvas width
      const widthSetter = vi.spyOn(canvas, "width", "set");
      hud.render(canvas, dashModel, root, cam, 40, 600, 500);
      expect(widthSetter).not.toHaveBeenCalled();

      // Viewport resize reallocates backing canvas width
      hud.render(canvas, dashModel, root, cam, 40, 700, 500);
      expect(canvas.width).toBe(1400);

      // Near-plane partial line clipping with real 2D context stays finite and suppresses clipped-end arrowhead
      arrowMoves.length = 0;
      const clipCam = new THREE.PerspectiveCamera(38, 1, 20, 2000);
      clipCam.position.set(390, 150, 40);
      clipCam.lookAt(0, 150, 40);
      clipCam.updateMatrixWorld();
      hud.render(
        canvas,
        baseFixedModel({ width: 400, height: 300, cells: [] }),
        root,
        clipCam,
        40,
        600,
        500
      );
      expect(lineMoves.length).toBeGreaterThan(0);
      // Height line is completely behind clipCam; Width line has only its unclipped end in front -> 1 arrowhead
      expect(arrowMoves).toHaveLength(1);

      // Tiny viewport (<16px projected lines) skips drawing arrowheads
      arrowMoves.length = 0;
      const farCam = new THREE.PerspectiveCamera(38, 1, 10, 50000);
      farCam.position.set(200, 150, -30000);
      farCam.lookAt(200, 150, 40);
      farCam.updateMatrixWorld();
      hud.render(canvas, dashModel, root, farCam, 40, 20, 20);
      expect(arrowMoves).toHaveLength(0);

      // Offscreen pan culls out-of-bounds labels cleanly
      const offCam = makeCamera(400, 300, "inside");
      offCam.position.set(5000, 5000, -1000);
      offCam.lookAt(5000, 5000, 40);
      const offProj = hud.buildProjection(
        dashModel,
        root,
        offCam,
        40,
        600,
        500
      );
      expect(offProj.labels).toHaveLength(0);

      // Subsequent clear resets hasInk and invokes clearRect once
      fakeCtx.clearRect.mockClear();
      hud.clear(canvas);
      expect(fakeCtx.clearRect).toHaveBeenCalledTimes(1);
      hud.clear(canvas);
      expect(fakeCtx.clearRect).toHaveBeenCalledTimes(1);
    } finally {
      Object.defineProperty(window, "devicePixelRatio", {
        configurable: true,
        value: origDpr,
      });
    }
  });

  it("extracts rootSplit safely only for non-empty splits", () => {
    expect(
      extractRootSplit({
        width: 1000,
        height: 1000,
        root: { type: "fixed", glass: "6CTG" },
      })
    ).toBeNull();
    expect(
      extractRootSplit({
        width: 1200,
        height: 1200,
        root: { type: "split", dir: "v", at: [600], children: [] },
      })
    ).toEqual({ dir: "v", at: [600] });
  });
});
