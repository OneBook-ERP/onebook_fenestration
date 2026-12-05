import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h } from "vue";
import { createMemoryHistory, createRouter, RouterView } from "vue-router";
import { routes } from "@/router";
import SettingsPage from "./SettingsPage.vue";

const defaultResponse = {
  ok: true,
  settings: {
    cost_price_list: "Standard Buying",
    default_price_structure: "Standard",
    default_finish: "GREY",
    billing_area_basis: "Frame size",
    cut_kerf_mm: 10,
    bar_trim_mm: 20,
    min_rest_mm: 500,
  },
  options: {
    price_lists: [],
    price_structures: [],
    finishes: [],
    billing_area_bases: ["Frame size"],
  },
  summary: {
    price_structures_count: 1,
    default_structure_heads: 11,
    glazing_rules_count: 4,
  },
  permissions: {
    can_write_settings: true,
    can_read_price_structure: true,
    can_write_price_structure: true,
    can_create_price_structure: true,
    can_delete_price_structure: true,
    can_read_glazing: true,
  },
};

const mockGetGlobalSettings = vi.fn().mockResolvedValue(defaultResponse);
const mockSaveGlobalSettings = vi.fn().mockImplementation(async (values) => ({
  ...defaultResponse,
  settings: {
    ...defaultResponse.settings,
    ...values,
  },
}));

vi.mock("@/api", async (orig) => ({
  ...(await orig<object>()),
  getGlobalSettings: (...args: unknown[]) => mockGetGlobalSettings(...args),
  saveGlobalSettings: (...args: unknown[]) => mockSaveGlobalSettings(...args),
}));

const mounted: VueWrapper[] = [];
afterEach(() => {
  while (mounted.length) mounted.pop()?.unmount();
  mockGetGlobalSettings.mockReset();
  mockGetGlobalSettings.mockResolvedValue(defaultResponse);
  mockSaveGlobalSettings.mockReset();
  mockSaveGlobalSettings.mockImplementation(async (values) => ({
    ...defaultResponse,
    settings: {
      ...defaultResponse.settings,
      ...values,
    },
  }));
});

async function mountInRouter(initialPath: string) {
  const router = createRouter({
    history: createMemoryHistory("/fenestration"),
    routes,
  });
  await router.push(initialPath);
  await router.isReady();
  const Host = defineComponent({
    render: () => h(RouterView),
  });
  const w = mount(Host, {
    global: { plugins: [router] },
    attachTo: document.body,
  });
  mounted.push(w);
  await flushPromises();
  await vi.dynamicImportSettled();
  await flushPromises();
  return { w, router };
}

describe("SettingsPage", () => {
  it("renders Price & calculation with only the Price structure card and no redundant sidebar", async () => {
    const warnSpy = vi.spyOn(console, "warn").mockImplementation(() => {});
    const { w } = await mountInRouter("/settings");

    expect(w.text()).toContain("Price & calculation");
    expect(w.find('[aria-label="Settings sections"]').exists()).toBe(false);
    expect(w.text()).not.toContain("Buying Price List & Selling Defaults");

    const card = w.get('[data-testid="price-structure-card"]');
    expect(card.text()).toContain("Price structure");
    expect(card.text()).toContain(
      "Create, update the overall costing structure for the entire project"
    );
    expect(
      warnSpy.mock.calls.flat().join(" ")
    ).not.toContain("onBeforeRouteLeave");
    warnSpy.mockRestore();
  });

  it("navigates to /settings/price-structure when Price structure card is clicked", async () => {
    const { w, router } = await mountInRouter("/settings");
    await w.get('[data-testid="price-structure-card"]').trigger("click");
    await flushPromises();
    await vi.dynamicImportSettled();
    await flushPromises();
    expect(router.currentRoute.value.path).toBe("/settings/price-structure");
  });

  it("supports multi-word search, calculation matching, and 0-match empty state reset", async () => {
    const { w } = await mountInRouter("/settings");
    const search = w.get('[data-testid="settings-search-input"]');

    // Searching "calculation" keeps both heading and Price structure card visible
    await search.setValue("calculation");
    await flushPromises();
    expect(w.text()).toContain("Price & calculation");
    expect(w.find('[data-testid="price-structure-card"]').exists()).toBe(true);

    // Multi-word out-of-order search matches Cutting & Production
    await search.setValue("kerf cutting");
    await flushPromises();
    expect(w.text()).toContain("Cutting & Production Tolerances");

    // Zero matches -> empty state with Clear search button
    await search.setValue("zzzz_nonexistent");
    await flushPromises();
    expect(w.find('[data-testid="settings-search-empty"]').exists()).toBe(true);

    await w.get('[data-testid="clear-settings-search-btn"]').trigger("click");
    await flushPromises();
    expect(w.find('[data-testid="price-structure-card"]').exists()).toBe(true);
  });

  it("renders Glazing & Bead when tab=glazing and respects can_read_glazing permission", async () => {
    const { w, router } = await mountInRouter("/settings?tab=glazing");
    expect(w.text()).toContain("Bead & Gasket Rules");
    expect(w.text()).toContain("4 rules");

    await w.get('[data-testid="glazing-rules-card"]').trigger("click");
    await flushPromises();
    await vi.dynamicImportSettled();
    await flushPromises();
    expect(router.currentRoute.value.path).toBe("/series-studio/glazing-config");

    // Permission false hides glazing card
    mockGetGlobalSettings.mockResolvedValueOnce({
      ...defaultResponse,
      permissions: { ...defaultResponse.permissions, can_read_glazing: false },
    });
    const { w: wRestricted } = await mountInRouter("/settings?tab=glazing");
    expect(wRestricted.find('[data-testid="glazing-rules-card"]').exists()).toBe(
      false
    );
  });

  it("validates Cutting inputs, saves tolerances, guards dirty navigation, and surfaces cross-tab dirty banner", async () => {
    const confirmSpy = vi.spyOn(window, "confirm");
    const { w, router } = await mountInRouter("/settings?tab=cutting");

    const saveBtn = w.get('[data-testid="save-cutting-settings-btn"]');
    expect((saveBtn.element as HTMLButtonElement).disabled).toBe(true);

    // Negative input blocked locally before API call
    const kerfInput = w.get("#settings-cut-kerf");
    await kerfInput.setValue("-5");
    await kerfInput.trigger("input");
    await flushPromises();
    expect((saveBtn.element as HTMLButtonElement).disabled).toBe(false);

    await saveBtn.trigger("click");
    await flushPromises();
    expect(w.text()).toContain("Cutting Kerf (mm) cannot be negative.");
    expect(mockSaveGlobalSettings).not.toHaveBeenCalled();

    // Switching to another tab while dirty shows cross-tab notice banner + clears saveError
    await router.push("/settings");
    await flushPromises();
    expect(w.find('[data-testid="cutting-dirty-banner"]').exists()).toBe(true);
    expect(w.text()).not.toContain("Cutting Kerf (mm) cannot be negative.");

    // Route leave blocked when confirm returns false
    confirmSpy.mockReturnValueOnce(false);
    await router.push("/projects");
    await flushPromises();
    expect(confirmSpy).toHaveBeenCalled();
    expect(router.currentRoute.value.path).toBe("/settings");

    // Discard clears dirty banner and allows navigation without prompt
    await w.get('[data-testid="discard-cutting-dirty-btn"]').trigger("click");
    await flushPromises();
    expect(w.find('[data-testid="cutting-dirty-banner"]').exists()).toBe(false);

    // Valid save persists cleanly
    await router.push("/settings?tab=cutting");
    await flushPromises();
    await w.get("#settings-cut-kerf").setValue("12");
    await w.get("#settings-cut-kerf").trigger("input");
    await w.get('[data-testid="save-cutting-settings-btn"]').trigger("click");
    await flushPromises();
    expect(mockSaveGlobalSettings).toHaveBeenCalledWith({
      cut_kerf_mm: 12,
      bar_trim_mm: 20,
      min_rest_mm: 500,
    });
    expect(w.text()).toContain("Cutting & production settings saved.");
    confirmSpy.mockRestore();
  });

  it("shows load error with Retry instead of fallback defaults and handles read-only permissions", async () => {
    mockGetGlobalSettings.mockResolvedValueOnce({
      ...defaultResponse,
      ok: false,
      message: "Backend unavailable",
    });
    const { w } = await mountInRouter("/settings?tab=cutting");
    expect(w.find('[data-testid="settings-load-error"]').exists()).toBe(true);
    expect(w.text()).toContain("Backend unavailable");
    expect(w.find("#settings-cut-kerf").exists()).toBe(false);

    mockGetGlobalSettings.mockResolvedValueOnce({
      ...defaultResponse,
      permissions: { ...defaultResponse.permissions, can_write_settings: false },
    });
    const { w: wReadOnly } = await mountInRouter("/settings?tab=cutting");
    expect(
      (wReadOnly.get("#settings-cut-kerf").element as HTMLInputElement).disabled
    ).toBe(true);
    expect(wReadOnly.find('[data-testid="save-cutting-settings-btn"]').exists()).toBe(
      false
    );
    expect(wReadOnly.text()).toContain(
      "Read-only: System Manager access needed to edit."
    );
  });

  it("mounts cleanly as standalone component without route errors", async () => {
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    await router.push("/settings");
    await router.isReady();
    const w = mount(SettingsPage, {
      global: { plugins: [router] },
      attachTo: document.body,
    });
    mounted.push(w);
    await flushPromises();
    expect(w.get('[data-testid="price-structure-card"]').exists()).toBe(true);
  });
});
