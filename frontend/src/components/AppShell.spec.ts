import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import { routes } from "@/router";
import AppShell from "./AppShell.vue";

vi.mock("@/api", async (orig) => ({
  ...(await orig<object>()),
  getInstalledApps: vi.fn().mockResolvedValue([
    {
      name: "erpnext",
      title: "ERPNext",
      logo: "/assets/erpnext/logo.png",
      route: "/app",
    },
    { name: "crm", title: "CRM", logo: "/assets/crm/logo.png", route: "/crm" },
    {
      name: "onebook_fenestration",
      title: "Fenestration",
      logo: "/assets/fen.svg",
      route: "/fenestration",
    },
    {
      name: "future_wms",
      title: "Warehouse App",
      logo: "/assets/wms.png",
      route: "/wms",
    },
  ]),
}));

vi.mock("frappe-ui", async (orig) => ({
  ...(await orig<object>()),
  useList: (await import("@/test-utils")).fakeUseList({
    "Fenestration Project": [
      {
        name: "FP-1",
        project_title: "Villa Rose",
        customer: "C",
        modified: "2026-01-01",
      },
      {
        name: "FP-2",
        project_title: "Lake View",
        customer: "C",
        modified: "2026-01-02",
      },
    ],
  }),
}));

async function setup(roles: string[]) {
  const router = createRouter({
    history: createMemoryHistory("/fenestration"),
    routes,
  });
  router.push("/projects");
  await router.isReady();
  return mount(AppShell, {
    props: { user: "a@b.c", roles },
    slots: { default: "<p>content</p>" },
    global: { plugins: [router] },
    attachTo: document.body,
  });
}

describe("AppShell", () => {
  // First test: frappe-ui warns about a removed prop only once per module.
  it("mounts without frappe-ui prop warnings", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const w = await setup(["Sales User"]);
    expect(warn.mock.calls.flat().join(" ")).not.toContain("[Dropdown]");
    w.unmount();
    warn.mockRestore();
  });

  it("renders the rail modules and the sidebar sub-navigation", async () => {
    const w = await setup(["Sales User"]);
    const text = w.text();
    for (const label of [
      "Projects",
      "Quotes",
      "Orders",
      "Production",
      "Install",
      "Reports",
    ]) {
      const el = w.get(`[aria-label^="${label}"]`);
      expect(el.attributes("disabled")).toBeUndefined();
      expect(el.attributes("aria-disabled")).toBeUndefined();
    }
    expect(text).toContain("All projects");
    expect(text).toContain("Villa Rose");
    expect(w.text()).toContain("content");
    w.unmount();
  });

  it("switches sidebar sub-navigation for common pipeline modules", async () => {
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/quotes");
    await router.isReady();
    const w = mount(AppShell, {
      props: { user: "a@b.c", roles: ["Sales User"] },
      slots: { default: "<p>quotes</p>" },
      global: { plugins: [router] },
      attachTo: document.body,
    });
    expect(w.text()).toContain("All quotes");
    expect(w.text()).toContain("Draft quotes");
    await router.push("/production");
    await w.vm.$nextTick();
    expect(w.text()).toContain("Work Orders");
    expect(w.text()).toContain("Material Requests");
    w.unmount();
  });

  it("shows Series Studio only to engineers and switches sidebar on /series-studio", async () => {
    const a = await setup(["Sales User"]);
    expect(a.find('[aria-label^="Series Studio"]').exists()).toBe(false);
    a.unmount();

    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/series-studio");
    await router.isReady();
    const b = mount(AppShell, {
      props: { user: "a@b.c", roles: ["Fenestration Engineer"] },
      slots: { default: "<p>studio content</p>" },
      global: { plugins: [router] },
      attachTo: document.body,
    });
    expect(b.find('[aria-label^="Series Studio"]').exists()).toBe(true);
    expect(b.text()).toContain("Profile Series");
    expect(b.text()).toContain("Series Version");
    expect(b.text()).toContain("Fenestration Profile");
    expect(b.text()).toContain("Fenestration Glass");
    expect(b.text()).toContain("Fenestration Hardware");
    expect(b.text()).toContain("Fenestration Color");
    await router.push("/series-studio/colors/new");
    await b.vm.$nextTick();
    const colorNav = b
      .findAll('[data-slot="sidebar-item"]')
      .find((el) => el.text().includes("Fenestration Color"));
    expect(colorNav?.attributes("data-state")).toBe("active");
    b.unmount();
  });

  it("marks only the currently open recent project as active", async () => {
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/projects/FP-1");
    await router.isReady();
    const w = mount(AppShell, {
      props: { user: "a@b.c", roles: ["Sales User"] },
      slots: { default: "<p>project</p>" },
      global: { plugins: [router] },
      attachTo: document.body,
    });
    const items = w.findAll('[data-slot="sidebar-item"]');
    const villa = items.find((i) => i.text().includes("Villa Rose"))!;
    const lake = items.find((i) => i.text().includes("Lake View"))!;
    expect(villa.attributes("data-state")).toBe("active");
    expect(lake.attributes("data-state")).toBe("inactive");
    w.unmount();
  });

  it("collapses and expands the secondary sidebar via header, rail expand, and active rail icon", async () => {
    const w = await setup(["Sales User"]);
    const nav = w.get('[data-slot="sidebar"]');
    expect(nav.attributes("data-state")).toBe("expanded");

    await w.get('[aria-label="Collapse sidebar"]').trigger("click");
    expect(nav.attributes("data-state")).toBe("collapsed");

    await w.get('[aria-label="Expand sidebar"]').trigger("click");
    expect(nav.attributes("data-state")).toBe("expanded");

    await w.get('[aria-label="Projects"]').trigger("click");
    expect(nav.attributes("data-state")).toBe("collapsed");
    w.unmount();
  });

  it("toggles expandable sidebar nav groups", async () => {
    const w = await setup(["Sales User"]);
    const groupTrigger = w.get('[data-slot="sidebar-nav-group"] > button');
    expect(groupTrigger.attributes("aria-expanded")).toBe("true");

    await groupTrigger.trigger("click");
    expect(groupTrigger.attributes("aria-expanded")).toBe("false");
    w.unmount();
  });

  it("opens quick search from the rail and filters projects", async () => {
    const w = await setup(["Sales User"]);
    await w.get('[aria-label="Search"]').trigger("click");

    const dialog = document.body.querySelector(
      '[data-slot="sidebar-quick-search"]'
    );
    expect(dialog).not.toBeNull();

    const input = dialog!.querySelector("input") as HTMLInputElement;
    input.value = "Villa";
    input.dispatchEvent(new Event("input"));
    await w.vm.$nextTick();

    expect(dialog!.textContent).toContain("Villa Rose");
    expect(dialog!.textContent).not.toContain("Lake View");
    w.unmount();
  });

  it("replaces Open Desk with dynamic Apps menu from frappe.apps.get_apps in module and user menus", async () => {
    const { getInstalledApps } = await import("@/api");
    const w = await setup(["Sales User"]);
    await w.vm.$nextTick();

    // 1. Module switcher menu -> Apps submenu
    await w
      .get('[data-slot="sidebar-module-switcher"]')
      .trigger("pointerdown", { button: 0 });
    await w.vm.$nextTick();
    const menuItems = Array.from(
      document.body.querySelectorAll('[role="menuitem"]')
    );
    const labels = menuItems.map((el) => el.textContent?.trim());
    expect(labels).not.toContain("Open Desk");
    expect(labels).toContain("Apps");

    const appsItem = menuItems.find((el) => el.textContent?.trim() === "Apps")!;
    appsItem.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
    appsItem.dispatchEvent(new MouseEvent("pointermove", { bubbles: true }));
    appsItem.click();
    await new Promise((r) => setTimeout(r, 80));
    await w.vm.$nextTick();

    const allSubText = Array.from(
      document.body.querySelectorAll('[role="menuitem"]')
    ).map((el) => el.textContent?.trim());
    expect(allSubText).toContain("Desk");
    expect(allSubText).toContain("ERPNext");
    expect(allSubText).toContain("CRM");
    expect(allSubText).toContain("Warehouse App");
    expect(allSubText).not.toContain("Fenestration");
    expect(
      document.body.querySelector('img[src="/assets/erpnext/logo.png"]')
    ).not.toBeNull();
    w.unmount();

    // 2. Filters unsafe app routes & duplicate Desk, exposes Apps in userMenu
    vi.mocked(getInstalledApps).mockResolvedValueOnce([
      { name: "frappe", title: "Dup Desk", logo: "", route: "/desk" },
      { name: "other_desk", title: "Dup Route", logo: "", route: "/desk" },
      {
        name: "evil",
        title: "Evil App",
        logo: "javascript:x",
        route: "javascript:alert(1)",
      },
      {
        name: "proto",
        title: "Proto Rel",
        logo: "//bad/x.png",
        route: "//evil.com",
      },
      { name: "slash_bad", title: "Slash Bad", logo: "", route: "/\\evil.com" },
      {
        name: "custom_app",
        title: "Custom App",
        logo: "javascript:badlogo",
        route: "/custom",
      },
    ]);
    const w2 = await setup(["Sales User"]);
    await new Promise((r) => setTimeout(r, 20));
    await w2.vm.$nextTick();

    const avatarBtn = w2.get('button[aria-label="Account"]');
    await avatarBtn.trigger("pointerdown", { button: 0 });
    await w2.vm.$nextTick();
    const userItems = Array.from(
      document.body.querySelectorAll('[role="menuitem"]')
    );
    const userApps = userItems.find((el) => el.textContent?.trim() === "Apps")!;
    expect(userApps).toBeTruthy();
    userApps.dispatchEvent(new MouseEvent("pointermove", { bubbles: true }));
    userApps.click();
    await new Promise((r) => setTimeout(r, 80));
    await w2.vm.$nextTick();

    const finalMenuEls = Array.from(
      document.body.querySelectorAll('[role="menuitem"]')
    );
    const finalLabels = finalMenuEls.map((el) => el.textContent?.trim());
    expect(finalLabels).toContain("Desk");
    expect(finalLabels).toContain("Custom App");
    expect(finalLabels).not.toContain("Dup Desk");
    expect(finalLabels).not.toContain("Dup Route");
    expect(finalLabels).not.toContain("Evil App");
    expect(finalLabels).not.toContain("Proto Rel");
    expect(finalLabels).not.toContain("Slash Bad");
    const customItem = finalMenuEls.find(
      (el) => el.textContent?.trim() === "Custom App"
    )!;
    expect(customItem.querySelector("img")).toBeNull();
    expect(customItem.querySelector(".lucide-app-window")).not.toBeNull();
    w2.unmount();

    // 3. Rejection fallback still provides Desk
    vi.mocked(getInstalledApps).mockRejectedValueOnce(new Error("network"));
    const w3 = await setup(["Sales User"]);
    await new Promise((r) => setTimeout(r, 20));
    await w3.vm.$nextTick();
    await w3
      .get('[data-slot="sidebar-module-switcher"]')
      .trigger("pointerdown", { button: 0 });
    await w3.vm.$nextTick();
    const m3 = Array.from(
      document.body.querySelectorAll('[role="menuitem"]')
    ).find((el) => el.textContent?.trim() === "Apps")!;
    m3.click();
    await new Promise((r) => setTimeout(r, 80));
    await w3.vm.$nextTick();
    expect(
      Array.from(document.body.querySelectorAll('[role="menuitem"]')).map(
        (el) => el.textContent?.trim()
      )
    ).toContain("Desk");
    w3.unmount();
  });

  it("navigates to Global Settings cleanly without a boxed rail button and nests Price structure inside Price & calculation accordion", async () => {
    const w = await setup(["Sales User"]);
    const settingsBtn = w.get('[data-testid="rail-settings-btn"]');
    await settingsBtn.trigger("click");
    await flushPromises();
    await vi.dynamicImportSettled();
    await flushPromises();

    // No elevated white card/shadow box around the Settings rail icon
    expect(settingsBtn.classes()).not.toContain("bg-white");
    expect(
      settingsBtn.classes().some((c) => c.startsWith("shadow"))
    ).toBe(false);

    expect(w.text()).toContain("Settings");
    expect(w.text()).toContain("Price & calculation");
    expect(w.text()).toContain("Glazing & Bead");
    expect(w.text()).toContain("Cutting & Production");

    // Price structure is nested inside the Price & calculation accordion group with aria-controls + inert toggle
    const group = w.get('[role="group"][aria-label="Price & calculation"]');
    expect(group.text()).toContain("Price structure");
    expect(group.attributes("inert")).toBeUndefined();

    const toggle = w.get('button[aria-label="Toggle Price & calculation"]');
    expect(toggle.attributes("aria-expanded")).toBe("true");
    expect(toggle.attributes("aria-controls")).toBe(group.attributes("id"));

    await toggle.trigger("click");
    expect(toggle.attributes("aria-expanded")).toBe("false");
    expect(group.attributes("inert")).toBeDefined();

    // Clicking Price structure link navigates to /settings/price-structure and re-opens / keeps accordion state valid
    await toggle.trigger("click");
    await group.get("a").trigger("click");
    await flushPromises();
    await vi.dynamicImportSettled();
    await flushPromises();

    const psItem = group.get('[data-slot="sidebar-item"]');
    expect(psItem.attributes("data-state")).toBe("active");
    expect(toggle.attributes("aria-expanded")).toBe("true");

    // Clicking Price & calculation header returns cleanly to /settings
    const calcHeaderBtn = w
      .get('[data-slot="sidebar-nav-group"]')
      .get("button:not([aria-label^='Toggle'])");
    await calcHeaderBtn.trigger("click");
    await flushPromises();
    expect(calcHeaderBtn.attributes("aria-current")).toBe("page");

    // Collapsing sidebar sets inert on inner drawer body
    await w.get('[aria-label="Collapse sidebar"]').trigger("click");
    expect(
      w.get('[data-slot="sidebar"] > div').attributes("inert")
    ).toBeDefined();

    // Quick search includes all Settings sections
    await w.get('[aria-label="Expand sidebar"]').trigger("click");
    await w.get('[aria-label="Search"]').trigger("click");
    await flushPromises();
    const dialog = document.body.querySelector(
      '[data-slot="sidebar-quick-search"]'
    )!;
    expect(dialog.textContent).toContain("Glazing & Bead");
    expect(dialog.textContent).toContain("Cutting & Production");
    expect(dialog.textContent).toContain("Price Structure");

    w.unmount();
  });
});
