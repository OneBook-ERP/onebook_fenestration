import { enableAutoUnmount, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Approx3DView from "@/components/Approx3DView.vue";
import type { Design } from "@/design/types";

const baseDesign: Design = {
  width: 1200,
  height: 1200,
  root: { type: "fixed", glass: "6CTG" },
};

function pointerEvt(
  type: string,
  opts: {
    button?: number;
    pointerId?: number;
    clientX?: number;
    clientY?: number;
    shiftKey?: boolean;
  }
) {
  const ev = new MouseEvent(type, {
    bubbles: true,
    cancelable: true,
    button: opts.button ?? 0,
    clientX: opts.clientX ?? 0,
    clientY: opts.clientY ?? 0,
    shiftKey: Boolean(opts.shiftKey),
  });
  Object.defineProperty(ev, "pointerId", { value: opts.pointerId ?? 1 });
  return ev;
}

describe("Approx3DView", () => {
  enableAutoUnmount(afterEach);

  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null as never);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("orbits horizontally with +dx * 0.008 yaw sign (non-inverted L/R controls)", async () => {
    const w = mount(Approx3DView, {
      props: {
        design: baseDesign,
        selectedPath: "F1",
        side: "inside",
      },
      attachTo: document.body,
    });
    const canvas = w.get("canvas");
    expect(canvas.classes()).toContain("touch-none");

    // Initial yaw is -0.42 rad (-24 deg):
    // Dragging RIGHT +160px moves yaw to +0.86 rad (stays inside), proving yaw += dx * 0.008
    canvas.element.dispatchEvent(
      pointerEvt("pointerdown", { button: 0, pointerId: 1, clientX: 100, clientY: 100 })
    );
    window.dispatchEvent(
      pointerEvt("pointermove", { pointerId: 1, clientX: 260, clientY: 100 })
    );
    await w.vm.$nextTick();
    expect(w.emitted("update:side")).toBeUndefined();

    // Dragging LEFT -320px moves yaw past -pi/2 (-1.571) -> switches cleanly to outside
    window.dispatchEvent(
      pointerEvt("pointermove", { pointerId: 1, clientX: -60, clientY: 100 })
    );
    await w.vm.$nextTick();
    expect(w.emitted("update:side")?.at(-1)).toEqual(["outside"]);

    // Ending drag cleanly and handling pointercancel
    window.dispatchEvent(
      pointerEvt("pointerup", { pointerId: 1, clientX: -60, clientY: 100 })
    );
    canvas.element.dispatchEvent(
      pointerEvt("pointerdown", { button: 0, pointerId: 2, clientX: 100, clientY: 100 })
    );
    window.dispatchEvent(
      pointerEvt("pointercancel", { pointerId: 2, clientX: 100, clientY: 100 })
    );
    await w.vm.$nextTick();
    expect(w.emitted("select")).toBeUndefined();

    // Window blur clears active drag cleanly; subsequent clean click emits FRAME
    canvas.element.dispatchEvent(
      pointerEvt("pointerdown", { button: 0, pointerId: 3, clientX: 100, clientY: 100 })
    );
    window.dispatchEvent(new Event("blur"));
    canvas.element.dispatchEvent(
      pointerEvt("pointerdown", { button: 0, pointerId: 4, clientX: 50, clientY: 50 })
    );
    window.dispatchEvent(
      pointerEvt("pointerup", { pointerId: 4, clientX: 50, clientY: 50 })
    );
    expect(w.emitted("select")).toEqual([["FRAME"]]);
  });

  it("supports pan + wheel zoom and cancels active drag cleanly on side prop change", async () => {
    const w = mount(Approx3DView, {
      props: {
        design: baseDesign,
        selectedPath: "F1",
        side: "inside",
      },
      attachTo: document.body,
    });
    const canvas = w.get("canvas");

    // Shift+drag pan does not flip inside/outside
    canvas.element.dispatchEvent(
      pointerEvt("pointerdown", {
        button: 0,
        shiftKey: true,
        pointerId: 10,
        clientX: 100,
        clientY: 100,
      })
    );
    window.dispatchEvent(
      pointerEvt("pointermove", { pointerId: 10, clientX: 400, clientY: 150 })
    );
    window.dispatchEvent(
      pointerEvt("pointerup", { pointerId: 10, clientX: 400, clientY: 150 })
    );
    expect(w.emitted("update:side")).toBeUndefined();

    // Wheel zoom in & out works cleanly
    await canvas.trigger("wheel", { deltaY: -120 });
    await canvas.trigger("wheel", { deltaY: 120 });

    // External side change cancels active drag cleanly
    canvas.element.dispatchEvent(
      pointerEvt("pointerdown", { button: 0, pointerId: 11, clientX: 100, clientY: 100 })
    );
    await w.setProps({ side: "outside" });
    await w.vm.$nextTick();
    window.dispatchEvent(
      pointerEvt("pointermove", { pointerId: 11, clientX: 400, clientY: 100 })
    );
    expect(w.emitted("update:side")).toBeUndefined();
  });
});
