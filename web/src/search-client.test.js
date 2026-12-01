import { describe, expect, it, vi } from "vitest";
import { searchOpportunities } from "./search-client.js";

const ok = (body) => ({ ok: true, json: async () => body });

describe("reliable opportunity search", () => {
  it("retries a transient server error and returns valid results", async () => {
    const fetchImpl = vi.fn()
      .mockResolvedValueOnce({ ok: false, status: 503 })
      .mockResolvedValueOnce(ok({ results: [{ id: "1" }], warnings: [] }));
    const data = await searchOpportunities({ apiUrl: "https://api.example/", payload: {}, fetchImpl, timeoutMs: 1000 });
    expect(fetchImpl).toHaveBeenCalledTimes(2);
    expect(data.results).toHaveLength(1);
  });

  it("does not retry a client validation error", async () => {
    const fetchImpl = vi.fn().mockResolvedValue({ ok: false, status: 422 });
    await expect(searchOpportunities({ apiUrl: "https://api.example", payload: {}, fetchImpl }))
      .rejects.toThrow("422");
    expect(fetchImpl).toHaveBeenCalledTimes(1);
  });

  it("rejects malformed success payloads", async () => {
    await expect(searchOpportunities({
      apiUrl: "https://api.example",
      payload: {},
      fetchImpl: vi.fn().mockResolvedValue(ok({ total: 0 })),
    })).rejects.toThrow("invalid response");
  });
});
