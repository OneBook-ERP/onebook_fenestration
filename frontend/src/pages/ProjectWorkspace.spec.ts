import { flushPromises, mount } from "@vue/test-utils";
import { toast } from "frappe-ui";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import { routes } from "@/router";
import {
  copyDesign,
  deleteDesign,
  getProjectFlow,
  quoteStatus,
  saveDesignOrder,
  updateProjectDefaults,
} from "@/api";
import DesignFilterDrawer from "@/components/workspace/DesignFilterDrawer.vue";
import DesignOrderModal from "@/components/workspace/DesignOrderModal.vue";
import ProjectDefaultsDialog from "@/components/workspace/ProjectDefaultsDialog.vue";
import ProjectWorkspace from "./ProjectWorkspace.vue";

vi.mock("@/api", async (orig) => ({
  ...(await orig<object>()),
  quoteStatus: vi.fn().mockResolvedValue({ quotation: null }),
  getProjectFlow: vi.fn().mockResolvedValue(null),
  saveDesignOrder: vi.fn().mockResolvedValue({ ok: true, updated: 2 }),
  updateProjectDefaults: vi.fn().mockResolvedValue({ ok: true }),
  getWorkspacePipeline: vi
    .fn()
    .mockResolvedValue({ stats: {}, items: [], pending_orders: [] }),
  materialTree: vi.fn().mockResolvedValue({
    project: { name: "FP-2026-00001", project_title: "Villa Rose" },
    warehouses: [
      { name: "Main Warehouse - OF", warehouse_name: "Main Warehouse" },
    ],
    default_warehouse: "Main Warehouse - OF",
    windows: [],
    summary: { profiles: [], glass: [], hardware: [] },
    problems: [],
  }),
  copyDesign: vi.fn(),
  deleteDesign: vi.fn().mockResolvedValue({}),
}));
const svg = vi.hoisted(
  () =>
    '<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>'
);
const emptyMode = vi.hoisted(() => ({ designs: false, noSeries: false }));
vi.mock("frappe-ui", async (orig) => {
  const { fakeUseList } = await import("@/test-utils");
  const defaultList = fakeUseList({
    "Fenestration Project": [
      {
        name: "FP-2026-00001",
        project_title: "Villa Rose",
        default_series_version: "CS400-V01",
        customer: "CUST-1",
        transport_charges: 0,
        quotation: null,
      },
    ],
    "Fenestration Glass": [
      { name: "6CTG", glass_code: "6CTG", glass_name: "6 mm clear TG", thickness_mm: 6 },
      { name: "5TGT", glass_code: "5TGT", glass_name: "5 mm tinted TG", thickness_mm: 5 },
    ],
    "Profile Finish": [
      { name: "RAL9016", finish_name: "White", finish_type: "Powder Coat", color: "#f4f4f4" },
      { name: "GREY", finish_name: "Grey", finish_type: "Powder Coat", color: "#8a8f98" },
    ],
    Supplier: [
      { name: "Hilux Toughened Glass", supplier_name: "Hilux Toughened Glass", supplier_group: "Glass" },
    ],
    Customer: [{ name: "CUST-1", customer_name: "Acme Corp" }],
    "Window Design": [
      {
        name: "WD-1",
        design_ref: "W01",
        qty: 260,
        series_version: "CS400-V01",
        area_sqft: 12.013,
        window_kg: 10.5,
        error_count: 1,
        warning_count: 0,
        design_svg: svg,
        floor: "1st Floor",
        location: "Hall",
        finish: "RAL9016",
        design_json: JSON.stringify({
          width: 1000,
          height: 1000,
          root: {
            type: "split",
            dir: "v",
            at: [500],
            children: [
              { type: "sash", glass: "6CTG" },
              { type: "sash", glass: "6CTG" },
            ],
          },
        }),
        unit_price: 16380.72,
        line_total: 4258987.2,
        pricing_json: JSON.stringify({ priced_on: "2026-10-30T10:15:00" }),
      },
      {
        name: "WD-2",
        design_ref: "W02",
        qty: 60,
        series_version: "CS400-V01",
        area_sqft: 8,
        window_kg: 5,
        error_count: 0,
        warning_count: 0,
        design_svg: "",
        floor: "",
        location: "",
        finish: "",
        design_json: JSON.stringify({
          width: 1000,
          height: 1000,
          root: { type: "fixed", glass: "Tinted" },
        }),
        unit_price: null,
        line_total: 90000,
        pricing_json: "",
      },
    ],
  });
  const noSeriesList = fakeUseList({
    "Fenestration Project": [
      {
        name: "FP-2026-00001",
        project_title: "Villa Rose",
        default_series_version: "",
        customer: "CUST-1",
        transport_charges: 0,
        quotation: null,
      },
    ],
    "Fenestration Glass": [
      { name: "6CTG", glass_code: "6CTG", glass_name: "6 mm clear TG", thickness_mm: 6 },
      { name: "5TGT", glass_code: "5TGT", glass_name: "5 mm tinted TG", thickness_mm: 5 },
    ],
    "Profile Finish": [
      { name: "RAL9016", finish_name: "White", finish_type: "Powder Coat", color: "#f4f4f4" },
      { name: "GREY", finish_name: "Grey", finish_type: "Powder Coat", color: "#8a8f98" },
    ],
    Supplier: [
      { name: "Hilux Toughened Glass", supplier_name: "Hilux Toughened Glass", supplier_group: "Glass" },
    ],
    Customer: [{ name: "CUST-1", customer_name: "Acme Corp" }],
    "Window Design": [],
  });
  return {
    ...(await orig<object>()),
    toast: { success: vi.fn(), error: vi.fn() },
    useList: (opts: { doctype: string; filters?: Record<string, unknown> }) => {
      if (emptyMode.designs && opts.doctype === "Window Design") {
        return noSeriesList(opts);
      }
      if (emptyMode.noSeries && opts.doctype === "Fenestration Project") {
        return noSeriesList(opts);
      }
      return defaultList(opts);
    },
  };
});

beforeEach(() => {
  vi.mocked(quoteStatus).mockReset();
  vi.mocked(quoteStatus).mockResolvedValue({ quotation: null });
  vi.mocked(getProjectFlow).mockReset();
  vi.mocked(getProjectFlow).mockResolvedValue(null as never);
});

async function setup(query = "") {
  const router = createRouter({
    history: createMemoryHistory("/fenestration"),
    routes,
  });
  router.push("/projects/FP-2026-00001" + query);
  await router.isReady();
  const w = mount(ProjectWorkspace, {
    props: { project: "FP-2026-00001" },
    global: { plugins: [router] },
  });
  await flushPromises();
  return { w, router };
}

describe("ProjectWorkspace", () => {
  it("renders cards and totals", async () => {
    const { w } = await setup();
    const cards = w.findAll('[data-testid="design-card"]');
    expect(cards).toHaveLength(2);
    expect(w.text()).toContain("Villa Rose");
    expect(cards[0].text()).toContain("W01 · 2-sash casement");
    expect(cards[0].text()).toContain("1000 × 1000 mm");
    const placement = cards[0].get('[data-testid="design-card-placement"]');
    expect(placement.text()).toContain("Floor: 1st Floor");
    expect(placement.text()).toContain("Location: Hall");
    expect(
      cards[1].find('[data-testid="design-card-placement"]').exists()
    ).toBe(false);
  });

  it("shows card line totals and the project value", async () => {
    const { w } = await setup();
    const cards = w.findAll('[data-testid="design-card"]');
    expect(cards[0].text()).toContain("₹42,58,987.20");
    expect(cards[1].text()).toContain("₹90,000.00");
  });

  it("draws the thumbnail as a data-URI image", async () => {
    const { w } = await setup();
    const img = w.get('[data-testid="design-card"] img');
    expect(img.attributes("src")).toMatch(/^data:image\/svg\+xml/);
    expect(img.attributes("alt")).toBe("Elevation of W01");
  });

  it("New design opens a blank canvas directly without a template menu", async () => {
    const { w, router } = await setup();
    await w.get('[data-testid="new-design"]').trigger("click");
    await flushPromises();
    expect(document.body.querySelectorAll('[role="menuitem"]')).toHaveLength(0);
    await vi.waitFor(
      () =>
        expect(router.currentRoute.value.fullPath).toBe(
          "/projects/FP-2026-00001/designs/new?series_version=CS400-V01&template=blank"
        ),
      { timeout: 5000 }
    );
  });
  it("Duplicate copies the design and routes to the copy", async () => {
    vi.mocked(copyDesign).mockResolvedValue("WD-9");
    const { w, router } = await setup();
    await w.get('[data-testid="duplicate-design"]').trigger("click");
    expect(copyDesign).toHaveBeenCalledWith("WD-1");
    await vi.waitFor(
      () =>
        expect(router.currentRoute.value.fullPath).toBe(
          "/projects/FP-2026-00001/designs/WD-9"
        ),
      { timeout: 5000 }
    );
  });
  it("Duplicate is disabled while the copy is pending", async () => {
    let resolve!: (v: string) => void;
    vi.mocked(copyDesign).mockReturnValue(
      new Promise<string>((r) => (resolve = r))
    );
    const { w } = await setup();
    const btn = w.get('[data-testid="duplicate-design"]');
    await btn.trigger("click");
    expect(btn.attributes("disabled")).toBeDefined();
    resolve("WD-9");
    await flushPromises();
  });
  it("a failed navigation after copy is not reported as Copy failed", async () => {
    vi.mocked(toast.error).mockClear();
    vi.mocked(copyDesign).mockResolvedValue("WD-9");
    const { w, router } = await setup();
    vi.spyOn(router, "push").mockRejectedValue(new Error("nav"));
    await w.get('[data-testid="duplicate-design"]').trigger("click");
    await flushPromises();
    expect(toast.error).not.toHaveBeenCalledWith("Copy failed");
    expect(toast.error).not.toHaveBeenCalledWith("nav");
    expect(toast.error).toHaveBeenCalledWith(
      "Copied as WD-9, but could not open it"
    );
  });
  it("New design button matches FormControl size md and aligns evenly", async () => {
    const { w } = await setup();
    const root = w.element as HTMLElement;
    expect(root.classList).toContain("flex");
    expect(root.classList).toContain("min-h-full");
    expect(root.classList).toContain("flex-col");
    const tabpanel = w.get('[role="tabpanel"]');
    expect(tabpanel.classes()).toContain("flex-1");
    expect(tabpanel.classes()).toContain("flex-col");

    const btn = w.get('[data-testid="new-design"]');
    expect(btn.classes()).toContain("h-8");
    expect(btn.classes()).toContain("whitespace-nowrap");
    expect(btn.classes()).not.toContain("min-h-9");
    const searchInput = w.get('input[aria-label="Search designs"]');
    expect(searchInput.classes()).toContain("h-8");
  });
  it("centers empty state and omits design grid when there are no designs", async () => {
    emptyMode.designs = true;
    try {
      const { w: wWithSeries } = await setup();
      const emptyState = wWithSeries.get('[data-testid="designs-empty-state"]');
      expect(emptyState.text()).toContain("No designs yet.");
      expect(emptyState.classes()).toContain("flex-1");
      expect(emptyState.classes()).toContain("items-center");
      expect(emptyState.classes()).toContain("justify-center");
      expect(wWithSeries.find('[data-testid="design-card"]').exists()).toBe(
        false
      );
      expect(wWithSeries.find('[data-testid="designs-grid"]').exists()).toBe(
        false
      );
      expect(
        wWithSeries
          .get('input[aria-label="Search designs"]')
          .attributes("disabled")
      ).toBeDefined();
      expect(
        wWithSeries.get('[data-testid="new-design"]').attributes("disabled")
      ).toBeUndefined();
      wWithSeries.unmount();
    } finally {
      emptyMode.designs = false;
    }

    emptyMode.designs = true;
    emptyMode.noSeries = true;
    try {
      const { w } = await setup();
      const btn = w.get('[data-testid="new-design"]');
      expect(btn.attributes("disabled")).toBeUndefined();
      w.unmount();
    } finally {
      emptyMode.designs = false;
      emptyMode.noSeries = false;
    }

    const { w: w2 } = await setup();
    const searchInput = w2.get('input[aria-label="Search designs"]');
    await searchInput.setValue("nonexistent-design-xyz");
    await flushPromises();
    const noMatch = w2.get('[data-testid="designs-no-match"]');
    expect(noMatch.classes()).toContain("flex-1");
    expect(noMatch.text()).toContain("No designs match.");
    expect(w2.find('[data-testid="design-card"]').exists()).toBe(false);
    await noMatch.get("button").trigger("click");
    await flushPromises();
    expect((searchInput.element as HTMLInputElement).value).toBe("");
    expect(w2.findAll('[data-testid="design-card"]').length).toBeGreaterThan(0);
    w2.unmount();
  });
  it("Duplicate shows a toast on error and re-enables", async () => {
    vi.mocked(copyDesign).mockRejectedValue(new Error("boom"));
    const { w } = await setup();
    const btn = w.get('[data-testid="duplicate-design"]');
    await btn.trigger("click");
    await flushPromises();
    expect(toast.error).toHaveBeenCalledWith("boom");
    expect(btn.attributes("disabled")).toBeUndefined();
  });
  it("clicking Delete prompts confirmation and deletes design on confirm", async () => {
    vi.mocked(deleteDesign).mockResolvedValue({});
    vi.mocked(toast.success).mockClear();
    const { w } = await setup();
    const deleteBtns = w.findAll('[data-testid="delete-design"]');
    expect(deleteBtns.length).toBeGreaterThan(0);
    await deleteBtns[0].trigger("click");
    await flushPromises();

    const confirmBtn = document.body.querySelector(
      '[data-testid="confirm-delete-design"]'
    ) as HTMLButtonElement;
    expect(confirmBtn).toBeTruthy();
    confirmBtn.click();
    await flushPromises();

    expect(deleteDesign).toHaveBeenCalledWith("WD-1");
    expect(toast.success).toHaveBeenCalledWith("Deleted W01");
  });
  it("Delete shows toast error when deletion fails", async () => {
    vi.mocked(deleteDesign).mockRejectedValue(new Error("Cannot delete"));
    vi.mocked(toast.error).mockClear();
    const { w } = await setup();
    await w.findAll('[data-testid="delete-design"]')[0].trigger("click");
    await flushPromises();

    const confirmBtn = document.body.querySelector(
      '[data-testid="confirm-delete-design"]'
    ) as HTMLButtonElement;
    expect(confirmBtn).toBeTruthy();
    confirmBtn.click();
    await flushPromises();

    expect(toast.error).toHaveBeenCalledWith("Cannot delete");
  });
  it("search filters cards case-insensitively", async () => {
    const { w } = await setup();
    await w.get('input[aria-label="Search designs"]').setValue("w02");
    expect(w.findAll('[data-testid="design-card"]')).toHaveLength(1);
    await w.get('input[aria-label="Search designs"]').setValue("hall");
    expect(w.findAll('[data-testid="design-card"]')).toHaveLength(1);
    expect(w.text()).toContain("W01 · ");
    await w.get('input[aria-label="Search designs"]').setValue("1st floor");
    expect(w.findAll('[data-testid="design-card"]')).toHaveLength(1);
    expect(w.text()).toContain("W01 · ");
  });
  it("Edit design is a frappe-ui button link to the designer", async () => {
    const { w } = await setup();
    const edit = w.get(
      '[data-testid="design-card"] [data-testid="edit-design"]'
    );
    expect(edit.text()).toBe("Edit design");
    expect(edit.attributes("href")).toBe(
      "/fenestration/projects/FP-2026-00001/designs/WD-1"
    );
    expect(edit.classes().join(" ")).not.toContain("text-ink-blue-3");
    expect(edit.classes().join(" ")).toMatch(/bg-surface|border/);
  });
  it("shows the quote panel and the price stamp on stamped cards only", async () => {
    const { w } = await setup();
    await w.findAll('[role="tab"]')[1].trigger("click");
    await flushPromises();
    expect(w.text()).toContain("Create quotation");
    await w.findAll('[role="tab"]')[0].trigger("click");
    await flushPromises();
    const cards = w.findAll('[data-testid="design-card"]');
    expect(cards[0].text()).toContain("Priced 30 Oct 2026");
    expect(cards[1].text()).not.toContain("Priced");
  });

  describe("tabs", () => {
    it("labels, enabled tabs and tab content", async () => {
      const { w } = await setup();
      const tabs = w.findAll('[role="tab"]');
      expect(tabs.map((t) => t.text())).toEqual([
        "Designs · 2",
        "Quote",
        "Order",
        "Production",
        "Install",
        "Reports",
      ]);
      expect(
        tabs.every((t) => t.attributes("aria-disabled") === undefined)
      ).toBe(true);
      expect(w.get('[role="tablist"]').element.children.length).toBe(6);
      expect(tabs[0].attributes("aria-selected")).toBe("true");
      expect(w.get('[role="tabpanel"]').attributes("aria-labelledby")).toBe(
        tabs[0].attributes("id")
      );

      await tabs[1].trigger("click");
      await flushPromises();
      expect(w.find('[data-testid="quote-panel"]').exists()).toBe(true);
      expect(w.findAll('[data-testid="design-card"]')).toHaveLength(0);

      await tabs[2].trigger("click");
      await flushPromises();
      expect(w.find('[data-testid="project-order-panel"]').exists()).toBe(true);

      await tabs[3].trigger("click");
      await flushPromises();
      expect(w.find('[data-testid="bom-takeoff-panel"]').exists()).toBe(true);

      await tabs[4].trigger("click");
      await flushPromises();
      expect(w.find('[data-testid="project-install-panel"]').exists()).toBe(
        true
      );

      await tabs[5].trigger("click");
      await flushPromises();
      expect(w.find('[data-testid="project-reports-panel"]').exists()).toBe(
        true
      );
    });
    it("?tab=quote opens Quote", async () => {
      const { w } = await setup("?tab=quote");
      expect(w.find('[data-testid="quote-panel"]').exists()).toBe(true);
      expect(w.findAll('[data-testid="design-card"]')).toHaveLength(0);
    });
    it("?tab=order opens Project Order panel", async () => {
      const { w } = await setup("?tab=order");
      expect(w.find('[data-testid="project-order-panel"]').exists()).toBe(true);
      expect(w.findAll('[data-testid="design-card"]')).toHaveLength(0);
    });
    it("?tab=production opens Production BOM Takeoff", async () => {
      const { w } = await setup("?tab=production");
      expect(w.find('[data-testid="bom-takeoff-panel"]').exists()).toBe(true);
      expect(w.findAll('[data-testid="design-card"]')).toHaveLength(0);
    });
    it("?tab=bogus falls back to Designs", async () => {
      const { w } = await setup("?tab=bogus");
      expect(w.findAll('[data-testid="design-card"]')).toHaveLength(2);
      expect(w.find('[data-testid="quote-panel"]').exists()).toBe(false);
    });
    it("clicking a tab syncs the query", async () => {
      const { w, router } = await setup();
      await w.findAll('[role="tab"]')[1].trigger("click");
      await flushPromises();
      expect(router.currentRoute.value.query.tab).toBe("quote");
    });
  });

  describe("header", () => {
    const header = (w: Awaited<ReturnType<typeof setup>>["w"]) =>
      w.get('[data-testid="project-header"]');
    it("breadcrumb, title, KPIs and Not quoted badge", async () => {
      const { w } = await setup();
      const crumb = w.get('[data-testid="breadcrumb-projects"]');
      expect(crumb.text()).toBe("Projects");
      expect(crumb.attributes("href")).toBe("/fenestration/projects");
      const h = header(w);
      expect(h.text()).toContain("FP-2026-00001");
      expect(h.text()).toContain("Villa Rose");
      expect(h.text()).toContain("Not quoted");
      expect(
        h
          .get('[data-testid="kpi-windows"]')
          .element.parentElement!.classList.value.split(" ")
      ).toEqual(expect.arrayContaining(["grid-cols-2", "sm:flex"]));
      expect(w.get('[role="tablist"]').classes()).toContain("overflow-x-auto");
      expect(h.get('[data-testid="kpi-windows"]').text()).toContain("320");
      expect(h.get('[data-testid="kpi-area"]').text()).toContain("3603.380");
      expect(h.get('[data-testid="kpi-weight"]').text()).toContain("3030.0");
      expect(h.get('[data-testid="kpi-value"]').text()).toContain(
        "₹43,48,987.20"
      );
      expect(h.get('[data-testid="kpi-grand"]').text()).toContain("—");
    });
    it("does not claim Not quoted when the status call fails", async () => {
      vi.mocked(quoteStatus).mockRejectedValue(new Error("down"));
      const { w } = await setup();
      const h = header(w);
      expect(h.text()).toContain("Status unavailable");
      expect(h.text()).not.toContain("Not quoted");
      expect(h.get('[data-testid="kpi-grand"]').text()).toContain("—");
    });
    it("draft quote", async () => {
      vi.mocked(quoteStatus).mockResolvedValue({
        quotation: "QTN-1",
        docstatus: 0,
        status: "Draft",
        rounded_total: 5130000,
      });
      const { w } = await setup();
      const h = header(w);
      expect(h.text()).toContain("Draft quote");
      expect(h.text()).toContain("QTN-1");
      expect(h.get('[data-testid="kpi-grand"]').text()).toContain(
        "₹51,30,000.00"
      );
    });
    it("submitted quote shows its status; stale wins", async () => {
      vi.mocked(quoteStatus).mockResolvedValue({
        quotation: "QTN-1",
        docstatus: 1,
        status: "Open",
        rounded_total: 1,
      });
      let { w } = await setup();
      expect(header(w).text()).toContain("Open");
      vi.mocked(quoteStatus).mockResolvedValue({
        quotation: "QTN-1",
        docstatus: 1,
        status: "Open",
        rounded_total: 1,
        is_stale: true,
      });
      ({ w } = await setup());
      expect(header(w).text()).toContain("Out of date");
    });
    it("renders Own Client badge and hides Dealer-only Share with Hilux button", async () => {
      vi.mocked(getProjectFlow).mockResolvedValue({
        project: "FP-2026-00001",
        partner_type: "Own Client",
        shared_with_hilux: false,
        design_locked: false,
        manufacturing_status: "Private Draft",
        is_hilux_staff: true,
        quotation: null,
        sales_orders: [],
        material_requests: [],
        purchase_orders: [],
        purchase_receipts: [],
        purchase_invoices: [],
        delivery_notes: [],
        sales_invoices: [],
        payment_entries: [],
        suppliers: [],
        primary_action: null,
        create_options: [],
        stages: [],
      });
      const { w } = await setup();
      expect(w.get('[data-testid="partner-type-badge"]').text()).toBe(
        "Own Client · Direct Supply & Install"
      );
      expect(w.find('[data-testid="share-with-hilux-btn"]').exists()).toBe(
        false
      );
      const tabs = w.findAll('[role="tab"]').map((t) => t.text());
      expect(tabs).toEqual([
        "Designs · 2",
        "Quote",
        "Order",
        "Production",
        "Install",
        "Reports",
      ]);
    });
  });

  describe("card details", () => {
    it("shows typology, glass, finish, ok badge and footer", async () => {
      vi.mocked(quoteStatus).mockResolvedValue({ quotation: null });
      const { w } = await setup();
      const [c1, c2] = w.findAll('[data-testid="design-card"]');
      expect(c1.text()).toContain("W01 · 2-sash casement");
      expect(c1.text()).toContain("× 260");
      expect(c1.text()).toContain("CS400-V01 · 1000 × 1000 mm · 6 mm clear TG");
      expect(c1.text()).not.toContain("6CTG");
      expect(c1.text()).toContain("White");
      expect(
        c1.get('[data-testid="finish-swatch"]').attributes("style")
      ).toContain("background-color");
      expect(c1.text()).not.toContain("OK");
      expect(c1.text()).toContain("12.013 sq.ft · 10.5 kg");
      expect(c1.text()).toContain("₹16,380.72 each");
      expect(c1.text()).toContain("Line ₹42,58,987.20");
      expect(c1.text()).toContain("Priced 30 Oct 2026");
      expect(c2.text()).toContain("OK");
      expect(c2.text()).toContain("8.000 sq.ft · 5.0 kg");
      expect(c2.text()).toContain("W02 · Fixed");
      expect(c2.text()).toContain("CS400-V01 · 1000 × 1000 mm · Tinted");
      expect(c2.text()).toContain("— each");
      expect(c2.text()).toContain("—");
      const cutBtn = c1.get('[data-testid="card-cutting-sheet"]');
      expect(cutBtn.attributes("href")).toContain("doctype=Window+Design");
      expect(cutBtn.attributes("href")).toContain("name=WD-1");
      expect(cutBtn.attributes("href")).toContain(
        "format=Window+Cutting+Sheet"
      );
    });
  });

  describe("design filter and design orders", () => {
    it("filters designs via the Filter popup dialog and clears active filter chips", async () => {
      vi.mocked(quoteStatus).mockResolvedValue({ quotation: null });
      const { w } = await setup();
      expect(w.findAll('[data-testid="design-card"]')).toHaveLength(2);

      await w.get('[data-testid="design-filter-btn"]').trigger("click");
      await flushPromises();
      const filterModal = document.querySelector('[data-testid="design-filter-modal"]');
      expect(filterModal).not.toBeNull();
      expect(w.find('[data-testid="design-filter-drawer"]').exists()).toBe(false);

      const drawerComp = w.getComponent(DesignFilterDrawer);
      const formControls = drawerComp.findAllComponents({ name: "FormControl" });
      formControls[formControls.length - 1].vm.$emit("update:modelValue", "ok");
      await flushPromises();
      document
        .querySelector<HTMLButtonElement>('[data-testid="filter-apply-btn"]')!
        .click();
      await flushPromises();

      const cards = w.findAll('[data-testid="design-card"]');
      expect(cards).toHaveLength(1);
      expect(cards[0].text()).toContain("W02");
      expect(w.get('[data-testid="design-filter-count"]').text()).toBe("1");
      expect(w.get('[data-testid="active-filter-chips"]').text()).toContain("OK");

      await w
        .get('[data-testid="active-filter-chips"]')
        .findAll("button")
        .find((b) => b.text().includes("Clear all"))!
        .trigger("click");
      await flushPromises();
      expect(w.findAll('[data-testid="design-card"]')).toHaveLength(2);
    });

    it("reorders designs via Design orders popup dialog and persists via saveDesignOrder", async () => {
      vi.mocked(quoteStatus).mockResolvedValue({ quotation: null });
      const { w } = await setup();

      await w.get('[data-testid="design-orders-btn"]').trigger("click");
      await flushPromises();
      // Opens as a Dialog popup rather than a docked inline drawer
      expect(
        document.querySelector('[data-testid="design-order-modal"]')
      ).not.toBeNull();
      expect(
        document.querySelector('[data-testid="design-order-drawer"]')
      ).toBeNull();

      const saveBtn = document.querySelector<HTMLButtonElement>(
        '[data-testid="save-design-order-btn"]'
      )!;
      expect(saveBtn.disabled).toBe(true);

      document
        .querySelector<HTMLButtonElement>('[data-testid="order-down-WD-1"]')!
        .click();
      await flushPromises();
      expect(saveBtn.disabled).toBe(false);

      saveBtn.click();
      await flushPromises();
      expect(saveDesignOrder).toHaveBeenCalledWith("FP-2026-00001", [
        { name: "WD-2", design_order: 1 },
        { name: "WD-1", design_order: 2 },
      ]);
    });

    it("supports Design orders live @input dirty state, clamping, Filter popup Clear, and Project defaults swatches + thickness-gated glass", async () => {
      vi.mocked(quoteStatus).mockResolvedValue({ quotation: null });
      const { w } = await setup();

      // Filter popup opens as a Dialog, applies, re-opens, and clears via Clear button
      await w.get('[data-testid="design-filter-btn"]').trigger("click");
      await flushPromises();
      expect(
        document.querySelector('[data-testid="design-filter-modal"]')
      ).not.toBeNull();

      const drawerComp = w.getComponent(DesignFilterDrawer);
      const formControls = drawerComp.findAllComponents({ name: "FormControl" });
      formControls[formControls.length - 1].vm.$emit("update:modelValue", "error");
      await flushPromises();
      document
        .querySelector<HTMLButtonElement>('[data-testid="filter-apply-btn"]')!
        .click();
      await flushPromises();
      expect(w.findAll('[data-testid="design-card"]')).toHaveLength(1);

      // Combine search + filter -> shows "Clear search & filters", then click Clear inside popup
      await w.find('input[aria-label="Search designs"]').setValue("NONEXISTENT");
      await flushPromises();
      expect(w.get('[data-testid="designs-no-match"]').text()).toContain("Clear search & filters");
      await w.get('[data-testid="design-filter-btn"]').trigger("click");
      await flushPromises();
      document
        .querySelector<HTMLButtonElement>('[data-testid="filter-clear-btn"]')!
        .click();
      await flushPromises();
      await w.find('input[aria-label="Search designs"]').setValue("");
      await flushPromises();
      expect(w.findAll('[data-testid="design-card"]')).toHaveLength(2);

      // Design orders live @input dirty state & clamped no-op check inside popup modal
      await w.get('[data-testid="design-orders-btn"]').trigger("click");
      await flushPromises();
      expect(w.findComponent(DesignOrderModal).exists()).toBe(true);
      const saveBtn = document.querySelector<HTMLButtonElement>(
        '[data-testid="save-design-order-btn"]'
      )!;
      const lastInput = document.querySelector<HTMLInputElement>(
        '[data-testid="order-input-WD-2"]'
      )!;
      // Typing out-of-range "999" on last row clamps to 2 -> not dirty
      lastInput.value = "999";
      lastInput.dispatchEvent(new Event("input"));
      await flushPromises();
      expect(saveBtn.disabled).toBe(true);

      // Typing "1" on last row before blur immediately enables Save and applies on Save click
      lastInput.value = "1";
      lastInput.dispatchEvent(new Event("input"));
      await flushPromises();
      expect(saveBtn.disabled).toBe(false);
      saveBtn.click();
      await flushPromises();
      expect(saveDesignOrder).toHaveBeenLastCalledWith("FP-2026-00001", [
        { name: "WD-2", design_order: 1 },
        { name: "WD-1", design_order: 2 },
      ]);

      // Project defaults: surface finish shows color swatches, Default glass is disabled until thickness is chosen, and clearing thickness clears/re-locks glass
      await w.get('[data-testid="project-defaults-btn"]').trigger("click");
      await flushPromises();
      const defaultsDlg = w.getComponent(ProjectDefaultsDialog);
      const defControls = defaultsDlg.findAllComponents({ name: "FormControl" });

      // Finish options carry hex colors; open dropdown renders row swatches (and omits None), trigger displays aria-hidden swatch
      const finishControl = defControls[0];
      const finishOpts = finishControl.vm.$attrs.options as Array<{
        value: string;
        color?: string;
      }>;
      expect(finishOpts.find((o) => o.value === "GREY")?.color).toBe("#8a8f98");
      const finishTrigger = finishControl.find<HTMLButtonElement>('[role="combobox"]');
      await finishTrigger.trigger("keydown", { key: "ArrowDown" });
      await flushPromises();
      const optionRows = Array.from(document.querySelectorAll<HTMLElement>('[data-slot="item"]'));
      expect(optionRows.length).toBeGreaterThanOrEqual(3);
      expect(optionRows[0].querySelector('[data-testid="finish-option-swatch"]')).toBeNull();
      const greyRow = optionRows.find((r) => r.textContent?.includes("Grey"));
      expect(greyRow?.querySelector('[data-testid="finish-option-swatch"]')).not.toBeNull();
      await finishTrigger.trigger("keydown", { key: "Escape" });
      finishControl.vm.$emit("update:modelValue", "GREY");
      await flushPromises();
      const triggerSwatch = document.querySelector<HTMLElement>(
        '[data-testid="finish-option-swatch"]'
      );
      expect(triggerSwatch).not.toBeNull();
      expect(triggerSwatch!.getAttribute("aria-hidden")).toBe("true");
      expect(triggerSwatch!.style.backgroundColor).toBeTruthy();

      defControls[1].vm.$emit("update:modelValue", "Hilux Toughened Glass");

      // Default glass MUST be disabled before a glass thickness is selected, and programmatic edits are ignored
      expect(defControls[3].vm.$attrs.disabled).toBe(true);
      defControls[3].vm.$emit("update:modelValue", "6CTG");
      await flushPromises();
      expect(defControls[3].vm.$attrs.modelValue).toBe("");

      // Select 6 mm thickness -> Default glass becomes editable & filtered
      defControls[2].vm.$emit("update:modelValue", "6");
      await flushPromises();
      expect(defControls[3].vm.$attrs.disabled).toBe(false);
      const glassOpts = defControls[3].vm.$attrs.options as Array<{ value: string }>;
      expect(glassOpts.some((o) => o.value === "6CTG")).toBe(true);
      expect(glassOpts.some((o) => o.value === "5TGT")).toBe(false);
      defControls[3].vm.$emit("update:modelValue", "6CTG");
      await flushPromises();

      // Switching thickness 6 mm -> 5 mm automatically clears incompatible 6CTG
      defControls[2].vm.$emit("update:modelValue", "5");
      await flushPromises();
      expect(defControls[3].vm.$attrs.modelValue).toBe("");
      expect(defControls[3].vm.$attrs.disabled).toBe(false);

      // Clearing thickness back to "" resets glass and disables Default glass again
      defControls[2].vm.$emit("update:modelValue", "");
      await flushPromises();
      expect(defControls[3].vm.$attrs.disabled).toBe(true);
      expect(defControls[3].vm.$attrs.modelValue).toBe("");
      expect(defControls[3].text()).toContain("Select glass thickness first");

      // Saving finish + supplier without selecting thickness succeeds cleanly
      const saveDefaultsBtn = document.querySelector<HTMLButtonElement>(
        '[data-testid="save-project-defaults-btn"]'
      )!;
      saveDefaultsBtn.click();
      await flushPromises();
      expect(updateProjectDefaults).toHaveBeenCalledWith({
        project: "FP-2026-00001",
        default_finish: "GREY",
        default_glass_supplier: "Hilux Toughened Glass",
        default_glass_thickness: "",
        default_glass: "",
      });

      // Re-open with 6 mm + 6CTG and Save
      await w.get('[data-testid="project-defaults-btn"]').trigger("click");
      await flushPromises();
      const reopened = w.getComponent(ProjectDefaultsDialog);
      const reopenedControls = reopened.findAllComponents({ name: "FormControl" });
      reopenedControls[0].vm.$emit("update:modelValue", "GREY");
      reopenedControls[1].vm.$emit("update:modelValue", "Hilux Toughened Glass");
      reopenedControls[2].vm.$emit("update:modelValue", "6");
      await flushPromises();
      reopenedControls[3].vm.$emit("update:modelValue", "6CTG");
      await flushPromises();
      document
        .querySelector<HTMLButtonElement>('[data-testid="save-project-defaults-btn"]')!
        .click();
      await flushPromises();
      expect(updateProjectDefaults).toHaveBeenLastCalledWith({
        project: "FP-2026-00001",
        default_finish: "GREY",
        default_glass_supplier: "Hilux Toughened Glass",
        default_glass_thickness: "6",
        default_glass: "6CTG",
      });
    });

    it("handles DesignOrderModal Sort by + error Alert, Filter draft badge + Clear lock, and legacy ProjectDefaultsDialog", async () => {
      vi.mocked(quoteStatus).mockResolvedValue({ quotation: null });
      const { w } = await setup();

      // Filter popup: Clear disabled when empty, draft badge increments, cancelling discards draft
      await w.get('[data-testid="design-filter-btn"]').trigger("click");
      await flushPromises();
      expect(
        document.querySelector<HTMLButtonElement>('[data-testid="filter-clear-btn"]')!.disabled
      ).toBe(true);
      expect(document.querySelector('[data-testid="filter-draft-count"]')).toBeNull();
      const filterComp = w.getComponent(DesignFilterDrawer);
      const filterControls = filterComp.findAllComponents({ name: "FormControl" });
      filterControls[filterControls.length - 1].vm.$emit("update:modelValue", "ok");
      await flushPromises();
      expect(document.querySelector('[data-testid="filter-draft-count"]')?.textContent).toContain("1 active");
      // Escape closes without applying draft
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
      await flushPromises();
      expect(w.find('[data-testid="design-filter-count"]').exists()).toBe(false);

      // Design orders: Sort by dropdown stays inside Dialog, and rejected save shows Alert
      vi.mocked(saveDesignOrder).mockRejectedValueOnce(new Error("Order save failed"));
      await w.get('[data-testid="design-orders-btn"]').trigger("click");
      await flushPromises();
      document
        .querySelector<HTMLButtonElement>('[data-testid="design-order-sort-btn"]')!
        .click();
      await flushPromises();
      const sortDesc = Array.from(document.querySelectorAll<HTMLElement>('[role="menuitem"]')).find(
        (el) => el.textContent?.includes("Z → A")
      );
      sortDesc?.click();
      await flushPromises();
      // Dialog remains open cleanly with reordered save button enabled
      const saveBtn = document.querySelector<HTMLButtonElement>(
        '[data-testid="save-design-order-btn"]'
      )!;
      expect(saveBtn.disabled).toBe(false);
      saveBtn.click();
      await flushPromises();
      expect(document.body.textContent).toContain("Order save failed");
      expect(saveBtn.disabled).toBe(false);

      // Standalone legacy ProjectDefaultsDialog (default_glass set without default_glass_thickness)
      const legacyWrapper = mount(ProjectDefaultsDialog, {
        props: {
          modelValue: true,
          project: {
            name: "FP-LEGACY",
            default_finish: "GREY",
            default_glass_supplier: null,
            default_glass_thickness: null,
            default_glass: "6CTG",
          },
        },
        attachTo: document.body,
      });
      await flushPromises();
      const legacyControls = legacyWrapper.findAllComponents({ name: "FormControl" });
      // Thickness inferred from loaded Fenestration Glass list and glass stays selectable
      expect(legacyControls[2].vm.$attrs.modelValue).toBe("6");
      expect(legacyControls[3].vm.$attrs.disabled).toBe(false);
      expect(legacyControls[3].vm.$attrs.modelValue).toBe("6CTG");
      // User clearing thickness does NOT get overridden back by glasses watcher
      legacyControls[2].vm.$emit("update:modelValue", "");
      await flushPromises();
      expect(legacyControls[3].vm.$attrs.disabled).toBe(true);
      expect(legacyControls[3].vm.$attrs.modelValue).toBe("");
      legacyWrapper.unmount();
    });
  });
});
