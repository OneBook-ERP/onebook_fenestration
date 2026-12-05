import type { Design, DesignNode } from "@/design/types";

export type SupportedProduct =
  | "Window"
  | "Door"
  | "Sliding Window"
  | "Sliding Door";

export interface SeriesCatalogEntry {
  series: string;
  version: string;
  title?: string;
  system_type?: string;
  supported_products: SupportedProduct[];
}

const VALID_PRODUCTS = new Set<SupportedProduct>([
  "Window",
  "Door",
  "Sliding Window",
  "Sliding Door",
]);

/** Parse Profile Series `supported_products` from JSON string, array, or CSV. */
export function parseSupportedProducts(raw: unknown): SupportedProduct[] {
  let items: unknown[] = [];
  if (Array.isArray(raw)) {
    items = raw;
  } else if (typeof raw === "string") {
    const trimmed = raw.trim();
    if (!trimmed) return [];
    try {
      const parsed = JSON.parse(trimmed);
      items = Array.isArray(parsed) ? parsed : [parsed];
    } catch {
      items = trimmed.split(",").map((s) => s.trim());
    }
  }
  const out: SupportedProduct[] = [];
  for (const item of items) {
    const val = String(item ?? "").trim() as SupportedProduct;
    if (VALID_PRODUCTS.has(val) && !out.includes(val)) {
      out.push(val);
    }
  }
  return out;
}

/** Find published series versions that support `product`, excluding `currentSeries`. */
export function findCompatibleSeries(
  catalog: SeriesCatalogEntry[],
  product: SupportedProduct,
  currentSeries?: string
): SeriesCatalogEntry[] {
  return catalog.filter(
    (entry) =>
      entry.series !== currentSeries &&
      entry.supported_products.includes(product)
  );
}

function stripNodeOverrides(node: DesignNode): DesignNode {
  if (node.type === "split") {
    return {
      ...node,
      children: node.children.map(stripNodeOverrides),
    };
  }
  const next: Record<string, unknown> = { ...node };
  delete next.profile;
  delete next.beadProfileId;
  return next as unknown as DesignNode;
}

/** Clear series-specific profile overrides when migrating a design to another Profile Series. */
export function clearSeriesProfileOverrides(design: Design): Design {
  const next: Record<string, unknown> = {
    ...design,
    root: stripNodeOverrides(design.root),
  };
  delete next.series;
  delete next.frameProfileId;
  delete next.sashProfileId;
  delete next.mullionProfileId;
  delete next.beadProfileId;
  delete next.profiles;
  delete next.frameOverridden;
  delete next.sectionMap;
  return next as unknown as Design;
}
