import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import { routes } from "@/router";
import PriceStructurePage from "./PriceStructurePage.vue";

describe("PriceStructurePage", () => {
  it("renders clean up-to-price-structure workspace with working breadcrumbs and back action", async () => {
    const router = createRouter({
      history: createMemoryHistory("/fenestration"),
      routes,
    });
    router.push("/settings/price-structure");
    await router.isReady();

    const w = mount(PriceStructurePage, {
      global: { plugins: [router] },
      attachTo: document.body,
    });
    await flushPromises();

    expect(w.text()).toContain("Settings");
    expect(w.text()).toContain("Price & calculation");
    expect(w.text()).toContain("Price structure");
    expect(w.find('[aria-label="Price structures list"]').exists()).toBe(false);
    expect(w.find('[data-testid="price-structure-workspace"]').exists()).toBe(
      true
    );

    // Clicking Back to Price & calculation returns cleanly to /settings
    await w.get('a[href="/fenestration/settings"], button').trigger("click");
    await flushPromises();
    await vi.dynamicImportSettled();
    await flushPromises();
    expect(router.currentRoute.value.path).toBe("/settings");
    w.unmount();
  });
});
