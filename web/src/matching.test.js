import { describe, expect, it } from "vitest";
import { explainMatch, filterByCountry, tokenize } from "./matching.js";

describe("opportunity matching", () => {
  it("tokenizes case-insensitively and removes short words", () => {
    expect([...tokenize("Clinical Research in Health")].sort()).toEqual(["clinical", "health", "research"]);
  });
  it("returns explainable overlap for a profile and opportunity", () => {
    const result = explainMatch(
      { discipline: "pharmacy", researchInterests: "clinical research diabetes" },
      { title: "PhD in Clinical Research", institution: "Health Institute" }
    );
    expect(result.matchedTerms).toContain("clinical");
    expect(result.score).toBeGreaterThan(0);
  });
  it("filters by country without mutating the original array", () => {
    const rows = [{ country: "Canada" }, { country: "Germany" }];
    expect(filterByCountry(rows, ["can"])).toEqual([{ country: "Canada" }]);
    expect(rows).toHaveLength(2);
  });
});
