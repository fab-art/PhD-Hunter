import { describe, expect, it } from "vitest";
import { getOpportunityCounts, isDeadlineUpcoming, normalizeOpportunity, updateOpportunity } from "./opportunity-tracking.js";

describe("opportunity tracking", () => {
  it("normalizes a saved listing with an initial application stage", () => {
    const item = normalizeOpportunity({ title: "PhD in Pharmacy", url: "https://example.org" });
    expect(item.status).toBe("Interested");
    expect(item.id).toBe("https://example.org");
    expect(item.notes).toBe("");
  });

  it("updates a saved opportunity without changing its identity", () => {
    const original = normalizeOpportunity({ id: "one", title: "PhD" });
    const updated = updateOpportunity([original], "one", { status: "Submitted", notes: "Sent CV" });
    expect(updated[0].id).toBe("one");
    expect(updated[0].status).toBe("Submitted");
    expect(updated[0].notes).toBe("Sent CV");
    expect(original.status).toBe("Interested");
  });

  it("counts application stages", () => {
    expect(getOpportunityCounts([{ status: "Interested" }, { status: "Submitted" }, { status: "Submitted" }]))
      .toMatchObject({ Interested: 1, Submitted: 2, Offer: 0 });
  });

  it("flags only valid deadlines within the next 30 days", () => {
    const now = new Date("2026-12-01T12:00:00");
    expect(isDeadlineUpcoming("2026-12-20", now)).toBe(true);
    expect(isDeadlineUpcoming("2027-02-01", now)).toBe(false);
    expect(isDeadlineUpcoming("not-a-date", now)).toBe(false);
  });
});
