import { flushPromises, mount } from "@vue/test-utils";
import { Combobox } from "frappe-ui";
import { describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import {
  createProject,
  deleteProject,
  duplicateProject,
  getDealProjectPrefill,
  getProjectOverview,
  updateProject,
} from "@/api";
import { routes } from "@/router";
import Projects from "./Projects.vue";

vi.mock("@/api", () => ({
  createProject: vi.fn(),
  deleteProject: vi.fn(),
  duplicateProject: vi.fn(),
  getDealProjectPrefill: vi.fn(),
  getProjectOverview: vi.fn(),
  updateProject: vi.fn(),
}));
vi.mock("frappe-ui", async (orig) => ({
  ...(await orig<object>()),
  useList: (await import("@/test-utils")).fakeUseList({
    "Fenestration Project": [
      {
        name: "FP-1",
        project_title: "Villa Rose",
        crm_deal: "CRM-DEAL-1",
        customer: "Acme",
        modified: "2026-01-01",
      },
      {
        name: "FP-2",
        project_title: "Tower Block",
        crm_deal: "CRM-DEAL-2",
        customer: "Beta",
        modified: "2026-01-02",
      },
    ],
    "Series Version": [
      { name: "CS400-V01", series: "CS400", creation: "2026-01-01 10:00:00" },
      { name: "CS400-V05", series: "CS400", creation: "2026-03-01 10:00:00" },
      { name: "CS4800-V06", series: "CS4800", creation: "2026-02-01 10:00:00" },
    ],
    "CRM Deal": [
      {
        name: "CRM-DEAL-1",
        organization: "Acme Estates",
        status: "Qualification",
        fen_partner_type: "Dealer",
        modified: "2026-01-01",
      },
      {
        name: "CRM-DEAL-2",
        organization: "Beta Heights",
        status: "Proposal",
        fen_partner_type: "Dealer",
        modified: "2026-01-02",
      },
    ],
    Customer: [{ name: "Acme Corp" }, { name: "Beta Ltd" }],
  }),
}));

describe("Projects", () => {
  it("lists projects and filters by search", async () => {
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/projects");
    await router.isReady();
    const w = mount(Projects, { global: { plugins: [router] } });
    expect(w.text()).toContain("Villa Rose");
    expect(w.text()).toContain("Tower Block");
    await w
      .get('input[type="search"], input[placeholder="Search projects"]')
      .setValue("tower");
    await flushPromises();
    expect(w.text()).not.toContain("Villa Rose");
    expect(w.text()).toContain("Tower Block");
  });
  it("orders versions newest first and labels the latest of each series", async () => {
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/projects");
    await router.isReady();
    const w = mount(Projects, {
      global: { plugins: [router] },
      attachTo: document.body,
    });
    await w
      .findAll("button")
      .find((b) => b.text() === "New project")!
      .trigger("click");
    await flushPromises();
    const select = w
      .findAllComponents({ name: "FormControl" })
      .find((c) => c.props("label") === "Default series version *")!;
    expect(select.vm.$attrs.options).toEqual([
      { label: "CS400-V05 (latest)", value: "CS400-V05" },
      { label: "CS4800-V06 (latest)", value: "CS4800-V06" },
      { label: "CS400-V01", value: "CS400-V01" },
    ]);
    w.unmount();
  });
  it("requires a CRM Deal (not Customer) when creating a new project", async () => {
    vi.mocked(createProject).mockResolvedValue("FP-3");
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/projects");
    await router.isReady();
    const w = mount(Projects, {
      global: { plugins: [router] },
      attachTo: document.body,
    });
    await w
      .findAll("button")
      .find((b) => b.text() === "New project")!
      .trigger("click");
    await flushPromises();
    expect(
      w
        .findAllComponents(Combobox)
        .find((c) => c.props("label") === "Customer (optional)")
    ).toBeUndefined();
    const dealBox = w
      .findAllComponents(Combobox)
      .find((c) => c.props("label") === "Deal *");
    expect(dealBox, "mandatory Deal combobox").toBeTruthy();

    const title = document.querySelector<HTMLInputElement>(
      'input[id]:not([type="search"])'
    )!;
    title.value = "Annex";
    title.dispatchEvent(new Event("input"));
    const dialog = w
      .findAllComponents({ name: "FormControl" })
      .find((c) => c.props("label") === "Default series version *")!;
    dialog.vm.$emit("update:modelValue", "CS400-V01");
    await flushPromises();

    // Create button stays disabled until a Deal is chosen
    const createBtn = Array.from(document.querySelectorAll("button")).find(
      (b) => b.textContent?.trim() === "Create project"
    ) as HTMLButtonElement;
    expect(createBtn.disabled).toBe(true);

    // Customer Type options in New project contain short names only (no parenthetical suffixes)
    const partnerSelect = w
      .findAllComponents({ name: "FormControl" })
      .find((c) => c.props("label") === "Customer Type")!;
    expect(partnerSelect.vm.$attrs.options).toEqual([
      { label: "Dealer", value: "Dealer" },
      { label: "Fabrication Partner", value: "Fabrication Partner" },
      { label: "Own Client", value: "Own Client" },
    ]);

    dealBox!.vm.$emit("update:modelValue", "CRM-DEAL-2");
    await flushPromises();
    expect(createBtn.disabled).toBe(false);
    createBtn.click();
    await flushPromises();
    expect(createProject).toHaveBeenCalledWith({
      project_title: "Annex",
      crm_deal: "CRM-DEAL-2",
      default_series_version: "CS400-V01",
      fen_partner_type: "Dealer",
      site_address: undefined,
    });
    await vi.waitFor(
      () => expect(router.currentRoute.value.fullPath).toBe("/projects/FP-3"),
      { timeout: 5000 }
    );
    w.unmount();
  });
  it("prefills New project dialog from CRM Deal query without auto-creating and defaults Customer Type to Own Client", async () => {
    vi.mocked(createProject).mockClear();
    vi.mocked(createProject).mockResolvedValue("FP-9");
    vi.mocked(getDealProjectPrefill).mockResolvedValueOnce({
      crm_deal: "CRM-DEAL-2026-00011",
      deal_label: "Horizon Estates LLP",
      project_title: "Horizon Estates LLP",
      organization: "Horizon Estates LLP",
      lead_name: "",
      status: "Won",
      site_address: "West Region, Pune",
      fen_partner_type: "Own Client",
      customer: "",
    });
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/projects?new=1&crm_deal=CRM-DEAL-2026-00011");
    await router.isReady();
    const w = mount(Projects, {
      global: { plugins: [router] },
      attachTo: document.body,
    });
    await flushPromises();

    // Dialog is open and pre-filled, but project has NOT been created automatically
    expect(createProject).not.toHaveBeenCalled();
    expect(getDealProjectPrefill).toHaveBeenCalledWith("CRM-DEAL-2026-00011");
    expect(document.body.textContent).toContain("New project");

    const createBtn = Array.from(document.querySelectorAll("button")).find(
      (b) => b.textContent?.trim() === "Create project"
    ) as HTMLButtonElement;
    createBtn.click();
    await flushPromises();
    expect(createProject).toHaveBeenCalledWith({
      project_title: "Horizon Estates LLP",
      crm_deal: "CRM-DEAL-2026-00011",
      default_series_version: "CS400-V05",
      fen_partner_type: "Own Client",
      site_address: "West Region, Pune",
    });
    await vi.waitFor(
      () => expect(router.currentRoute.value.fullPath).toBe("/projects/FP-9"),
      { timeout: 5000 }
    );
    w.unmount();
  });

  it("allows editing prefilled fields, preserves cleared site_address, and ignores stale in-flight prefill", async () => {
    vi.mocked(createProject).mockClear();
    vi.mocked(createProject).mockResolvedValue("FP-10");
    let resolvePrefill!: (v: any) => void;
    vi.mocked(getDealProjectPrefill).mockReturnValueOnce(
      new Promise((r) => {
        resolvePrefill = r;
      })
    );
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/projects?new=1&crm_deal=CRM-DEAL-2026-00013");
    await router.isReady();
    const w = mount(Projects, {
      global: { plugins: [router] },
      attachTo: document.body,
    });
    await flushPromises();

    try {
      // User edits title & selects Dealer before slow prefill resolves
      const titleInput = document.querySelector<HTMLInputElement>(
        'input[id]:not([type="search"])'
      )!;
      titleInput.value = "Custom User Title";
      titleInput.dispatchEvent(new Event("input"));
      const partnerControl = w
        .findAllComponents({ name: "FormControl" })
        .find((c) => c.props("label") === "Customer Type")!;
      partnerControl.vm.$emit("update:modelValue", "Dealer");
      await flushPromises();

      resolvePrefill({
        crm_deal: "CRM-DEAL-2026-00013",
        deal_label: "Original Deal Title",
        project_title: "Original Deal Title",
        organization: "Original Deal Title",
        lead_name: "",
        status: "Qualification",
        site_address: "Prefilled Address Line",
        fen_partner_type: "Own Client",
        customer: "",
      });
      await flushPromises();

      // User edits were preserved, while untouched address was prefilled
      expect(titleInput.value).toBe("Custom User Title");
      const addrArea = document.querySelector<HTMLTextAreaElement>(
        'textarea[placeholder="Delivery or installation site address"]'
      )!;
      expect(addrArea.value).toBe("Prefilled Address Line");

      // User clears prefilled site_address -> must pass "" (not undefined)
      addrArea.value = "";
      addrArea.dispatchEvent(new Event("input"));
      await flushPromises();

      const createBtn = Array.from(document.querySelectorAll("button")).find(
        (b) => b.textContent?.trim() === "Create project"
      ) as HTMLButtonElement;
      createBtn.click();
      await flushPromises();
      expect(createProject).toHaveBeenCalledWith({
        project_title: "Custom User Title",
        crm_deal: "CRM-DEAL-2026-00013",
        default_series_version: "CS400-V05",
        fen_partner_type: "Dealer",
        site_address: "",
      });
      await vi.waitFor(
        () =>
          expect(router.currentRoute.value.fullPath).toBe("/projects/FP-10"),
        { timeout: 5000 }
      );
    } finally {
      w.unmount();
    }
  });

  it("clears URL query params when dismissing prefilled New project dialog without creating", async () => {
    vi.mocked(getDealProjectPrefill).mockResolvedValueOnce({
      crm_deal: "CRM-DEAL-2026-00012",
      deal_label: "Silver Oak",
      project_title: "Silver Oak",
      organization: "Silver Oak",
      lead_name: "",
      status: "Qualification",
      site_address: "",
      fen_partner_type: "Own Client",
      customer: "",
    });
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/projects?new=1&crm_deal=CRM-DEAL-2026-00012");
    await router.isReady();
    const w = mount(Projects, {
      global: { plugins: [router] },
      attachTo: document.body,
    });
    await flushPromises();

    try {
      const cancelBtn = Array.from(document.querySelectorAll("button")).find(
        (b) => b.textContent?.trim() === "Cancel"
      ) as HTMLButtonElement;
      cancelBtn.click();
      await vi.waitFor(
        () => expect(router.currentRoute.value.fullPath).toBe("/projects"),
        { timeout: 5000 }
      );
    } finally {
      w.unmount();
    }
  });

  it("renders KPI stat cards, project progression, and filters by stage", async () => {
    vi.mocked(getProjectOverview).mockResolvedValueOnce({
      stats: {
        total_projects: 2,
        total_designs: 5,
        total_windows: 24,
        quoted_or_ordered: 1,
        in_production: 0,
      },
      projects: [
        {
          name: "FP-1",
          project_title: "Villa Rose",
          customer: "Acme",
          default_series_version: "CS400-V05",
          modified: "2026-01-01",
          design_count: 2,
          window_qty: 8,
          total_area_sqft: 96.5,
          stage: "Designing",
        },
        {
          name: "FP-2",
          project_title: "Tower Block",
          customer: "Beta",
          default_series_version: "CS4800-V06",
          modified: "2026-01-02",
          design_count: 3,
          window_qty: 16,
          total_area_sqft: 210,
          stage: "Quotation",
        },
      ],
    });
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/projects");
    await router.isReady();
    const w = mount(Projects, { global: { plugins: [router] } });
    await flushPromises();

    const cards = w.findAll('[data-slot="project-stat-card"]');
    expect(cards).toHaveLength(4);
    expect(w.text()).toContain("24");
    expect(w.text()).toContain("2 designs");
    expect(w.text()).toContain("16 windows");

    const quotationBtn = w
      .findAll("button")
      .find((b) => b.text().startsWith("Quotation"))!;
    await quotationBtn.trigger("click");
    expect(w.text()).toContain("Tower Block");
    expect(w.text()).not.toContain("Villa Rose");
    w.unmount();
  });

  it("supports filtering and displaying Own Client projects", async () => {
    vi.mocked(getProjectOverview).mockResolvedValueOnce({
      stats: {
        total_projects: 2,
        total_designs: 3,
        total_windows: 10,
        quoted_or_ordered: 0,
        in_production: 0,
      },
      projects: [
        {
          name: "FP-10",
          project_title: "Greenwood Villa",
          customer: "Ramesh Kumar",
          default_series_version: "CS400-V05",
          modified: "2026-01-03",
          design_count: 2,
          window_qty: 6,
          total_area_sqft: 72,
          stage: "Designing",
          fen_partner_type: "Own Client",
        },
        {
          name: "FP-11",
          project_title: "Dealer Tower",
          customer: "Acme",
          default_series_version: "CS4800-V06",
          modified: "2026-01-02",
          design_count: 1,
          window_qty: 4,
          total_area_sqft: 48,
          stage: "Designing",
          fen_partner_type: "Dealer",
        },
      ],
    });
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/projects");
    await router.isReady();
    const w = mount(Projects, { global: { plugins: [router] } });
    await flushPromises();

    expect(w.text()).toContain("Own Client");
    const filterSelect = w
      .findAllComponents({ name: "FormControl" })
      .find((c) => c.props("type") === "select")!;
    filterSelect.vm.$emit("update:modelValue", "Own Client");
    await flushPromises();

    expect(w.text()).toContain("Greenwood Villa");
    expect(w.text()).not.toContain("Dealer Tower");
    w.unmount();
  });

  it("opens 3-dot action menu and triggers Edit, Duplicate, and Delete with Frappe confirmation dialog", async () => {
    vi.mocked(updateProject).mockResolvedValueOnce({ ok: true, name: "FP-1" });
    vi.mocked(duplicateProject).mockResolvedValueOnce({
      ok: true,
      name: "FP-1-COPY",
      project_title: "Villa Rose (1)",
      designs_copied: 2,
    });
    vi.mocked(deleteProject)
      .mockRejectedValueOnce(new Error("Project is linked to Quotation QTN-1"))
      .mockResolvedValueOnce({ ok: true, name: "FP-1" });
    vi.mocked(getProjectOverview).mockResolvedValue({
      stats: {
        total_projects: 1,
        total_designs: 0,
        total_windows: 0,
        quoted_or_ordered: 0,
        in_production: 0,
      },
      projects: [
        {
          name: "FP-1",
          project_title: "Villa Rose",
          customer: "Acme Corp",
          default_series_version: "CS400-V01",
          site_address: "Chennai",
          transport_charges: 1500,
          modified: "2026-01-01",
          design_count: 0,
          window_qty: 0,
          total_area_sqft: 0,
          stage: "Draft",
          fen_partner_type: "Dealer",
        },
      ],
    });
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/projects");
    await router.isReady();
    const w = mount(Projects, {
      global: { plugins: [router] },
      attachTo: document.body,
    });
    await flushPromises();

    async function openProjectMenu() {
      const trigger = w.get('[data-testid="project-actions-FP-1"]');
      await trigger.trigger("pointerdown", { button: 0 });
      await flushPromises();
    }

    // Menu has Edit, Duplicate, Delete
    await openProjectMenu();
    const items = Array.from(
      document.querySelectorAll('[role="menuitem"]')
    ).map((el) => el.textContent?.trim());
    expect(items).toEqual(["Edit", "Duplicate", "Delete"]);

    // 1) Edit: Customer is auto-fill with ERPNext arrow link, Customer Type has clean names, no Default series version
    const editItem = Array.from(
      document.querySelectorAll<HTMLElement>('[role="menuitem"]')
    ).find((el) => el.textContent?.trim() === "Edit")!;
    editItem.click();
    await flushPromises();
    expect(document.body.textContent).toContain("Edit project details");
    expect(document.body.textContent).not.toContain("Default series version");
    expect(document.body.textContent).not.toContain(
      "Direct Homeowner / Apartment"
    );
    expect(document.body.textContent).not.toContain(
      "Raw Aluminium Frames & Materials Only"
    );
    const custField = document.querySelector<HTMLElement>(
      '[data-testid="edit-customer-field"]'
    )!;
    expect(custField.textContent).toContain("Acme");
    const custLink = document.querySelector<HTMLAnchorElement>(
      '[data-testid="customer-erp-link"]'
    )!;
    expect(custLink.getAttribute("href")).toBe("/app/customer/Acme%20Corp");

    const saveBtn = document.querySelector<HTMLButtonElement>(
      '[data-testid="save-project-btn"]'
    )!;
    saveBtn.click();
    await flushPromises();
    expect(updateProject).toHaveBeenCalledWith(
      expect.objectContaining({
        project: "FP-1",
        project_title: "Villa Rose",
        fen_partner_type: "Dealer",
      })
    );
    expect(vi.mocked(updateProject).mock.calls[0][0]).not.toHaveProperty(
      "default_series_version"
    );

    // 2) Duplicate
    await openProjectMenu();
    const dupItem = Array.from(
      document.querySelectorAll<HTMLElement>('[role="menuitem"]')
    ).find((el) => el.textContent?.trim() === "Duplicate")!;
    dupItem.click();
    await flushPromises();
    expect(duplicateProject).toHaveBeenCalledWith("FP-1");

    // 3) Delete (error feedback, then confirm succeed)
    await openProjectMenu();
    const delItem = Array.from(
      document.querySelectorAll<HTMLElement>('[role="menuitem"]')
    ).find((el) => el.textContent?.trim() === "Delete")!;
    delItem.click();
    await flushPromises();
    expect(document.body.textContent).toContain("Delete Project");
    expect(document.body.textContent).toContain("Villa Rose");

    const confirmDeleteBtn = document.querySelector<HTMLButtonElement>(
      '[data-testid="confirm-delete-project-btn"]'
    )!;
    confirmDeleteBtn.click();
    await flushPromises();
    expect(deleteProject).toHaveBeenCalledWith("FP-1");
    expect(document.body.textContent).toContain(
      "Project is linked to Quotation QTN-1"
    );

    confirmDeleteBtn.click();
    await flushPromises();
    expect(deleteProject).toHaveBeenCalledTimes(2);
    w.unmount();
  });

  it("shows dashes instead of flashing Draft/0 counts while overview is loading", async () => {
    let resolveOverview!: (val: unknown) => void;
    vi.mocked(getProjectOverview).mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveOverview = resolve;
        }) as never
    );

    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/projects");
    await router.isReady();
    const w = mount(Projects, { global: { plugins: [router] } });
    await flushPromises();

    expect(w.text()).toContain("Villa Rose");
    expect(w.text()).not.toContain("0 designs");
    expect(w.get('[data-testid="projects-toolbar"]').text()).toContain("—");

    resolveOverview({
      projects: [
        {
          name: "FP-1",
          project_title: "Villa Rose",
          crm_deal: "CRM-DEAL-1",
          customer: "Acme",
          design_count: 2,
          window_qty: 3,
          total_area_sqft: 27.1,
          stage: "Designing",
        },
      ],
      stats: {
        total_projects: 1,
        total_designs: 2,
        total_windows: 3,
        quoted_or_ordered: 0,
        in_production: 0,
      },
    });
    await flushPromises();

    expect(w.text()).toContain("Villa Rose");
    expect(w.text()).toContain("2 designs");
  });
});
