import { describe, expect, it } from "vitest";
import { nextCopyLabel } from "./duplicateLabel";

describe("nextCopyLabel", () => {
  it("appends (1) then (2) as duplicates accumulate", () => {
    expect(nextCopyLabel("Villa Rose", ["Villa Rose"])).toBe("Villa Rose (1)");
    expect(nextCopyLabel("Villa Rose", ["Villa Rose", "Villa Rose (1)"])).toBe(
      "Villa Rose (2)"
    );
  });

  it("increments instead of stacking (1) (1) when duplicating an existing copy", () => {
    expect(
      nextCopyLabel("Villa Rose (1)", ["Villa Rose", "Villa Rose (1)"])
    ).toBe("Villa Rose (2)");
    expect(
      nextCopyLabel("Villa Rose (1)", ["Villa Rose (1)", "Villa Rose (2)"])
    ).toBe("Villa Rose (3)");
  });

  it("skips existing numbers and detects collisions case-insensitively", () => {
    expect(nextCopyLabel("Grey", ["Grey", "grey (1)", "Grey (3)"])).toBe(
      "Grey (2)"
    );
  });

  it("preserves non-numeric parenthetical suffixes and empty bases", () => {
    expect(nextCopyLabel("Tower (East)", ["Tower (East)"])).toBe(
      "Tower (East) (1)"
    );
    expect(nextCopyLabel("(1)", ["(1)"])).toBe("(1) (1)");
  });

  it("trims whitespace, falls back for blank input, and respects maxLength", () => {
    expect(nextCopyLabel("  Sunset Villa  ", [])).toBe("Sunset Villa (1)");
    expect(nextCopyLabel("   ", [])).toBe("Copy (1)");
    const longTitle = "X".repeat(140);
    const result = nextCopyLabel(longTitle, [longTitle], 140);
    expect(result.length).toBeLessThanOrEqual(140);
    expect(result.endsWith(" (1)")).toBe(true);
  });
});
