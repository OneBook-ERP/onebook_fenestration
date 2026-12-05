const COPY_SUFFIX_RE = /^(.*?)\s*\((\d+)\)\s*$/;

/**
 * Generate the next unique `<base> (N)` label for duplicating a project or color.
 * When `sourceLabel` already ends with ` (<digits>)` and has a non-empty base,
 * strips that trailing counter first so duplicating `Foo (1)` produces `Foo (2)`
 * rather than `Foo (1) (1)`. Checks collisions case-insensitively.
 */
export function nextCopyLabel(
  sourceLabel: string,
  existingLabels: ReadonlyArray<string | null | undefined>,
  maxLength = 140
): string {
  const cleaned = String(sourceLabel ?? "").trim() || "Copy";
  const match = COPY_SUFFIX_RE.exec(cleaned);
  const base = match && match[1].trim() ? match[1].trim() : cleaned;
  const taken = new Set(
    existingLabels
      .map((label) =>
        String(label ?? "")
          .trim()
          .toLowerCase()
      )
      .filter(Boolean)
  );

  let index = 1;
  while (true) {
    const suffix = ` (${index})`;
    const maxBaseLen = Math.max(1, maxLength - suffix.length);
    const truncatedBase = base.slice(0, maxBaseLen).trimEnd();
    const candidate = `${truncatedBase}${suffix}`;
    if (!taken.has(candidate.toLowerCase())) {
      return candidate;
    }
    index += 1;
  }
}
